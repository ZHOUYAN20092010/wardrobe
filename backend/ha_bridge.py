"""
HA 桥接：把衣橱汇总写进 Home Assistant 的传感器实体。

只同步汇总，不同步明细 —— 每件衣物的详情灌进 HA 的 recorder 会撑爆数据库，
仪表盘上也只需要「拥有几件 / 想买几件 / 总价值 / 累计穿着」。

【要加传感器】
在 push_states() 的 entities 字典里加一条即可，entity_id 用 sensor.wardrobe_xxx，
HA 会自动创建。失败策略：任何一个推失败只记 warning，绝不影响主流程。
"""

from __future__ import annotations

import logging
from typing import Any

import aiohttp

log = logging.getLogger("wardrobe.ha")

TIMEOUT = aiohttp.ClientTimeout(total=8)


async def push_states(cfg: Any, stats: dict[str, Any]) -> None:
    """推送 4 个汇总传感器。stats 来自 service.build_stats()。"""
    if not cfg.ha_enabled:
        return

    headers = {
        "Authorization": f"Bearer {cfg.ha_token}",
        "Content-Type": "application/json",
    }

    entities = {
        "sensor.wardrobe_owned": {
            "state": str(stats["owned_count"]),
            "attributes": {
                "friendly_name": "已拥有衣物",
                "icon": "mdi:hanger",
                "unit_of_measurement": "件",
                "未穿过": stats["never_worn"],
                "分类分布": stats["by_category"],
            },
        },
        "sensor.wardrobe_wishlist": {
            "state": str(stats["wishlist_count"]),
            "attributes": {
                "friendly_name": "心愿单",
                "icon": "mdi:heart-outline",
                "unit_of_measurement": "件",
                "预期总价": stats["wishlist_value"],
            },
        },
        "sensor.wardrobe_owned_value": {
            "state": str(stats["owned_value"]),
            "attributes": {
                "friendly_name": "衣橱总价值",
                "icon": "mdi:cash",
                "unit_of_measurement": "CNY",
            },
        },
        "sensor.wardrobe_total_wears": {
            "state": str(stats["total_wears"]),
            "attributes": {
                "friendly_name": "累计穿着",
                "icon": "mdi:tshirt-crew-outline",
                "unit_of_measurement": "次",
            },
        },
    }

    async with aiohttp.ClientSession(timeout=TIMEOUT, headers=headers) as session:
        for entity_id, body in entities.items():
            try:
                async with session.post(
                    f"{cfg.ha_url}/api/states/{entity_id}", json=body
                ) as resp:
                    if resp.status >= 400:
                        log.warning(
                            "HA rejected %s: %s %s", entity_id, resp.status, await resp.text()
                        )
            except Exception:
                log.warning("push %s failed", entity_id, exc_info=True)
