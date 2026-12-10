from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

DEFAULT_PLANS = [
    {"id": "m1", "title": "Месяц", "days": 30, "rub": 149, "stars": 99, "gb": 0, "devices": 3},
    {"id": "m3", "title": "3 месяца", "days": 90, "rub": 399, "stars": 259, "gb": 0, "devices": 3, "badge": "−10%"},
    {"id": "y1", "title": "Год", "days": 365, "rub": 1290, "stars": 849, "gb": 0, "devices": 5, "badge": "−28%"},
]


@dataclass(frozen=True)
class Config:
    bot_token: str
    db_path: str
    admin_ids: frozenset[int]
    brand: str
    support_username: str | None
    plans: list[dict] = field(default_factory=list)
    trial_days: int = 3
    trial_gb: int = 10
    # web app
    webapp_url: str = ""        # public HTTPS URL (tunnel or your domain)
    webapp_host: str = "127.0.0.1"
    webapp_port: int = 8088
    init_data_ttl: int = 86400
    # VPN panel
    vpn_mode: str = "demo"      # demo | xui
    xui_url: str = ""
    xui_token: str = ""
    xui_inbound_ids: tuple[int, ...] = ()
    xui_sub_base: str = ""      # e.g. https://vpn.example.com:2096/sub/
    # payments
    platega_merchant_id: str | None = None
    platega_secret: str | None = None
    platega_base: str = "https://api.payplatform.cc"
    cryptobot_token: str | None = None
    cryptobot_testnet: bool = False
    demo_payments: bool = False
    order_ttl_min: int = 20

    def plan(self, pid: str) -> dict | None:
        return next((p for p in self.plans if p["id"] == pid), None)


def load_config() -> Config:
    load_dotenv()
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN не задан (см. .env.example)")
    plans_raw = os.getenv("PLANS_JSON", "").strip()
    return Config(
        bot_token=token,
        db_path=os.getenv("DB_PATH", "vpn.db"),
        admin_ids=frozenset(int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x),
        brand=os.getenv("BRAND", "Bubble VPN"),
        support_username=(os.getenv("SUPPORT_USERNAME") or "").lstrip("@") or None,
        plans=json.loads(plans_raw) if plans_raw else DEFAULT_PLANS,
        trial_days=int(os.getenv("TRIAL_DAYS", "3")),
        trial_gb=int(os.getenv("TRIAL_GB", "10")),
        webapp_url=os.getenv("WEBAPP_URL", "").rstrip("/"),
        webapp_host=os.getenv("WEBAPP_HOST", "127.0.0.1"),
        webapp_port=int(os.getenv("WEBAPP_PORT", "8088")),
        vpn_mode=os.getenv("VPN_MODE", "demo").lower(),
        xui_url=os.getenv("XUI_URL", "").rstrip("/"),
        xui_token=os.getenv("XUI_TOKEN", ""),
        xui_inbound_ids=tuple(int(x) for x in os.getenv("XUI_INBOUND_IDS", "").split(",") if x.strip()),
        xui_sub_base=os.getenv("XUI_SUB_BASE", ""),
        platega_merchant_id=os.getenv("PLATEGA_MERCHANT_ID") or None,
        platega_secret=os.getenv("PLATEGA_SECRET") or None,
        platega_base=os.getenv("PLATEGA_BASE", "https://api.payplatform.cc").rstrip("/"),
        cryptobot_token=os.getenv("CRYPTOBOT_TOKEN") or None,
        cryptobot_testnet=os.getenv("CRYPTOBOT_TESTNET", "0") == "1",
        demo_payments=os.getenv("DEMO_PAYMENTS", "0") == "1",
        order_ttl_min=int(os.getenv("ORDER_TTL_MIN", "20")),
    )
