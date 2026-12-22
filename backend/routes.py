"""
HTTP 控制器：只做三件事 —— 解析请求、调用 service、格式化响应。

不写业务规则，不直接碰 SQL。想看"某条规则是什么"去 service.py；
想看"某个字段怎么存"去 repository.py。

【新增一个接口的完整步骤】
1. 在 service.py 写业务函数（输入校验 + 取数/写库）；
2. 在这里写一个 async handler（解析参数 → 调 service → 返回 json）；
3. 在文件底部的 register() 里挂一行路由；
4. 前端在 src/api/client.ts 加一个调用方法。
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from aiohttp import web

import db
import ha_bridge
import service
from errors import ApiError

log = logging.getLogger("wardrobe.api")


def _cfg(request: web.Request) -> Any:
    return request.app["cfg"]


async def _json(request: web.Request) -> Any:
    """读 JSON 体；不是合法 JSON 一律回 400，不要把解析异常漏成 500。"""
    try:
        return await request.json()
    except Exception as exc:
        raise ApiError(400, "请求体不是合法 JSON") from exc


def _path_id(request: web.Request, name: str) -> int:
    try:
        return int(request.match_info[name])
    except (KeyError, ValueError) as exc:
        raise ApiError(400, f"{name} 必须是整数") from exc


def _query_int(request: web.Request, name: str, default: int = 0) -> int:
    raw = request.query.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ApiError(400, f"{name} 必须是整数") from exc


async def _safe_push(cfg: Any, stats: dict[str, Any]) -> None:
    """包一层 try，保证后台任务失败不会变成 "Task exception was never retrieved"。"""
    try:
        await ha_bridge.push_states(cfg, stats)
    except Exception:
        log.warning("HA sync failed", exc_info=True)


def _queue_push(request: web.Request) -> None:
    """写操作后异步同步传感器，不阻塞响应。没配 HA 时 push_states 会自己跳过。"""
    try:
        stats = service.build_stats(_cfg(request))
        asyncio.create_task(_safe_push(_cfg(request), stats))
    except Exception:
        log.warning("build stats for HA push failed", exc_info=True)


# ---------------------------------------------------------------------------
# 健康检查与元数据
# ---------------------------------------------------------------------------


async def health(_: web.Request) -> web.Response:
    """存活探针：进程还在就回 200，不碰数据库。"""
    return web.json_response({"status": "ok"})


async def ready(request: web.Request) -> web.Response:
    """就绪探针：能连上数据库才算就绪。"""
    with db.connect(_cfg(request).db_path) as conn:
        conn.execute("SELECT 1")
    return web.json_response({"status": "ready"})


async def get_options(request: web.Request) -> web.Response:
    """前端表单的选项常量（预设 + 用户自建）。"""
    return web.json_response(service.options(_cfg(request)))


async def add_option_value(request: web.Request) -> web.Response:
    """POST /api/options/values —— 新建一个自定义下拉/标签选项。"""
    return web.json_response(service.add_option_value(_cfg(request), await _json(request)), status=201)


# ---------------------------------------------------------------------------
# 衣物
# ---------------------------------------------------------------------------


async def list_items(request: web.Request) -> web.Response:
    """GET /api/items?status=owned&category=上衣&q=衬衫&season=春"""
    return web.json_response(service.list_items(_cfg(request), dict(request.query)))


async def get_item(request: web.Request) -> web.Response:
    return web.json_response(service.get_item(_cfg(request), _path_id(request, "item_id")))


async def create_item(request: web.Request) -> web.Response:
    item = service.create_item(_cfg(request), await _json(request))
    _queue_push(request)
    return web.json_response(item, status=201)


async def update_item(request: web.Request) -> web.Response:
    item = service.update_item(
        _cfg(request), _path_id(request, "item_id"), await _json(request)
    )
    _queue_push(request)
    return web.json_response(item)


async def mark_owned(request: web.Request) -> web.Response:
    """POST /api/items/{id}/mark-owned —— 心愿单一键转已拥有。"""
    item = service.mark_owned(_cfg(request), _path_id(request, "item_id"), await _json(request))
    _queue_push(request)
    return web.json_response(item)


async def delete_item(request: web.Request) -> web.Response:
    result = service.delete_item(_cfg(request), _path_id(request, "item_id"))
    _queue_push(request)
    return web.json_response(result)


async def upload_item_image(request: web.Request) -> web.Response:
    """POST /api/items/{id}/image —— multipart/form-data，字段名 image。"""
    item_id = _path_id(request, "item_id")
    try:
        form = await request.post()
    except Exception as exc:
        raise ApiError(400, "请求不是合法的表单数据") from exc
    field = form.get("image")
    if not isinstance(field, web.FileField):
        raise ApiError(400, "请上传名为 image 的图片文件")
    data = field.file.read()
    if not data:
        raise ApiError(400, "图片文件为空")
    item = service.save_item_image(_cfg(request), item_id, data)
    _queue_push(request)
    return web.json_response(item)


async def remove_item_image(request: web.Request) -> web.Response:
    """DELETE /api/items/{id}/image —— 移除图片并删掉磁盘文件。"""
    item = service.delete_item_image(_cfg(request), _path_id(request, "item_id"))
    _queue_push(request)
    return web.json_response(item)


async def get_image(request: web.Request) -> web.Response:
    """GET /api/images/{filename} —— 文件名由服务端生成，严格校验防目录穿越。"""
    path = service.image_file_path(_cfg(request), request.match_info["filename"])
    return web.FileResponse(
        path, headers={"Cache-Control": "public, max-age=31536000, immutable"}
    )


# ---------------------------------------------------------------------------
# 穿着打卡
# ---------------------------------------------------------------------------


async def list_wear_logs(request: web.Request) -> web.Response:
    """GET /api/wear-logs?item_id=1&limit=100"""
    return web.json_response(
        service.list_wear_logs(
            _cfg(request),
            item_id=_query_int(request, "item_id", 0),
            limit=_query_int(request, "limit", 100),
        )
    )


async def add_wear_log(request: web.Request) -> web.Response:
    result = service.add_wear_log(_cfg(request), await _json(request))
    _queue_push(request)
    return web.json_response(result, status=201)


async def delete_wear_log(request: web.Request) -> web.Response:
    result = service.delete_wear_log(_cfg(request), _path_id(request, "log_id"))
    _queue_push(request)
    return web.json_response(result)


# ---------------------------------------------------------------------------
# 统计与备份
# ---------------------------------------------------------------------------


async def get_stats(request: web.Request) -> web.Response:
    """GET /api/stats —— 首屏和 HA 传感器共用同一份口径。"""
    return web.json_response(service.build_stats(_cfg(request)))


async def export_all(request: web.Request) -> web.Response:
    """GET /api/export —— 带 Content-Disposition，浏览器直接下载 JSON。"""
    body = json.dumps(service.export_all(_cfg(request)), ensure_ascii=False, indent=2)
    response = web.Response(text=body, content_type="application/json")
    response.headers["Content-Disposition"] = 'attachment; filename="wardrobe-backup.json"'
    return response


async def import_all(request: web.Request) -> web.Response:
    """POST /api/import —— 全量替换。"""
    result = service.import_all(_cfg(request), await _json(request))
    _queue_push(request)
    return web.json_response(result)


# ---------------------------------------------------------------------------
# 路由总表：加接口只改这里
# ---------------------------------------------------------------------------


def register(app: web.Application) -> None:
    """
    所有路由在此登记。
    注意顺序：app.py 会在这些之后注册静态资源的 catch-all，
    所以 /api/* 必须先挂上，否则会被 SPA fallback 吃掉。
    """
    router = app.router
    router.add_get("/health", health)
    router.add_get("/ready", ready)
    router.add_get("/api/options", get_options)
    router.add_post("/api/options/values", add_option_value)

    router.add_get("/api/items", list_items)
    router.add_post("/api/items", create_item)
    router.add_get("/api/items/{item_id}", get_item)
    router.add_patch("/api/items/{item_id}", update_item)
    router.add_put("/api/items/{item_id}", update_item)
    router.add_delete("/api/items/{item_id}", delete_item)
    router.add_post("/api/items/{item_id}/mark-owned", mark_owned)
    router.add_post("/api/items/{item_id}/image", upload_item_image)
    router.add_delete("/api/items/{item_id}/image", remove_item_image)
    router.add_get("/api/images/{filename}", get_image)

    router.add_get("/api/wear-logs", list_wear_logs)
    router.add_post("/api/wear-logs", add_wear_log)
    router.add_delete("/api/wear-logs/{log_id}", delete_wear_log)

    router.add_get("/api/stats", get_stats)
    router.add_get("/api/export", export_all)
    router.add_post("/api/import", import_all)
