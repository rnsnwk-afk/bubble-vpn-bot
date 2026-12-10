"""Render the Mini App screens to PNG in headless Chromium (no Telegram needed).

    python -m tests.preview OUT_DIR

Starts the web server on a temp DB in demo mode, signs initData like Telegram
does, stubs window.Telegram.WebApp and screenshots each tab at 390x844.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import sys
import tempfile
import time
from urllib.parse import urlencode

os.environ.setdefault("BOT_TOKEN", "123456:PREVIEW")
os.environ["DEMO_PAYMENTS"] = "1"

from aiohttp import web  # noqa: E402

from bot.config import load_config  # noqa: E402
from bot.db import Database  # noqa: E402
from bot.services.subs import Subs  # noqa: E402
from bot.services.vpn import DemoVPN  # noqa: E402
from bot.webapp import build_app  # noqa: E402

PORT = 8099


def sign(token: str, user: dict) -> str:
    data = {"auth_date": str(int(time.time())), "query_id": "AAE", "user": json.dumps(user, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(data)


class NoBot:
    async def send_message(self, *a, **k):
        return None


STUB = """
window.Telegram = { WebApp: {
  initData: %s, platform: 'ios', ready(){}, expand(){}, setHeaderColor(){}, setBackgroundColor(){},
  disableVerticalSwipes(){}, openLink(u){ window.__opened = u }, openTelegramLink(u){ window.__opened = u },
  openInvoice(u, cb){ cb('cancelled') },
  BackButton: { onClick(){}, show(){}, hide(){} },
  HapticFeedback: { impactOccurred(){}, notificationOccurred(){} } } };
"""


async def main(out: str) -> None:
    from playwright.async_api import async_playwright

    cfg = load_config()
    db = Database(os.path.join(tempfile.mkdtemp(), "p.db"))
    await db.connect()
    subs = Subs(NoBot(), db, cfg, DemoVPN(f"http://127.0.0.1:{PORT}"), None, None)
    runner = web.AppRunner(build_app(db, subs, cfg.bot_token, 86400))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", PORT).start()
    os.makedirs(out, exist_ok=True)
    init = sign(cfg.bot_token, {"id": 777, "first_name": "Зари", "username": "zari"})
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            await page.route("https://telegram.org/js/telegram-web-app.js",
                             lambda r: r.fulfill(body=STUB % json.dumps(init), content_type="text/javascript"))
            url = f"http://127.0.0.1:{PORT}/app/"
            await page.goto(url)
            await page.wait_for_selector(".hero")
            await page.wait_for_timeout(800)
            await page.screenshot(path=f"{out}/1_home_new.png", full_page=True)
            await page.click("[data-tab=plans]")
            await page.screenshot(path=f"{out}/2_plans.png", full_page=True)
            await page.click("[data-plan=m3]")
            await page.wait_for_timeout(300)
            await page.screenshot(path=f"{out}/3_sheet.png")
            await page.click("[data-method=sbp]")       # demo payment -> active subscription
            await page.wait_for_selector(".meter")
            await page.wait_for_timeout(900)
            await page.screenshot(path=f"{out}/4_home_active.png", full_page=True)
            await page.click("[data-tab=connect]")
            await page.screenshot(path=f"{out}/5_connect.png", full_page=True)
            await page.click("[data-tab=profile]")
            await page.screenshot(path=f"{out}/6_profile.png", full_page=True)
            # unauthenticated access must fail
            bad = await page.evaluate("fetch('/api/me', {headers: {'X-Init-Data': 'user=%7B%22id%22%3A1%7D&hash=00'}}).then(r => r.status)")
            print("forged initData ->", bad)
            await browser.close()
    finally:
        await runner.cleanup()
        await db.close()
    print("screens saved to", out)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "preview"))
