"""VPN panel adapters.

XUI — 3x-ui v3 panel API (Bearer token, see /panel/api/openapi.json):
  POST /panel/api/clients/add            {"client": {...}, "inboundIds": [..]}
  POST /panel/api/clients/update/{email} {...partial client...}
  GET  /panel/api/clients/traffic/{email}
  GET  /panel/api/clients/subLinks/{subId}
The bot's database is the source of truth: every sync sends the absolute
expiry/limits, so repeating it is harmless.

DemoVPN — no server: returns a fake subscription, for the portfolio/tests.
"""
from __future__ import annotations

import logging
import secrets
import uuid
from dataclasses import dataclass

import aiohttp

log = logging.getLogger(__name__)
GB = 1024 ** 3


@dataclass
class Traffic:
    used: int          # bytes
    total: int         # bytes, 0 = unlimited
    online: bool = False


class VpnError(Exception):
    pass


def client_email(user_id: int) -> str:
    return f"tg{user_id}"


def new_sub_id() -> str:
    return secrets.token_hex(8)


class DemoVPN:
    name = "demo"

    def __init__(self, public_url: str) -> None:
        self.public_url = public_url
        self.clients: dict[str, dict] = {}

    def sub_url(self, sub_id: str) -> str:
        return f"{self.public_url}/sub/{sub_id}"

    async def upsert(self, user_id: int, sub_id: str, expiry_ms: int, total_gb: int, devices: int) -> None:
        self.clients[client_email(user_id)] = {"sub": sub_id, "exp": expiry_ms, "gb": total_gb, "dev": devices,
                                               "uuid": str(uuid.uuid5(uuid.NAMESPACE_URL, sub_id))}

    async def traffic(self, user_id: int) -> Traffic | None:
        c = self.clients.get(client_email(user_id))
        return Traffic(used=int(1.7 * GB), total=c["gb"] * GB) if c else None

    async def links(self, sub_id: str) -> list[str]:
        u = uuid.uuid5(uuid.NAMESPACE_URL, sub_id)
        return [f"vless://{u}@nl.demo.invalid:443?type=tcp&security=reality&fp=chrome&flow=xtls-rprx-vision#NL-demo",
                f"vless://{u}@de.demo.invalid:443?type=tcp&security=reality&fp=chrome&flow=xtls-rprx-vision#DE-demo"]

    async def close(self) -> None:
        pass


class XUI:
    name = "xui"

    def __init__(self, base: str, token: str, inbound_ids: tuple[int, ...], sub_base: str) -> None:
        if not (base and token and inbound_ids and sub_base):
            raise VpnError("VPN_MODE=xui requires XUI_URL, XUI_TOKEN, XUI_INBOUND_IDS, XUI_SUB_BASE")
        self.base, self.token, self.inbound_ids = base, token, list(inbound_ids)
        self.sub_base = sub_base if sub_base.endswith("/") else sub_base + "/"
        self._session: aiohttp.ClientSession | None = None

    def sub_url(self, sub_id: str) -> str:
        return self.sub_base + sub_id

    def _http(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=20),
                headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"})
        return self._session

    async def _call(self, method: str, path: str, body: dict | None = None):
        try:
            async with self._http().request(method, self.base + path, json=body) as r:
                data = await r.json(content_type=None)
        except aiohttp.ClientError as e:
            raise VpnError(f"network: {e}") from e
        except ValueError as e:
            raise VpnError(f"{path}: bad JSON (HTTP {getattr(r, 'status', '?')})") from e
        if not isinstance(data, dict) or not data.get("success"):
            raise VpnError(f"{path}: {data.get('msg') if isinstance(data, dict) else data}")
        return data.get("obj")

    @staticmethod
    def _client(user_id: int, sub_id: str, expiry_ms: int, total_gb: int, devices: int) -> dict:
        return {"email": client_email(user_id), "subId": sub_id, "tgId": user_id, "enable": True,
                "expiryTime": expiry_ms, "totalGB": total_gb * GB, "limitIp": devices,
                "comment": "telegram bot"}

    async def upsert(self, user_id: int, sub_id: str, expiry_ms: int, total_gb: int, devices: int) -> None:
        email = client_email(user_id)
        client = self._client(user_id, sub_id, expiry_ms, total_gb, devices)
        try:
            await self._call("POST", f"/panel/api/clients/update/{email}", client)
        except VpnError as e:
            # no such client yet (first purchase): create it. If it does exist, "add" fails
            # with "duplicate email" and both errors are reported, so nothing is hidden.
            try:
                client["id"] = str(uuid.uuid4())
                client["flow"] = "xtls-rprx-vision"
                await self._call("POST", "/panel/api/clients/add", {"client": client, "inboundIds": self.inbound_ids})
            except VpnError as e2:
                raise VpnError(f"update: {e}; add: {e2}") from e2

    async def traffic(self, user_id: int) -> Traffic | None:
        try:
            t = await self._call("GET", f"/panel/api/clients/traffic/{client_email(user_id)}")
        except VpnError as e:
            log.warning("traffic for %s: %s", user_id, e)
            return None
        if not t:
            return None
        return Traffic(used=int(t.get("up", 0)) + int(t.get("down", 0)), total=int(t.get("total", 0)),
                       online=bool(t.get("lastOnline")))

    async def links(self, sub_id: str) -> list[str]:
        try:
            return list(await self._call("GET", f"/panel/api/clients/subLinks/{sub_id}") or [])
        except VpnError as e:
            log.warning("subLinks %s: %s", sub_id, e)
            return []

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()


def build_vpn(cfg) -> DemoVPN | XUI:
    if cfg.vpn_mode == "xui":
        return XUI(cfg.xui_url, cfg.xui_token, cfg.xui_inbound_ids, cfg.xui_sub_base)
    return DemoVPN(cfg.webapp_url or f"http://{cfg.webapp_host}:{cfg.webapp_port}")
