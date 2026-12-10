"""SQLite storage. The bot's DB is the source of truth for subscriptions; the
VPN panel is synced from it. Applying a paid order is idempotent (orders.applied)."""
from __future__ import annotations

import asyncio
import secrets
import time

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id     INTEGER PRIMARY KEY,
    username    TEXT,
    first_name  TEXT,
    created_at  INTEGER NOT NULL,
    sub_id      TEXT UNIQUE,
    expires_at  INTEGER NOT NULL DEFAULT 0,
    total_gb    INTEGER NOT NULL DEFAULT 0,
    devices     INTEGER NOT NULL DEFAULT 3,
    trial_used  INTEGER NOT NULL DEFAULT 0,
    sync_needed INTEGER NOT NULL DEFAULT 0,
    notified    TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS orders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    plan_id     TEXT NOT NULL,
    days        INTEGER NOT NULL,
    gb          INTEGER NOT NULL,
    devices     INTEGER NOT NULL,
    method      TEXT NOT NULL,          -- stars | sbp | crypto
    amount      INTEGER NOT NULL,       -- stars or rubles
    token       TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'pending',   -- pending | paid | cancelled | expired | refunded
    applied     INTEGER NOT NULL DEFAULT 0,
    external_id TEXT,
    pay_url     TEXT,
    charge_id   TEXT,
    created_at  INTEGER NOT NULL,
    expires_at  INTEGER NOT NULL,
    paid_at     INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS orders_charge ON orders(method, charge_id) WHERE charge_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS orders_user ON orders(user_id, created_at);
"""


def now() -> int:
    return int(time.time())


def skip_reminders(days: int) -> str:
    """Reminder stages that would fire right after activation ("ends in 3 days" for a 3-day trial)."""
    return "".join(f",{t}" for t, d in (("3", 3), ("1", 1)) if days <= d)


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        self.conn: aiosqlite.Connection | None = None
        self.lock = asyncio.Lock()

    async def connect(self) -> None:
        self.conn = await aiosqlite.connect(self.path, isolation_level=None)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.execute("PRAGMA journal_mode=WAL")
        await self.conn.executescript(SCHEMA)

    async def close(self) -> None:
        if self.conn:
            await self.conn.close()
            self.conn = None

    async def _exec(self, sql: str, args: tuple = ()):
        async with self.lock:
            return await self.conn.execute(sql, args)

    async def _all(self, sql: str, args: tuple = ()):
        async with self.lock:
            return list(await (await self.conn.execute(sql, args)).fetchall())

    async def _one(self, sql: str, args: tuple = ()):
        async with self.lock:
            return await (await self.conn.execute(sql, args)).fetchone()

    # ---- users ------------------------------------------------------------------
    async def upsert_user(self, user_id: int, username: str | None, first_name: str | None):
        await self._exec(
            "INSERT INTO users (user_id, username, first_name, created_at, sub_id) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET username = excluded.username, first_name = excluded.first_name",
            (user_id, username, first_name, now(), secrets.token_hex(8)))
        return await self.get_user(user_id)

    async def get_user(self, user_id: int):
        return await self._one("SELECT * FROM users WHERE user_id = ?", (user_id,))

    async def take_trial(self, user_id: int, days: int, gb: int) -> bool:
        """Free trial once per user and only if they never had a subscription."""
        cur = await self._exec(
            "UPDATE users SET trial_used = 1, expires_at = ? + ?, total_gb = ?, devices = 1, sync_needed = 1, "
            "notified = ? WHERE user_id = ? AND trial_used = 0 AND expires_at = 0",
            (now(), days * 86400, gb, skip_reminders(days), user_id))
        return bool(cur.rowcount)

    async def mark_synced(self, user_id: int) -> None:
        await self._exec("UPDATE users SET sync_needed = 0 WHERE user_id = ?", (user_id,))

    async def unsynced(self):
        return await self._all("SELECT * FROM users WHERE sync_needed = 1")

    async def add_notified(self, user_id: int, tag: str) -> bool:
        cur = await self._exec("UPDATE users SET notified = notified || ? WHERE user_id = ? AND instr(notified, ?) = 0",
                               (f",{tag}", user_id, f",{tag}"))
        return bool(cur.rowcount)

    async def expiring(self):
        """Subscriptions ending within 3 days or ended in the last 2 days (reminder candidates)."""
        return await self._all("SELECT * FROM users WHERE expires_at > ? - 2 * 86400 AND expires_at < ? + 3 * 86400",
                               (now(), now()))

    # ---- orders -----------------------------------------------------------------
    async def create_order(self, user_id: int, plan: dict, method: str, amount: int, ttl: int) -> int:
        async with self.lock:
            await self.conn.execute("BEGIN IMMEDIATE")
            try:
                await self.conn.execute("UPDATE orders SET status = 'cancelled' WHERE user_id = ? AND status = 'pending'",
                                        (user_id,))
                cur = await self.conn.execute(
                    "INSERT INTO orders (user_id, plan_id, days, gb, devices, method, amount, token, created_at, "
                    "expires_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (user_id, plan["id"], plan["days"], plan.get("gb", 0), plan.get("devices", 3), method, amount,
                     secrets.token_hex(8), now(), now() + ttl))
                await self.conn.execute("COMMIT")
                return cur.lastrowid
            except BaseException:
                await self.conn.execute("ROLLBACK")
                raise

    async def get_order(self, oid: int):
        return await self._one("SELECT * FROM orders WHERE id = ?", (oid,))

    async def set_payment(self, oid: int, external_id: str | None, url: str) -> None:
        await self._exec("UPDATE orders SET external_id = ?, pay_url = ? WHERE id = ?", (external_id, url, oid))

    async def cancel(self, oid: int, status: str = "cancelled") -> bool:
        cur = await self._exec("UPDATE orders SET status = ? WHERE id = ? AND status = 'pending'", (status, oid))
        return bool(cur.rowcount)

    async def pay_and_apply(self, oid: int, charge_id: str) -> bool:
        """Mark paid AND extend the subscription in one transaction, exactly once."""
        async with self.lock:
            await self.conn.execute("BEGIN IMMEDIATE")
            try:
                o = await (await self.conn.execute("SELECT * FROM orders WHERE id = ?", (oid,))).fetchone()
                if not o or o["applied"]:
                    await self.conn.execute("ROLLBACK")
                    return False
                cur = await self.conn.execute(
                    "UPDATE orders SET status = 'paid', applied = 1, charge_id = ?, paid_at = ? "
                    "WHERE id = ? AND applied = 0 AND status IN ('pending', 'expired', 'cancelled')",
                    (charge_id, now(), oid))
                if not cur.rowcount:
                    await self.conn.execute("ROLLBACK")
                    return False
                # extend from max(now, current expiry): unused days are never lost
                await self.conn.execute(
                    "UPDATE users SET expires_at = MAX(expires_at, ?) + ?, total_gb = ?, "
                    "devices = MAX(devices, ?), sync_needed = 1, notified = '' WHERE user_id = ?",
                    (now(), o["days"] * 86400, o["gb"], o["devices"], o["user_id"]))
                await self.conn.execute("COMMIT")
                return True
            except BaseException:
                await self.conn.execute("ROLLBACK")
                raise

    async def orders_last_hour(self, user_id: int) -> int:
        r = await self._one("SELECT COUNT(*) AS n FROM orders WHERE user_id = ? AND created_at > ?",
                            (user_id, now() - 3600))
        return r["n"]

    async def user_payments(self, user_id: int, limit: int = 10):
        return await self._all("SELECT * FROM orders WHERE user_id = ? AND status = 'paid' ORDER BY id DESC LIMIT ?",
                               (user_id, limit))

    async def expire_orders(self) -> None:
        await self._exec("UPDATE orders SET status = 'expired' WHERE status = 'pending' AND expires_at < ?", (now(),))

    async def to_check(self):
        return await self._all("SELECT * FROM orders WHERE external_id IS NOT NULL AND applied = 0 "
                               "AND status IN ('pending', 'expired', 'cancelled') AND created_at > ?",
                               (now() - 6 * 3600,))

    async def stats(self) -> dict:
        active = await self._one("SELECT COUNT(*) AS n FROM users WHERE expires_at > ?", (now(),))
        users = await self._one("SELECT COUNT(*) AS n FROM users")
        rows = await self._all("SELECT method, COUNT(*) AS n, SUM(amount) AS s FROM orders WHERE status = 'paid' "
                               "AND paid_at > ? GROUP BY method", (now() - 30 * 86400,))
        trials = await self._one("SELECT COUNT(*) AS n FROM users WHERE trial_used = 1")
        return {"active": active["n"], "users": users["n"], "trials": trials["n"],
                "month": {r["method"]: (r["n"], r["s"]) for r in rows}}
