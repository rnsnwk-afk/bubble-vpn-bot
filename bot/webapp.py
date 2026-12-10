"""HTTP side: the Mini App (static files) and its JSON API.

Every API call carries Telegram's signed `initData` (header X-Init-Data).
It is verified with HMAC-SHA256 (key = HMAC("WebAppData", bot_token)) and
must be fresh; the user id is taken ONLY from that signed data, so one user
can never read or buy for another.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web

from bot.db import Database
from bot.services.subs import Subs, SubsError

log = logging.getLogger(__name__)
STATIC = Path(__file__).resolve().parent.parent / "webapp"


def check_init_data(init_data: str, bot_token: str, max_age: int) -> dict | None:
    """Returns the Telegram user dict if initData is authentic and fresh."""
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
    except ValueError:
        return None
    received = pairs.pop("hash", None)
    if not received:
        return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        return None
    try:
        if time.time() - int(pairs.get("auth_date", "0")) > max_age:
            return None
        user = json.loads(pairs.get("user", "{}"))
    except ValueError:
        return None
    return user if isinstance(user, dict) and isinstance(user.get("id"), int) else None


def build_app(db: Database, subs: Subs, bot_token: str, max_age: int) -> web.Application:
    @web.middleware
    async def auth(request: web.Request, handler):
        if not request.path.startswith("/api/"):
            return await handler(request)
        user = check_init_data(request.headers.get("X-Init-Data", ""), bot_token, max_age)
        if not user:
            return web.json_response({"error": "unauthorized"}, status=401)
        request["tg"] = user
        return await handler(request)

    @web.middleware
    async def security_headers(request: web.Request, handler):
        resp = await handler(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    async def user_row(request: web.Request):
        tg = request["tg"]
        return await db.upsert_user(tg["id"], tg.get("username"), tg.get("first_name"))

    async def body(request: web.Request) -> dict:
        try:
            data = await request.json()
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}

    def err(e: Exception, status: int = 400) -> web.Response:
        return web.json_response({"error": str(e)}, status=status)

    async def me(request: web.Request) -> web.Response:
        return web.json_response(await subs.state(await user_row(request)))

    async def links(request: web.Request) -> web.Response:
        u = await user_row(request)
        if u["expires_at"] <= time.time():
            return err(SubsError("Подписка не активна"), 403)
        return web.json_response({"url": subs.vpn.sub_url(u["sub_id"]), "links": await subs.vpn.links(u["sub_id"])})

    async def trial(request: web.Request) -> web.Response:
        u = await user_row(request)
        try:
            await subs.trial(u["user_id"])
        except SubsError as e:
            return err(e)
        return web.json_response(await subs.state(await db.get_user(u["user_id"])))

    async def order(request: web.Request) -> web.Response:
        u = await user_row(request)
        data = await body(request)
        try:
            return web.json_response(await subs.create_order(u["user_id"], str(data.get("plan", "")),
                                                             str(data.get("method", ""))))
        except SubsError as e:
            return err(e)

    async def order_status(request: web.Request) -> web.Response:
        u = await user_row(request)
        try:
            st = await subs.order_status(u["user_id"], int(request.match_info["oid"]))
        except (SubsError, ValueError) as e:
            return err(e, 404)
        return web.json_response({"status": st})

    async def demo_pay(request: web.Request) -> web.Response:
        u = await user_row(request)
        try:
            await subs.demo_pay(u["user_id"], int(request.match_info["oid"]))
        except (SubsError, ValueError) as e:
            return err(e)
        return web.json_response({"status": "paid"})

    async def demo_sub(request: web.Request) -> web.Response:
        """Demo subscription endpoint (the real one is served by 3x-ui)."""
        if subs.vpn.name != "demo":
            raise web.HTTPNotFound()
        import base64
        return web.Response(text=base64.b64encode("\n".join(await subs.vpn.links(request.match_info["sid"]))
                                                  .encode()).decode())

    async def index(request: web.Request) -> web.FileResponse:
        resp = web.FileResponse(STATIC / "index.html")
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    app = web.Application(middlewares=[security_headers, auth], client_max_size=16 * 1024)
    app.router.add_get("/api/me", me)
    app.router.add_get("/api/links", links)
    app.router.add_post("/api/trial", trial)
    app.router.add_post("/api/order", order)
    app.router.add_get(r"/api/order/{oid:\d+}", order_status)
    app.router.add_post(r"/api/order/{oid:\d+}/demo", demo_pay)
    app.router.add_get(r"/sub/{sid:[0-9a-f]{16}}", demo_sub)
    app.router.add_get("/app/", index)
    app.router.add_get("/", lambda r: web.HTTPFound("/app/"))
    app.router.add_static("/app/static/", STATIC / "static", show_index=False)
    return app
