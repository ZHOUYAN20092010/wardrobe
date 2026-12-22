"""
业务层：输入校验 + 业务规则 + 统计口径。

约定：
- routes.py 只调这里，不直接碰 repository / SQL；
- 校验失败抛 ApiError(400, "中文提示")；找不到资源抛 ApiError(404, ...)。
- 前端的选项常量也从 /api/options 读这里，避免两处维护。
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import repository as repo
from errors import ApiError

STATUSES = ("owned", "wishlist")
STATUS_LABELS = {"owned": "已拥有", "wishlist": "想买"}

CATEGORIES = ("上衣", "外套", "裤装", "裙装", "鞋履", "配饰", "内衣家居", "其他")
SEASONS = ("春", "夏", "秋", "冬")
OCCASIONS = ("通勤", "休闲", "运动", "正式", "居家", "其他")
LOCATIONS = ("主卧衣柜", "次卧衣柜", "衣帽间", "玄关衣架", "储物间", "待洗", "干洗中", "外借")

# 预设选项；用户新建的值与已有衣物里的值会合并进候选项
PRESET_OPTIONS: dict[str, tuple[str, ...]] = {
    "categories": CATEGORIES,
    "seasons": SEASONS,
    "occasions": OCCASIONS,
    "locations": LOCATIONS,
}

# 对外选项 key -> items 列名（也是 option_values.field 的取值）
OPTION_FIELD_MAP: dict[str, str] = {
    "categories": "category",
    "subcategories": "subcategory",
    "brands": "brand",
    "colors": "color",
    "sizes": "size",
    "seasons": "season",
    "occasions": "occasion",
    "locations": "location",
    "tags": "tags",
    "sources": "source",
}

TEXT_FIELDS: tuple[str, ...] = (
    "name",
    "category",
    "subcategory",
    "brand",
    "color",
    "size",
    "season",
    "occasion",
    "location",
    "currency",
    "purchase_date",
    "source",
    "link",
    "image_path",
    "tags",
    "note",
)
MAX_TEXT_LEN = 500

# 图片：以文件头魔数判断真实类型，不信任客户端声明的 content_type
MAX_IMAGE_BYTES = 8 * 1024 * 1024
_IMAGE_NAME_RE = re.compile(r"^\d+_[0-9a-f]{12}\.(jpg|png|webp|gif)$")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _str(value: Any, field: str, default: str = "") -> str:
    if value is None:
        return default
    if not isinstance(value, (str, int, float)):
        raise ApiError(400, f"{field} 必须是文本")
    text = str(value).strip()
    if len(text) > MAX_TEXT_LEN:
        raise ApiError(400, f"{field} 过长（最多 {MAX_TEXT_LEN} 字）")
    return text


def _number(value: Any, field: str, default: float = 0.0, minimum: float = 0.0) -> float:
    if value in (None, ""):
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ApiError(400, f"{field} 必须是数字")
    result = float(value)
    if result < minimum:
        raise ApiError(400, f"{field} 不能小于 {minimum}")
    return result


def _int(value: Any, field: str, default: int = 0, minimum: int = 0, maximum: int = 100) -> int:
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        raise ApiError(400, f"{field} 必须是整数")
    try:
        result = int(value)
    except (TypeError, ValueError) as exc:
        raise ApiError(400, f"{field} 必须是整数") from exc
    if not minimum <= result <= maximum:
        raise ApiError(400, f"{field} 需在 {minimum} ~ {maximum} 之间")
    return result


def validate_item(
    payload: Any, *, partial: bool = False, keep_meta: bool = False
) -> dict[str, Any]:
    """把请求体规范化成可直接入库的字段字典。keep_meta 用于导入备份时保留 id 与时间戳。"""
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")

    data: dict[str, Any] = {}

    for field in TEXT_FIELDS:
        if field in payload:
            data[field] = _str(payload[field], field)
        elif not partial and field in ("currency",):
            data[field] = "CNY"

    # name：创建时必填；更新时若提供则不能为空
    if "name" in payload:
        if not data["name"]:
            raise ApiError(400, "名称不能为空")
    elif not partial:
        raise ApiError(400, "名称不能为空")

    if "status" in payload:
        status = _str(payload["status"], "status", "owned")
        if status not in STATUSES:
            raise ApiError(400, "status 只能是 owned 或 wishlist")
        data["status"] = status
    elif not partial:
        data["status"] = "owned"

    if "price" in payload:
        data["price"] = _number(payload["price"], "price")
    elif not partial:
        data["price"] = 0.0

    if "priority" in payload:
        data["priority"] = _int(payload["priority"], "priority", default=3, minimum=1, maximum=5)
    elif not partial:
        data["priority"] = 3

    if "rating" in payload:
        data["rating"] = _int(payload["rating"], "rating", default=0, minimum=0, maximum=5)
    elif not partial:
        data["rating"] = 0

    if "wear_count" in payload:
        data["wear_count"] = _int(
            payload["wear_count"], "wear_count", default=0, minimum=0, maximum=100000
        )
    elif not partial:
        data["wear_count"] = 0

    now = _now()
    if keep_meta and payload.get("id") is not None:
        data["id"] = _int(payload["id"], "id", minimum=1, maximum=10**9)
    if not partial:
        data["created_at"] = (
            _str(payload.get("created_at"), "created_at") or now if keep_meta else now
        )
    data["updated_at"] = (
        _str(payload.get("updated_at"), "updated_at") or now
        if keep_meta and not partial
        else now
    )
    return data


def options(cfg: Any) -> dict[str, Any]:
    """预设选项 + 用户自建选项，集中在这里维护。"""
    saved = repo.list_option_values(cfg.db_path)
    values: dict[str, list[str]] = {}
    for key, column in OPTION_FIELD_MAP.items():
        presets = PRESET_OPTIONS.get(key, ())
        values[key] = list(dict.fromkeys([*presets, *saved.get(column, [])]))
    return {
        "statuses": [{"value": k, "label": v} for k, v in STATUS_LABELS.items()],
        "categories": values["categories"],
        "seasons": values["seasons"],
        "occasions": values["occasions"],
        "locations": values["locations"],
        "values": values,
    }


def add_option_value(cfg: Any, payload: Any) -> dict[str, Any]:
    """显式创建一个或多个自定义选项值，供下拉/标签复用。"""
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    field = _str(payload.get("field"), "field")
    if field not in OPTION_FIELD_MAP.values():
        raise ApiError(400, "不支持的选项类型")
    raw = payload.get("value")
    parts = [str(x) for x in raw] if isinstance(raw, list) else _str(raw, "value").split(",")
    clean: list[str] = []
    for part in parts:
        value = part.strip()
        if not value:
            continue
        if len(value) > 60:
            raise ApiError(400, "选项值过长（最多 60 字）")
        clean.append(value)
    if not clean:
        raise ApiError(400, "选项值不能为空")
    repo.add_option_value(cfg.db_path, field, clean)
    return {"field": field, "values": clean}


def list_items(cfg: Any, params: dict[str, str]) -> dict[str, Any]:
    status = params.get("status", "").strip()
    if status and status not in STATUSES:
        raise ApiError(400, "status 只能是 owned 或 wishlist")
    items = repo.list_items(
        cfg.db_path,
        status=status,
        category=params.get("category", "").strip(),
        q=params.get("q", "").strip(),
        season=params.get("season", "").strip(),
        location=params.get("location", "").strip(),
    )
    return {"items": items, "total": len(items)}


def get_item(cfg: Any, item_id: int) -> dict[str, Any]:
    item = repo.get_item(cfg.db_path, item_id)
    if item is None:
        raise ApiError(404, "衣物不存在")
    return item


def create_item(cfg: Any, payload: Any) -> dict[str, Any]:
    return repo.insert_item(cfg.db_path, validate_item(payload))


def update_item(cfg: Any, item_id: int, payload: Any) -> dict[str, Any]:
    get_item(cfg, item_id)
    data = validate_item(payload, partial=True)
    if not data:
        return get_item(cfg, item_id)
    updated = repo.update_item(cfg.db_path, item_id, data)
    if updated is None:
        raise ApiError(404, "衣物不存在")
    return updated


def mark_owned(cfg: Any, item_id: int, payload: Any = None) -> dict[str, Any]:
    """心愿单一键转已拥有：可顺带补购入价、日期与渠道。"""
    item = get_item(cfg, item_id)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    patch: dict[str, Any] = {"status": "owned"}
    for field in ("price", "purchase_date", "source"):
        if field in payload:
            patch[field] = payload[field]
    return update_item(cfg, item_id, patch) if item["status"] != "owned" else item


def delete_item(cfg: Any, item_id: int) -> dict[str, Any]:
    item = get_item(cfg, item_id)
    if not repo.delete_item(cfg.db_path, item_id):
        raise ApiError(404, "衣物不存在")
    _remove_image_file(cfg.media_dir, item.get("image_path", ""))
    return {"deleted": True, "id": item_id}


def _detect_image_ext(data: bytes) -> str:
    """按文件头识别图片格式，返回扩展名；无法识别返回空串。"""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return ""


def _remove_image_file(media_dir: str, filename: str) -> None:
    """只删符合命名规则的文件，避免误删或路径穿越。"""
    if not filename or not _IMAGE_NAME_RE.match(filename):
        return
    path = Path(media_dir) / filename
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def image_file_path(cfg: Any, filename: str) -> Path:
    """把对外暴露的图片名解析成安全的文件路径。"""
    if not _IMAGE_NAME_RE.match(filename):
        raise ApiError(400, "非法图片文件名")
    path = Path(cfg.media_dir) / filename
    if not path.is_file():
        raise ApiError(404, "图片不存在")
    return path


def save_item_image(cfg: Any, item_id: int, data: bytes) -> dict[str, Any]:
    """校验并保存图片，更新 items.image_path，同时清理旧图。"""
    item = get_item(cfg, item_id)
    if len(data) > MAX_IMAGE_BYTES:
        raise ApiError(400, "图片不能超过 8MB")
    ext = _detect_image_ext(data)
    if not ext:
        raise ApiError(400, "仅支持 JPG / PNG / WebP / GIF 图片")

    name = f"{item_id}_{uuid.uuid4().hex[:12]}.{ext}"
    media = Path(cfg.media_dir)
    media.mkdir(parents=True, exist_ok=True)
    (media / name).write_bytes(data)

    old = item.get("image_path", "")
    updated = update_item(cfg, item_id, {"image_path": name})
    if old and old != name:
        _remove_image_file(cfg.media_dir, old)
    return updated  # type: ignore[return-value]


def delete_item_image(cfg: Any, item_id: int) -> dict[str, Any]:
    """移除衣物图片并删除磁盘文件。"""
    item = get_item(cfg, item_id)
    updated = update_item(cfg, item_id, {"image_path": ""})
    _remove_image_file(cfg.media_dir, item.get("image_path", ""))
    return updated  # type: ignore[return-value]


def list_wear_logs(cfg: Any, item_id: int = 0, limit: int = 100) -> list[dict[str, Any]]:
    return repo.list_wear_logs(cfg.db_path, item_id=item_id, limit=max(1, min(limit, 500)))


def add_wear_log(cfg: Any, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "请求体必须是 JSON 对象")
    item_id = _int(payload.get("item_id"), "item_id", minimum=1, maximum=10**9)
    get_item(cfg, item_id)
    worn_on = _str(payload.get("worn_on"), "worn_on") or datetime.now().strftime("%Y-%m-%d")
    note = _str(payload.get("note"), "note")
    return repo.insert_wear_log(cfg.db_path, item_id, worn_on, note)


def delete_wear_log(cfg: Any, log_id: int) -> dict[str, Any]:
    if not repo.delete_wear_log(cfg.db_path, log_id):
        raise ApiError(404, "打卡记录不存在")
    return {"deleted": True, "id": log_id}


def build_stats(cfg: Any) -> dict[str, Any]:
    """首屏、统计页与 HA 传感器共用同一份口径。"""
    items = repo.list_items(cfg.db_path)
    owned = [i for i in items if i["status"] == "owned"]
    wishlist = [i for i in items if i["status"] == "wishlist"]

    by_category: dict[str, int] = {}
    by_season: dict[str, int] = {}
    by_location: dict[str, int] = {}
    for item in owned:
        cat = item["category"] or "未分类"
        by_category[cat] = by_category.get(cat, 0) + 1
        for season in [s.strip() for s in item["season"].split(",") if s.strip()]:
            by_season[season] = by_season.get(season, 0) + 1
        loc = item.get("location") or "未填写地点"
        by_location[loc] = by_location.get(loc, 0) + 1

    return {
        "owned_count": len(owned),
        "wishlist_count": len(wishlist),
        "owned_value": round(sum(i["price"] for i in owned), 2),
        "wishlist_value": round(sum(i["price"] for i in wishlist), 2),
        "total_wears": sum(i["wear_count"] for i in owned),
        "by_category": dict(sorted(by_category.items(), key=lambda kv: -kv[1])),
        "by_season": by_season,
        "by_location": dict(sorted(by_location.items(), key=lambda kv: -kv[1])),
        "top_wishlist": sorted(wishlist, key=lambda i: (-i["priority"], -i["price"]))[:5],
        "never_worn": sum(1 for i in owned if i["wear_count"] == 0),
    }


def export_all(cfg: Any) -> dict[str, Any]:
    items = repo.list_items(cfg.db_path)
    logs = repo.list_wear_logs(cfg.db_path, limit=100000)
    return {"version": 1, "items": items, "wear_logs": logs}


def import_all(cfg: Any, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ApiError(400, "备份文件必须是 JSON 对象")
    items = payload.get("items")
    logs = payload.get("wear_logs", [])
    if not isinstance(items, list) or not isinstance(logs, list):
        raise ApiError(400, "备份文件缺少 items 或 wear_logs 列表")
    clean_items = [validate_item(item, keep_meta=True) for item in items]
    repo.replace_all(cfg.db_path, clean_items, logs)
    return {"imported_items": len(clean_items), "imported_wear_logs": len(logs)}
