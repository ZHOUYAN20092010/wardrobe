"""
进程入口：日志、中间件、路由注册、静态托管、启动。

启动链路：
    main() → config.load()（校验配置）→ create_app()（建库、挂路由）
           → web.run_app()（监听 0.0.0.0:PORT）

【改这里通常是为了】
- 加全局中间件 → 写一个 @web.middleware，加进 create_app 的 middlewares 列表
- 改静态托管策略 → _setup_static()
- 改日志格式 → JsonFormatter
"""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

# 允许 `python backend/app.py` 与 `python -m backend.app` 两种运行方式
sys.path.insert(0, str(Path(__file__).resolve().parent))

from aiohttp import web  # noqa: E402

import config  # noqa: E402
import db  # noqa: E402
import routes  # noqa: E402
from errors import ApiError  # noqa: E402

log = logging.getLogger("wardrobe")

# Windows 控制台默认可能是 GBK，日志里有中文会炸，这里强制 UTF-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


class JsonFormatter(logging.Formatter):
    """把 log record 序列化成单行 JSON，附带请求上下文。"""

    _EXTRA = ("request_id", "method", "path", "status", "ms", "port", "db", "ha")

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key in self._EXTRA:
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def setup_logging() -> None:
    """接管 root logger。aiohttp 自带的访问日志关掉，避免和我们的重复。"""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)


@web.middleware
async def error_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    """最外层：把所有异常翻译成规范 JSON。"""
    try:
        return await handler(request)
    except ApiError as exc:
        return web.json_response({"error": exc.message}, status=exc.status)
    except web.HTTPException as exc:
        if exc.status < 400:
            raise
        return web.json_response({"error": exc.reason}, status=exc.status)
    except Exception:
        log.exception("unhandled error: %s %s", request.method, request.path)
        return web.json_response({"error": "服务器内部错误"}, status=500)


def ingress_prefix_of(request: web.Request) -> str:
    """
    当前请求的 ingress 前缀，直连时返回空串。
    Supervisor 用 X-Ingress-Path 头告诉加载项当前挂载路径，token 每次重启都会变。
    """
    prefix = request.headers.get("X-Ingress-Path", "").rstrip("/")
    if not prefix.startswith("/") or any(c in prefix for c in '<>"\' \t\r\n'):
        return ""
    return prefix


def strip_ingress_prefix(request: web.Request) -> str:
    """把 request.path 上的 ingress 前缀去掉，得到加载项自己能理解的路径。"""
    prefix = ingress_prefix_of(request)
    path = request.path
    if prefix and (path == prefix or path.startswith(prefix + "/")):
        return path[len(prefix):] or "/"
    return path


class IngressRouter(web.UrlDispatcher):
    """
    匹配路由前先剥掉 ingress 前缀。
    aiohttp 的中间件跑在路由匹配之后，改 rel_url 已经来不及影响匹配结果，
    所以必须在 router.resolve 里做。
    """

    async def resolve(self, request: web.Request) -> Any:  # type: ignore[override]
        prefix = ingress_prefix_of(request)
        if prefix and (request.path == prefix or request.path.startswith(prefix + "/")):
            request = request.clone(rel_url=request.rel_url.with_path(strip_ingress_prefix(request)))
        return await super().resolve(request)


@web.middleware
async def access_log(request: web.Request, handler: Any) -> web.StreamResponse:
    """访问日志：生成/透传 X-Request-ID，记录方法、路径、状态、耗时。"""
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    started = time.perf_counter()
    status = 500
    try:
        response = await handler(request)
        status = response.status
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        log.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.path,
                "status": status,
                "ms": round((time.perf_counter() - started) * 1000, 1),
            },
        )


@web.middleware
async def cache_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    """给 Vite 打出来的 /assets/* 带内容哈希的静态资源补长缓存头。"""
    response = await handler(request)
    if request.method == "GET" and response.status in (200, 304):
        path = strip_ingress_prefix(request)
        if path.startswith("/assets/"):
            response.headers.setdefault("Cache-Control", "public, max-age=31536000, immutable")
    return response


@web.middleware
async def cors_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    """只为跨域调试服务：默认同源部署，不需要 CORS。"""
    if request.method == "OPTIONS":
        response: web.StreamResponse = web.Response(status=204)
    else:
        response = await handler(request)

    origin = request.headers.get("Origin")
    allowed = request.app["cfg"].cors_origins
    if origin and (origin in allowed or "*" in allowed):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        response.headers["Vary"] = "Origin"
    return response


def _setup_static(app: web.Application, static_dir: str) -> None:
    """托管 Vite 构建产物；路径不存在时回 index.html 交给 vue-router（SPA fallback）。"""
    root = Path(static_dir)
    index = root / "index.html"
    if not index.is_file():
        log.warning("static not ready: %s（开发时用 vite dev server 即可）", root)
        return

    root_resolved = root.resolve()
    index_html = index.read_text(encoding="utf-8")

    def index_response(request: web.Request) -> web.Response:
        html = index_html
        prefix = ingress_prefix_of(request)
        if prefix:
            html = html.replace('<base href="/"', f'<base href="{prefix}/"', 1)
        return web.Response(
            text=html,
            content_type="text/html",
            headers={"Cache-Control": "no-cache"},
        )

    async def index_handler(request: web.Request) -> web.StreamResponse:
        return index_response(request)

    async def spa_handler(request: web.Request) -> web.StreamResponse:
        tail = request.match_info.get("tail", "")
        if tail.startswith("api/"):
            raise web.HTTPNotFound()
        candidate = (root / tail).resolve()
        # 防目录穿越：解析后的路径必须仍在 dist 内
        if root_resolved in candidate.parents and candidate.is_file():
            return web.FileResponse(candidate)
        return index_response(request)

    app.router.add_get("/", index_handler)
    app.router.add_get("/{tail:.*}", spa_handler)
    log.info("serving static from %s", root)


async def _on_startup(app: web.Application) -> None:
    cfg: config.Config = app["cfg"]
    log.info(
        "started",
        extra={"port": cfg.port, "db": cfg.db_path, "ha": cfg.ha_enabled},
    )


def create_app(cfg: config.Config) -> web.Application:
    """先建库 → 挂 API 路由 → 最后挂静态 catch-all，否则 /api/* 会被 SPA fallback 截走。"""
    db.init_db(cfg.db_path)

    app = web.Application(
        router=IngressRouter(),
        middlewares=[access_log, cors_middleware, error_middleware, cache_middleware],
        client_max_size=16 * 1024 * 1024,
    )
    app["cfg"] = cfg
    routes.register(app)
    _setup_static(app, cfg.static_dir)
    app.on_startup.append(_on_startup)
    return app


def main() -> None:
    """进程入口。配置不合法直接退出，别带病启动。"""
    setup_logging()
    try:
        cfg = config.load()
    except config.ConfigError as exc:
        log.error("配置错误: %s", exc)
        raise SystemExit(2) from exc

    app = create_app(cfg)
    web.run_app(app, host="0.0.0.0", port=cfg.port, print=None)


if __name__ == "__main__":
    main()
