"""Offline tests: Telegram initData auth, subscription maths, payments, 3x-ui adapter, API isolation.

    python -m unittest -v tests.test_vpn
"""
from __future__ import annotations

import os
import tempfile
import time
import unittest
from dataclasses import replace
from types import SimpleNamespace

os.environ.setdefault("BOT_TOKEN", "123456:TEST")

from aiohttp import web  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from bot.config import load_config  # noqa: E402
from bot.db import Database, now  # noqa: E402
from bot.services.subs import Subs, SubsError  # noqa: E402
from bot.services.vpn import GB, XUI, DemoVPN, VpnError  # noqa: E402
from bot.webapp import build_app, check_init_data  # noqa: E402
from tests.preview import sign  # noqa: E402

TOKEN = "123456:TEST"
U1, U2, ADMIN = 101, 202, 999


class FakeBot:
    def __init__(self):
        self.sent, self.links = [], []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text))

    async def create_invoice_link(self, **kw):
        self.links.append(kw)
        return "https://t.me/$invoice"

    async def me(self):
        return SimpleNamespace(username="vpn_bot")


class InitDataTest(unittest.TestCase):
    def test_valid_and_tampered(self):
        init = sign(TOKEN, {"id": 5, "first_name": "A"})
        self.assertEqual(check_init_data(init, TOKEN, 3600)["id"], 5)
        self.assertIsNone(check_init_data(init, "999:OTHER", 3600))              # другой бот
        self.assertIsNone(check_init_data(init.replace("%22id%22%3A5", "%22id%22%3A6"), TOKEN, 3600))  # подмена id
        self.assertIsNone(check_init_data("", TOKEN, 3600))
        self.assertIsNone(check_init_data("user=%7B%7D", TOKEN, 3600))

    def test_expired(self):
        init = sign(TOKEN, {"id": 5})
        self.assertIsNone(check_init_data(init, TOKEN, -1))


class Base(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = Database(os.path.join(tempfile.mkdtemp(), "v.db"))
        await self.db.connect()
        self.cfg = replace(load_config(), admin_ids=frozenset({ADMIN}), demo_payments=True, webapp_url="https://x")
        self.bot = FakeBot()
        self.vpn = DemoVPN("https://x")
        self.subs = Subs(self.bot, self.db, self.cfg, self.vpn, None, None)
        for u in (U1, U2):
            await self.db.upsert_user(u, f"u{u}", "Test")

    async def asyncTearDown(self):
        await self.db.close()

    async def user(self, uid=U1):
        return await self.db.get_user(uid)


class SubsTest(Base):
    async def test_trial_once_and_synced(self):
        await self.subs.trial(U1)
        u = await self.user()
        self.assertAlmostEqual(u["expires_at"], now() + 3 * 86400, delta=5)
        self.assertEqual(u["sync_needed"], 0)
        self.assertEqual(self.vpn.clients["tg101"]["gb"], 10)
        with self.assertRaises(SubsError):
            await self.subs.trial(U1)

    async def test_no_reminder_right_after_trial(self):
        await self.subs.trial(U1)
        await self.subs.tick()
        self.assertFalse(any("через 3 дня" in t for _, t in self.bot.sent))

    async def test_payment_extends_from_current_expiry(self):
        await self.subs.trial(U1)
        before = (await self.user())["expires_at"]
        o = await self.subs.create_order(U1, "m1", "sbp")
        await self.subs.demo_pay(U1, o["id"])
        self.assertEqual((await self.user())["expires_at"], before + 30 * 86400)  # trial days kept
        self.assertEqual(self.vpn.clients["tg101"]["gb"], 0)                       # unlimited now
        self.assertEqual(self.vpn.clients["tg101"]["exp"], (await self.user())["expires_at"] * 1000)

    async def test_payment_applied_once(self):
        o = await self.subs.create_order(U1, "m1", "sbp")
        self.assertTrue(await self.subs.apply(o["id"], "x"))
        exp = (await self.user())["expires_at"]
        self.assertFalse(await self.subs.apply(o["id"], "x"))
        self.assertEqual((await self.user())["expires_at"], exp)
        self.assertEqual(sum("Оплата прошла" in t for _, t in self.bot.sent), 1)

    async def test_expired_sub_extends_from_now(self):
        await self.db._exec("UPDATE users SET expires_at = ? WHERE user_id = ?", (now() - 10 * 86400, U1))
        o = await self.subs.create_order(U1, "m3", "crypto")
        await self.subs.demo_pay(U1, o["id"])
        self.assertAlmostEqual((await self.user())["expires_at"], now() + 90 * 86400, delta=5)

    async def test_stars_invoice_and_checks(self):
        o = await self.subs.create_order(U1, "y1", "stars")
        link = self.bot.links[-1]
        self.assertEqual((link["currency"], link["prices"][0].amount), ("XTR", 849))
        payload = link["payload"]
        self.assertIsNone(await self.subs.stars_precheck(payload, U1, "XTR", 849))
        self.assertIsNotNone(await self.subs.stars_precheck(payload, U2, "XTR", 849))   # чужой счёт
        self.assertIsNotNone(await self.subs.stars_precheck(payload, U1, "XTR", 1))     # не та сумма
        self.assertIsNotNone(await self.subs.stars_precheck(payload[:-2] + "00", U1, "XTR", 849))  # подделка
        self.assertTrue(await self.subs.stars_paid(payload, U1, "XTR", 849, "ch1"))
        self.assertFalse(await self.subs.stars_paid(payload, U1, "XTR", 849, "ch1"))
        self.assertEqual(o["amount"], 849)

    async def test_demo_pay_owner_only(self):
        o = await self.subs.create_order(U1, "m1", "sbp")
        with self.assertRaises(SubsError):
            await self.subs.demo_pay(U2, o["id"])

    async def test_bad_plan_and_method(self):
        with self.assertRaises(SubsError):
            await self.subs.create_order(U1, "nope", "sbp")
        self.subs.cfg = replace(self.cfg, demo_payments=False)
        with self.assertRaises(SubsError):
            await self.subs.create_order(U1, "m1", "sbp")

    async def test_reminders_once(self):
        await self.db._exec("UPDATE users SET expires_at = ? WHERE user_id = ?", (now() + 2 * 86400, U1))
        await self.subs.tick()
        await self.subs.tick()
        self.assertEqual(sum("через 3 дня" in t for _, t in self.bot.sent), 1)

    async def test_failed_sync_is_retried(self):
        class Broken(DemoVPN):
            fail = True

            async def upsert(self, *a):
                if self.fail:
                    raise VpnError("panel down")
                await super().upsert(*a)
        self.subs.vpn = Broken("https://x")
        await self.subs.trial(U1)
        self.assertEqual((await self.user())["sync_needed"], 1)
        self.subs.vpn.fail = False
        await self.subs.tick()
        self.assertEqual((await self.user())["sync_needed"], 0)


class XuiTest(unittest.IsolatedAsyncioTestCase):
    """The adapter against a fake 3x-ui that implements the v3 endpoints."""

    async def asyncSetUp(self):
        self.clients: dict[str, dict] = {}
        self.auth: list[str] = []

        async def add(r):
            self.auth.append(r.headers.get("Authorization"))
            b = await r.json()
            c = b["client"]
            if c["email"] in self.clients:
                return web.json_response({"success": False, "msg": "duplicate email"})
            self.clients[c["email"]] = {**c, "inboundIds": b["inboundIds"]}
            return web.json_response({"success": True, "obj": {}})

        async def update(r):
            e = r.match_info["email"]
            if e not in self.clients:
                return web.json_response({"success": False, "msg": "client not found"})
            self.clients[e].update(await r.json())
            return web.json_response({"success": True, "obj": {}})

        async def traffic(r):
            c = self.clients.get(r.match_info["email"])
            return web.json_response({"success": True, "obj": c and {"up": 5, "down": 10, "total": c["totalGB"]}})

        app = web.Application()
        app.router.add_post("/panel/api/clients/add", add)
        app.router.add_post("/panel/api/clients/update/{email}", update)
        app.router.add_get("/panel/api/clients/traffic/{email}", traffic)
        self.server = TestServer(app)
        await self.server.start_server()
        self.xui = XUI(str(self.server.make_url("")).rstrip("/"), "tok", (3, 5), "https://vpn.example/sub")

    async def asyncTearDown(self):
        await self.xui.close()
        await self.server.close()

    async def test_create_then_update(self):
        exp = (int(time.time()) + 86400) * 1000
        await self.xui.upsert(42, "abcd1234abcd1234", exp, 10, 3)
        c = self.clients["tg42"]
        self.assertEqual((c["subId"], c["tgId"], c["expiryTime"], c["totalGB"], c["limitIp"], c["inboundIds"]),
                         ("abcd1234abcd1234", 42, exp, 10 * GB, 3, [3, 5]))
        self.assertEqual(self.auth, ["Bearer tok"])
        await self.xui.upsert(42, "abcd1234abcd1234", exp + 1000, 0, 5)  # update, no duplicate
        self.assertEqual((self.clients["tg42"]["expiryTime"], self.clients["tg42"]["limitIp"]), (exp + 1000, 5))
        t = await self.xui.traffic(42)
        self.assertEqual(t.used, 15)
        self.assertEqual(self.xui.sub_url("abc"), "https://vpn.example/sub/abc")

    def test_requires_config(self):
        with self.assertRaises(VpnError):
            XUI("", "", (), "")


class ApiTest(Base):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.client = TestClient(TestServer(build_app(self.db, self.subs, TOKEN, 3600)))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        await super().asyncTearDown()

    def h(self, uid):
        return {"X-Init-Data": sign(TOKEN, {"id": uid, "first_name": "T"})}

    async def test_unauthorized(self):
        r = await self.client.get("/api/me")
        self.assertEqual(r.status, 401)
        r = await self.client.get("/api/me", headers={"X-Init-Data": sign("1:WRONG", {"id": U1})})
        self.assertEqual(r.status, 401)

    async def test_flow_and_isolation(self):
        me = await (await self.client.get("/api/me", headers=self.h(U1))).json()
        self.assertFalse(me["sub"]["active"])
        self.assertTrue(me["sub"]["trial_available"])
        r = await self.client.post("/api/order", json={"plan": "m1", "method": "sbp"}, headers=self.h(U1))
        oid = (await r.json())["id"]
        # another user can neither see nor pay this order
        self.assertEqual((await self.client.get(f"/api/order/{oid}", headers=self.h(U2))).status, 404)
        self.assertEqual((await self.client.post(f"/api/order/{oid}/demo", headers=self.h(U2))).status, 400)
        self.assertEqual((await self.client.post(f"/api/order/{oid}/demo", headers=self.h(U1))).status, 200)
        st = await (await self.client.get(f"/api/order/{oid}", headers=self.h(U1))).json()
        self.assertEqual(st["status"], "paid")
        me = await (await self.client.get("/api/me", headers=self.h(U1))).json()
        self.assertTrue(me["sub"]["active"])
        self.assertEqual(me["sub"]["days_left"], 30)
        links = await (await self.client.get("/api/links", headers=self.h(U1))).json()
        self.assertTrue(links["links"][0].startswith("vless://"))
        self.assertEqual((await self.client.get("/api/links", headers=self.h(U2))).status, 403)

    async def test_static_served(self):
        r = await self.client.get("/app/")
        self.assertEqual(r.status, 200)
        self.assertIn("telegram-web-app.js", await r.text())
        self.assertEqual((await self.client.get("/app/static/../../bot/config.py")).status, 404)


if __name__ == "__main__":
    unittest.main()
