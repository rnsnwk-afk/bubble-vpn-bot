from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from pathlib import Path

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile, Message, PreCheckoutQuery

from bot import keyboards as kb
from bot import texts
from bot.config import Config
from bot.db import Database
from bot.services.subs import Subs

router = Router(name="user")
BANNER = Path(__file__).resolve().parent.parent / "assets" / "welcome.png"
_banner_id: str | None = None  # Telegram file_id after the first upload
router.message.filter(F.chat.type == "private")


@router.message(CommandStart())
async def start(message: Message, db: Database, cfg: Config) -> None:
    u = message.from_user
    user = await db.upsert_user(u.id, u.username, u.first_name)
    markup = kb.open_app(cfg.webapp_url)
    if not markup:
        await message.answer(texts.NO_WEBAPP)
        return
    text = texts.welcome(cfg, u.first_name or "друг", user)
    global _banner_id
    if BANNER.exists():
        try:
            sent = await message.answer_photo(_banner_id or FSInputFile(BANNER), caption=text, reply_markup=markup)
            _banner_id = sent.photo[-1].file_id
            return
        except TelegramBadRequest:
            _banner_id = None  # fall back to plain text below
    await message.answer(text, reply_markup=markup)


@router.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery, subs: Subs) -> None:
    err = await subs.stars_precheck(q.invoice_payload, q.from_user.id, q.currency, q.total_amount)
    await q.answer(ok=err is None, error_message=err)


@router.message(F.successful_payment)
async def paid(message: Message, subs: Subs) -> None:
    sp = message.successful_payment
    await subs.stars_paid(sp.invoice_payload, message.from_user.id, sp.currency, sp.total_amount,
                          sp.telegram_payment_charge_id)


@router.message(Command("admin"))
async def admin(message: Message, db: Database, cfg: Config, subs: Subs) -> None:
    if message.from_user.id not in cfg.admin_ids:
        return
    await message.answer(texts.admin(await db.stats(), cfg, subs.vpn.name))


@router.message(Command("paysupport"))
async def paysupport(message: Message, cfg: Config) -> None:
    who = f"@{cfg.support_username}" if cfg.support_username else "администратору"
    await message.answer(f"По вопросам оплаты и возвратов напиши {who} и укажи номер заказа.")
