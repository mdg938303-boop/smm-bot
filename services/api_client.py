"""
বেশিরভাগ SMM API প্রোভাইডার একই রকম REST প্যাটার্ন ব্যবহার করে:
POST {base_url}  with form-data: key, action, ...

action=add     -> {order: <id>}                 or {error: "..."}
action=status  -> {status, start_count, remains, currency, charge}
action=balance -> {balance, currency}

এই ক্লায়েন্ট সেই কমন প্যাটার্ন অনুসরণ করে। ভিন্ন কোনো প্রোভাইডারের জন্য
এই ক্লাস থেকে inherit করে override করা যাবে।
"""
from __future__ import annotations

import logging
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)


class ApiClientError(Exception):
    pass


class SmmApiClient:
    def __init__(self, base_url: str, api_key: str, api_secret: str | None = None, timeout: int = 20) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.api_secret = api_secret
        self.timeout = aiohttp.ClientTimeout(total=timeout)

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = {"key": self.api_key, **payload}
        if self.api_secret:
            data["secret"] = self.api_secret
        try:
            async with aiohttp.ClientSession(timeout=self.timeout) as http:
                async with http.post(self.base_url, data=data) as resp:
                    text = await resp.text()
                    if resp.status != 200:
                        # Never log the api_key/secret — only status + a
                        # truncated body for debugging.
                        logger.warning("API HTTP %s: %s", resp.status, text[:300])
                        raise ApiClientError(f"HTTP {resp.status}")
                    try:
                        return await resp.json(content_type=None)
                    except Exception as exc:  # noqa: BLE001
                        raise ApiClientError(f"Invalid JSON response: {text[:200]}") from exc
        except aiohttp.ClientError as exc:
            raise ApiClientError(str(exc)) from exc

    async def add_order(self, api_service_id: str, target: str, quantity: int) -> dict[str, Any]:
        result = await self._post(
            {"action": "add", "service": api_service_id, "link": target, "quantity": quantity}
        )
        if "error" in result:
            raise ApiClientError(str(result["error"]))
        if "order" not in result:
            raise ApiClientError(f"Unexpected response: {result}")
        return result

    async def get_status(self, api_order_id: str) -> dict[str, Any]:
        result = await self._post({"action": "status", "order": api_order_id})
        if "error" in result:
            raise ApiClientError(str(result["error"]))
        return result

    async def get_balance(self) -> dict[str, Any]:
        result = await self._post({"action": "balance"})
        if "error" in result:
            raise ApiClientError(str(result["error"]))
        return result
