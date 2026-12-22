"""
SQL 层：只负责读写，不写业务规则、不做输入校验。

所有函数自己开连接（db.connect），因此每个函数都是一次完整事务。
需要跨表原子操作时（如穿着打卡同时更新 wear_count），在本层用同一个 connect 完成。

【加字段时】
同步 db.py 的 SCHEMA 和下面的 COLUMNS，再在 service.validate_item 里加校验。
"""

from __future__ import annotations

import sqlite3
from typing import Any

import db

COLUMNS: tuple[str, ...] = (
    "name",
    "status",
    "category",
    "subcategory",
    "brand",
    "color",
    "size",
    "season",
    "occasion",
    "location",
    "price",
    "currency",
    "purchase_date",
    "source",
    "link",
    "image_path",
    "tags",
    "priority",
    "rating",
    "wear_count",
    "note",
    "created_at",
    "updated_at",
)


def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


# 会进入自定义选项池的字段；season / tags 为逗号分隔，需要拆开存
OPTION_COLUMNS: tuple[str, ...] = (
    "category", "subcategory", "brand", "color", "size",
    "season", "occasion", "location", "tags", "source",
)
MULTI_OPTION_COLUMNS = frozenset({"season", "tags"})


def _sync_option_values(conn: sqlite3.Connection, data: dict[str, Any]) -> None:
    """把本次写入的字段值顺手记入自定义选项池，同一事务完成。"""
    for field in OPTION_COLUMNS:
        raw = data.get(field)
        if raw is None:
            continue
        parts = raw.split(",") if field in MULTI_OPTION_COLUMNS else [str(raw)]
        for part in parts:
            value = str(part).strip()
            if value:
                conn.execute(
                    "INSERT OR IGNORE INTO option_values (field, value) VALUES (?, ?)",
                    (field, value),
                )


def list_items(
    db_path: str,
    status: str = "",
    category: str = "",
    q: str = "",
    season: str = "",
    location: str = "",
) -> list[dict[str, Any]]:
    """条件查询；各条件可组合，q 模糊匹配名称/品牌/标签/地点/备注。"""
    clauses: list[str] = []
    params: list[Any] = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if category:
        clauses.append("category = ?")
        params.append(category)
    if season:
        clauses.append("(',' || season || ',') LIKE ?")
        params.append(f"%,{season},%")
    if location:
        clauses.append("location = ?")
        params.append(location)
    if q:
        like = f"%{q}%"
        clauses.append(
            "(name LIKE ? OR brand LIKE ? OR tags LIKE ? OR location LIKE ? OR note LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"SELECT * FROM items{where} ORDER BY updated_at DESC, id DESC"
    with db.connect(db_path) as conn:
        return [dict(r) for r in conn.execute(sql, params)]


def get_item(db_path: str, item_id: int) -> dict[str, Any] | None:
    with db.connect(db_path) as conn:
        return _row(conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone())


def insert_item(db_path: str, data: dict[str, Any]) -> dict[str, Any]:
    keys = tuple(k for k in COLUMNS if k in data)
    placeholders = ",".join("?" for _ in keys)
    sql = f"INSERT INTO items ({','.join(keys)}) VALUES ({placeholders})"
    with db.connect(db_path) as conn:
        cur = conn.execute(sql, [data[k] for k in keys])
        _sync_option_values(conn, data)
        row = conn.execute("SELECT * FROM items WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)  # type: ignore[arg-type]


def update_item(db_path: str, item_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
    keys = tuple(k for k in COLUMNS if k in data and k not in ("created_at",))
    if not keys:
        return get_item(db_path, item_id)
    sets = ",".join(f"{k} = ?" for k in keys)
    with db.connect(db_path) as conn:
        conn.execute(
            f"UPDATE items SET {sets} WHERE id = ?",
            [*[data[k] for k in keys], item_id],
        )
        _sync_option_values(conn, data)
        return _row(conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone())


def delete_item(db_path: str, item_id: int) -> bool:
    with db.connect(db_path) as conn:
        conn.execute("DELETE FROM wear_logs WHERE item_id = ?", (item_id,))
        cur = conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        return cur.rowcount > 0


def list_wear_logs(db_path: str, item_id: int = 0, limit: int = 100) -> list[dict[str, Any]]:
    if item_id:
        sql = "SELECT * FROM wear_logs WHERE item_id = ? ORDER BY worn_on DESC, id DESC LIMIT ?"
        params: list[Any] = [item_id, limit]
    else:
        sql = "SELECT * FROM wear_logs ORDER BY worn_on DESC, id DESC LIMIT ?"
        params = [limit]
    with db.connect(db_path) as conn:
        return [dict(r) for r in conn.execute(sql, params)]


def insert_wear_log(db_path: str, item_id: int, worn_on: str, note: str) -> dict[str, Any]:
    """打卡 + 递增 wear_count，同一个事务里完成。"""
    with db.connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO wear_logs (item_id, worn_on, note, created_at) VALUES (?, ?, ?, ?)",
            (item_id, worn_on, note, _now()),
        )
        conn.execute(
            "UPDATE items SET wear_count = wear_count + 1, updated_at = ? WHERE id = ?",
            (_now(), item_id),
        )
        row = conn.execute("SELECT * FROM wear_logs WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)  # type: ignore[arg-type]


def delete_wear_log(db_path: str, log_id: int) -> bool:
    """删除打卡同时把 wear_count 减回去（不低于 0）。"""
    with db.connect(db_path) as conn:
        row = conn.execute("SELECT item_id FROM wear_logs WHERE id = ?", (log_id,)).fetchone()
        if row is None:
            return False
        conn.execute("DELETE FROM wear_logs WHERE id = ?", (log_id,))
        conn.execute(
            "UPDATE items SET wear_count = MAX(0, wear_count - 1) WHERE id = ?",
            (row["item_id"],),
        )
        return True


def replace_all(db_path: str, items: list[dict[str, Any]], wear_logs: list[dict[str, Any]]) -> None:
    """导入：一次事务内全量替换 items 与 wear_logs。"""
    with db.connect(db_path) as conn:
        conn.execute("DELETE FROM wear_logs")
        conn.execute("DELETE FROM items")
        conn.execute("DELETE FROM option_values")
        for item in items:
            keys = tuple(k for k in ("id",) + COLUMNS if k in item)
            placeholders = ",".join("?" for _ in keys)
            conn.execute(
                f"INSERT INTO items ({','.join(keys)}) VALUES ({placeholders})",
                [item[k] for k in keys],
            )
            _sync_option_values(conn, item)
        for log in wear_logs:
            conn.execute(
                "INSERT INTO wear_logs (id, item_id, worn_on, note, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    log.get("id"),
                    log.get("item_id"),
                    log.get("worn_on", ""),
                    log.get("note", ""),
                    log.get("created_at", ""),
                ),
            )


def list_option_values(db_path: str) -> dict[str, list[str]]:
    """返回用户创建过/用过的自定义选项，按字段分组。"""
    with db.connect(db_path) as conn:
        rows = conn.execute("SELECT field, value FROM option_values ORDER BY value").fetchall()
    result: dict[str, list[str]] = {}
    for row in rows:
        result.setdefault(row["field"], []).append(row["value"])
    return result


def add_option_value(db_path: str, field: str, values: list[str]) -> None:
    """显式新建选项值（前端在下拉里点「新建」时调用）。"""
    with db.connect(db_path) as conn:
        for value in values:
            conn.execute(
                "INSERT OR IGNORE INTO option_values (field, value) VALUES (?, ?)",
                (field, value),
            )


def _now() -> str:
    from datetime import datetime

    return datetime.now().isoformat(timespec="seconds")
