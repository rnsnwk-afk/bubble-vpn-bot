"""Live e2e from a real Telegram account: /start, menu button, real initData from Telegram, payment notice.

    API_ID=... API_HASH=... ADMIN_SESSION=.sessions/admin BOT_USERNAME=bot python -m tests.e2e_telethon
"""
from __future__ import annotations

import asyncio
import json
import os
import urllib.parse
import urllib.request as u

from telethon import TelegramClient
from telethon.tl import functions, types

BOT = os.environ["BOT_USERNAME"]
results: list[bool] = []


def check(name: str, cond, extra: str = "") -> None:
    results.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name, extra)


def api(base: str, path: str, init: str, body=None):
    req = u.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                    method="GET" if body is None else "POST",
                    headers={"X-Init-Data": init, "Content-Type": "application/json", "User-Agent": "e2e"})
    return json.load(u.urlopen(req, timeout=20))


async def reply_after(client, bot, last_id: int, timeout: float = 20):
    for _ in range(int(timeout * 2)):
        msgs = [m for m in await client.get_messages(bot, limit=5) if m.id > last_id and not m.out]
        if msgs:
            return msgs[0]
        await asyncio.sleep(0.5)
    return None


async def main() -> None:
    c = TelegramClient(os.environ["ADMIN_SESSION"], int(os.environ["API_ID"]), os.environ["API_HASH"])
    await c.start()
    bot = await c.get_entity(BOT)
    last = (await c.get_messages(bot, limit=1) or [type("M", (), {"id": 0})])[0].id

    sent = await c.send_message(bot, "/start")
    m = await reply_after(c, bot, sent.id)
    check("/start: бот ответил", m, (m.text or "")[:60].replace("\n", " ") if m else "")
    ce = sum(isinstance(x, types.MessageEntityCustomEmoji) for x in (m.entities or [])) if m else 0
    check("/start: баннер-картинка", m and m.photo)
    check("/start: премиум-эмодзи дошли", ce > 0, f"{ce} шт.")
    btn = next((b for row in (m.reply_markup.rows if m and m.reply_markup else []) for b in row.buttons
                if '/app' in str(getattr(b, 'url', '') or getattr(getattr(b, 'type', None), 'url', '') or '')), None)
    url = btn and (getattr(btn, "url", None) or btn.type.url)
    check("в ответе кнопка Mini App", btn, url or "")

    full = await c(functions.users.GetFullUserRequest(bot))
    mb = full.full_user.bot_info.menu_button
    check("кнопка меню «VPN» ведёт в Mini App", isinstance(mb, types.BotMenuButton), getattr(mb, "text", ""))

    # Telegram itself signs initData for this account
    wv = await c(functions.messages.RequestWebViewRequest(peer=bot, bot=bot, platform="ios",
                                                          url=url or None, from_bot_menu=False))
    frag = urllib.parse.urlparse(wv.url).fragment
    init = urllib.parse.parse_qs(frag)["tgWebAppData"][0]
    base = wv.url.split("/app/")[0]
    me = api(base, "/api/me", init)
    check("Mini App принял настоящий initData от Telegram", me["user"]["id"] == (await c.get_me()).id,
          f"days_left={me['sub']['days_left']}")

    # payment -> bot notifies in chat
    last = (await c.get_messages(bot, limit=1))[0].id
    o = api(base, "/api/order", init, {"plan": "m1", "method": "sbp"})
    api(base, f"/api/order/{o['id']}/demo", init, {})
    note = None
    for _ in range(40):
        new = [m for m in await c.get_messages(bot, limit=10) if m.id > last and not m.out]
        note = next((m for m in new if "Оплата прошла" in (m.text or "")), None)
        if note:
            break
        await asyncio.sleep(0.5)
    check("после оплаты бот написал покупателю «Оплата прошла»", note,
          (note.text or "")[:60].replace("\n", " ") if note else "")
    me2 = api(base, "/api/me", init)
    check("подписка продлена на 30 дней", me2["sub"]["days_left"] == me["sub"]["days_left"] + 30,
          f"{me['sub']['days_left']} → {me2['sub']['days_left']}")

    sent = await c.send_message(bot, "/admin")
    m = await reply_after(c, bot, sent.id)
    check("/admin: статистика для админа", m and m.text, (m.text or "")[:60].replace("\n", " ") if m else "")
    await c.disconnect()
    print(f"\n{sum(results)}/{len(results)} passed")


asyncio.run(main())
