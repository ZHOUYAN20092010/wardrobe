"""
数据层基础：连接管理 + 建表。

设计要点（沿用「我的奋斗」加载项的做法）：
- 显式 contextmanager，不用 `with sqlite3.connect(...)` —— 那个不会关连接；
- 全局串行锁：SQLite 是单写多读，串行化写入避免 "database is locked"；
- WAL 模式：读不阻塞写；
- 表结构只在这里定义一次。

【加字段时】
改 SCHEMA 后，同步 repository 里的 COLUMNS / INSERT 列表，
并在 _MIGRATIONS 里补一行加列语句（老库不会自动重建）。
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Iterator

_LOCK = Lock()

SCHEMA = """
-- 衣物主表：已拥有（owned）与想买（wishlist）共用一张表，靠 status 区分。
-- 这样「想买 → 已购入」只需改一个字段，购买信息不会丢。
CREATE TABLE IF NOT EXISTS items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,                 -- 名称
    status        TEXT NOT NULL DEFAULT 'owned', -- owned / wishlist
    category      TEXT NOT NULL DEFAULT '',      -- 大类：上衣 / 外套 / 裤装 / 裙装 / 鞋履 / 配饰 / ...
    subcategory   TEXT NOT NULL DEFAULT '',      -- 子类：T恤 / 衬衫 / 卫衣 / ...
    brand         TEXT NOT NULL DEFAULT '',      -- 品牌
    color         TEXT NOT NULL DEFAULT '',      -- 颜色
    size          TEXT NOT NULL DEFAULT '',      -- 尺码
    season        TEXT NOT NULL DEFAULT '',      -- 逗号分隔：春,夏,秋,冬
    occasion      TEXT NOT NULL DEFAULT '',      -- 场合：通勤 / 休闲 / 运动 / 正式（可自定义）
    location      TEXT NOT NULL DEFAULT '',      -- 存放地点：主卧衣柜 / 衣帽间 / 储物间（可自定义）
    price         REAL NOT NULL DEFAULT 0,       -- owned=购入价；wishlist=预期价
    currency      TEXT NOT NULL DEFAULT 'CNY',
    purchase_date TEXT NOT NULL DEFAULT '',      -- 购入日期 YYYY-MM-DD
    source        TEXT NOT NULL DEFAULT '',      -- 购买渠道 / 店铺
    link          TEXT NOT NULL DEFAULT '',      -- 商品链接（想买时常用）
    image_path    TEXT NOT NULL DEFAULT '',      -- 预留：图片文件名
    tags          TEXT NOT NULL DEFAULT '',      -- 逗号分隔标签
    priority      INTEGER NOT NULL DEFAULT 3,    -- 想买优先级 1~5
    rating        INTEGER NOT NULL DEFAULT 0,    -- 满意度 0~5
    wear_count    INTEGER NOT NULL DEFAULT 0,    -- 穿着次数（打卡累加）
    note          TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL DEFAULT '',
    updated_at    TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_items_status ON items(status);
CREATE INDEX IF NOT EXISTS idx_items_category ON items(category);
CREATE INDEX IF NOT EXISTS idx_items_updated ON items(updated_at);

-- 穿着打卡：后续用来算「最常穿 / 闲置提醒」，框架阶段先建表和基础接口
CREATE TABLE IF NOT EXISTS wear_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id    INTEGER NOT NULL,
    worn_on    TEXT NOT NULL,                -- YYYY-MM-DD
    note       TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_wear_item ON wear_logs(item_id);
CREATE INDEX IF NOT EXISTS idx_wear_day ON wear_logs(worn_on);

-- 自定义选项值：用户在表单里新建过的下拉/标签值，独立于衣物持久保存
CREATE TABLE IF NOT EXISTS option_values (
    field TEXT NOT NULL,                     -- 对应 items 的列名，如 occasion / location / tags
    value TEXT NOT NULL,
    PRIMARY KEY (field, value)
);
CREATE INDEX IF NOT EXISTS idx_option_field ON option_values(field);

-- 杂项键值：预留给配置与迁移标记
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);
"""

# 轻量迁移：老库缺列时在这里补，只做「加列」，不改类型、不删列。
_MIGRATIONS: tuple[tuple[str, str, str], ...] = (
    ("items", "location", "TEXT NOT NULL DEFAULT ''"),
)


@contextmanager
def connect(db_path: str) -> Iterator[sqlite3.Connection]:
    """
    打开连接并保证关闭。
    正常退出自动 commit，异常自动 rollback，最后一定 close。
    """
    target = Path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    with _LOCK:
        conn = sqlite3.connect(str(target), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db(db_path: str) -> None:
    """启动时建表 + 补列。CREATE TABLE IF NOT EXISTS，重复调用安全。"""
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        _apply_migrations(conn)


def _apply_migrations(conn: sqlite3.Connection) -> None:
    """缺哪列补哪列。"""
    for table, column, ddl in _MIGRATIONS:
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        if column not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
