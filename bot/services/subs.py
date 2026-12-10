"""Subscriptions: plans, orders, payments (Stars / SBP / CryptoBot / demo),
applying a payment exactly once, syncing the VPN panel, expiry reminders."""
from __future__ import annotations

import asyncio
import logging
import secrets
from decimal import Decimal

from aiogram import Bot
from aiogram.types import LabeledPrice

from bot import keyboards as kb
from bot import texts
from bot.config import Config
from bot.db import Database, now
from bot.services.cryptobot import CryptoBot, CryptoBotError
from bot.services.platega import Platega, PlategaError
from bot.services.tg import tg_call
from bot.services.vpn import DemoVPN, VpnError, XUI

log = logging.getLogger(__name__)


class SubsError(Exception):
    """Shown to the user as is."""


def parse_ref(ref: str) -> tuple[int, str] | None:
    p = (ref or "").split(":")
    return (int(p[1]), p[2]) if len(p) == 3 and p[0] == "o" and p[1].isdigit() else None


class Subs:
    def __init__(self, bot: Bot, db: Database, cfg: Config, vpn: DemoVPN | XUI,
                 platega: Platega | None, crypto: CryptoBot | None) -> None:
        self.bot, self.db, self.cfg, self.vpn = bot, db, cfg, vpn
        self.platega, self.crypto = platega, crypto
        self._locks: dict[int, asyncio.Lock] = {}

    def methods(self) -> list[str]:
        out = ["stars"]
        if self.platega or self.cfg.demo_payments:
            out.append("sbp")
        if self.crypto or self.cfg.demo_payments:
            out.append("crypto")
        return out

    # ---- state for the mini app ---------------------------------------------------------
    async def state(self, user) -> dict:
        t = None
        active = user["expires_at"] > now()
        if active:
            t = await self.vpn.traffic(user["user_id"])
        return {
            "brand": self.cfg.brand,
            "user": {"id": user["user_id"], "name": user["first_name"] or "друг"},
            "sub": {
                "active": active,
                "expires_at": user["expires_at"],
                "days_left": max(0, (user["expires_at"] - now() + 86399) // 86400) if active else 0,
                "total_gb": user["total_gb"],
                "used_bytes": t.used if t else 0,
                "devices": user["devices"],
                "url": self.vpn.sub_url(user["sub_id"]) if user["expires_at"] else None,
                "trial_available": not user["trial_used"] and user["expires_at"] == 0,
            },
            "plans": self.cfg.plans,
            "trial": {"days": self.cfg.trial_days, "gb": self.cfg.trial_gb},
            "methods": self.methods(),
            "demo": self.cfg.demo_payments,
            "support": self.cfg.support_username,
            "payments": [{"id": o["id"], "plan": o["plan_id"], "method": o["method"], "amount": o["amount"],
                          "paid_at": o["paid_at"]} for o in await self.db.user_payments(user["user_id"])],
        }

    # ---- trial ---------------------------------------------------------------------------
    async def trial(self, user_id: int) -> None:
        if not await self.db.take_trial(user_id, self.cfg.trial_days, self.cfg.trial_gb):
            raise SubsError("Пробный период уже использован")
        await self.sync(user_id)

    # ---- orders ----------------------------------------------------------------------------
    async def create_order(self, user_id: int, plan_id: str, method: str) -> dict:
        async with self._locks.setdefault(user_id, asyncio.Lock()):
            plan = self.cfg.plan(plan_id)
            if not plan:
                raise SubsError("Тариф не найден")
            if method not in self.methods():
                raise SubsError("Этот способ оплаты недоступен")
            if await self.db.orders_last_hour(user_id) >= 10:
                raise SubsError("Слишком много попыток, попробуй через час")
            amount = plan["stars"] if method == "stars" else plan["rub"]
            oid = await self.db.create_order(user_id, plan, method, amount, self.cfg.order_ttl_min * 60)
            o = await self.db.get_order(oid)
            ref = f"o:{oid}:{o['token']}"
            title = texts.invoice_title(self.cfg.brand, plan)
            try:
                if method == "stars":
                    link = await self.bot.create_invoice_link(
                        title=title, description=texts.invoice_desc(plan), payload=ref, currency="XTR",
                        prices=[LabeledPrice(label=title, amount=amount)])
                    await self.db.set_payment(oid, None, link)
                elif method == "sbp" and self.platega:
                    me = await self.bot.me()
                    pay = await self.platega.create_sbp(amount_rub=amount, description=title, order_ref=ref,
                                                        user_id=user_id, username=None,
                                                        return_url=f"https://t.me/{me.username}")
                    await self.db.set_payment(oid, pay.id, pay.url)
                elif method == "crypto" and self.crypto:
                    inv = await self.crypto.create_invoice(amount, title, ref, self.cfg.order_ttl_min * 60)
                    await self.db.set_payment(oid, str(inv.id), inv.url)
            except (PlategaError, CryptoBotError) as e:
                log.error("invoice for order %s: %s", oid, e)
                await self.db.cancel(oid)
                raise SubsError("Не удалось создать счёт, попробуй ещё раз") from e
            o = await self.db.get_order(oid)
            return {"id": oid, "method": method, "amount": amount, "url": o["pay_url"],
                    "demo": not o["pay_url"] and self.cfg.demo_payments}

    async def order_status(self, user_id: int, oid: int) -> str:
        o = await self.db.get_order(oid)
        if not o or o["user_id"] != user_id:
            raise SubsError("Заказ не найден")
        if not o["applied"] and o["external_id"]:
            await self.check_payment(o)
            o = await self.db.get_order(oid)
        return "paid" if o["applied"] else o["status"]

    # ---- payment confirmation -------------------------------------------------------------
    async def stars_precheck(self, payload: str, user_id: int, currency: str, total: int) -> str | None:
        ref = parse_ref(payload)
        o = await self.db.get_order(ref[0]) if ref else None
        if (not o or o["user_id"] != user_id or not secrets.compare_digest(o["token"], ref[1])
                or o["method"] != "stars" or currency != "XTR" or total != o["amount"]):
            return "Счёт недействителен, оформи заново"
        if o["applied"]:
            return "Этот счёт уже оплачен"
        return None

    async def stars_paid(self, payload: str, user_id: int, currency: str, total: int, charge_id: str) -> bool:
        if await self.stars_precheck(payload, user_id, currency, total):
            log.error("Unmatched Stars payment %s from %s", charge_id, user_id)
            await self.alert(texts.admin_unmatched(user_id, total, charge_id))
            return False
        return await self.apply(parse_ref(payload)[0], charge_id)

    async def check_payment(self, o) -> None:
        ref = f"o:{o['id']}:{o['token']}"
        try:
            if o["method"] == "sbp" and self.platega:
                st = await self.platega.status(o["external_id"])
                ok = st["status"] == "CONFIRMED" and st["amount"] is not None and abs(float(st["amount"]) - o["amount"]) < 0.01
            elif o["method"] == "crypto" and self.crypto:
                inv = await self.crypto.get_invoice(int(o["external_id"]))
                ok = bool(inv and inv.status == "paid" and inv.payload == ref and Decimal(inv.amount) == o["amount"])
            else:
                return
        except (PlategaError, CryptoBotError) as e:
            log.warning("payment check %s: %s", o["id"], e)
            return
        if ok:
            await self.apply(o["id"], o["external_id"])

    async def demo_pay(self, user_id: int, oid: int) -> None:
        o = await self.db.get_order(oid)
        if not self.cfg.demo_payments:
            raise SubsError("Демо-оплата выключена")
        if not o or o["user_id"] != user_id:
            raise SubsError("Заказ не найден")
        if not await self.apply(oid, f"demo-{oid}"):
            raise SubsError("Заказ уже оплачен")

    async def apply(self, oid: int, charge_id: str) -> bool:
        if not await self.db.pay_and_apply(oid, charge_id):
            return False
        o = await self.db.get_order(oid)
        user = await self.db.get_user(o["user_id"])
        log.info("Order %s paid: user %s +%s days", oid, o["user_id"], o["days"])
        await self.sync(o["user_id"])
        await tg_call(lambda: self.bot.send_message(o["user_id"], texts.paid(o, user, self.cfg),
                                                    reply_markup=kb.open_app(self.cfg.webapp_url)), "paid notice")
        await self.alert(texts.admin_sale(o, user))
        return True

    async def sync(self, user_id: int) -> bool:
        """Push absolute expiry/limits to the panel. On failure it is retried by the job."""
        u = await self.db.get_user(user_id)
        try:
            await self.vpn.upsert(user_id, u["sub_id"], u["expires_at"] * 1000, u["total_gb"], u["devices"])
        except VpnError as e:
            log.error("panel sync for %s failed: %s", user_id, e)
            return False
        await self.db.mark_synced(user_id)
        return True

    async def alert(self, html: str) -> None:
        for aid in self.cfg.admin_ids:
            await tg_call(lambda aid=aid: self.bot.send_message(aid, html), "alert")

    # ---- jobs ------------------------------------------------------------------------------
    async def tick(self) -> None:
        await self.db.expire_orders()
        for o in await self.db.to_check():
            await self.check_payment(o)
        for u in await self.db.unsynced():
            await self.sync(u["user_id"])
        for u in await self.db.expiring():
            left = u["expires_at"] - now()
            tag = "0" if left <= 0 else "1" if left <= 86400 else "3"
            if await self.db.add_notified(u["user_id"], tag):
                await tg_call(lambda u=u, tag=tag: self.bot.send_message(
                    u["user_id"], texts.expiring(tag), reply_markup=kb.open_app(self.cfg.webapp_url, "Продлить")),
                    "expiry notice")

    async def run_jobs(self) -> None:
        while True:
            try:
                await self.tick()
            except Exception:
                log.exception("jobs failed")
            await asyncio.sleep(15)
