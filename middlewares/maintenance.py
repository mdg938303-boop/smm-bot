from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.filters import CommandStart
from aiogram.types import Message, TelegramObject

from config import is_admin
from database.settings_repo import is_maintenance_mode


class MaintenanceMiddleware(BaseMiddleware):
    """/start আলাদাভাবে নিজেই মেইনটেন্যান্স মেসেজ দেখায় (handlers/start.py),
    তাই এখানে সেটা স্কিপ করা হয় যাতে ডাবল মেসেজ না যায়। বাকি সব
    handler-এর জন্য এই middleware non-admin ইউজারদের আটকায়।
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and event.from_user and not is_admin(event.from_user.id):
            if event.text and event.text.startswith("/start"):
                return await handler(event, data)

            session = data.get("session")
            if session is not None and await is_maintenance_mode(session):
                await event.answer(
                    "🔧 বট বর্তমানে রক্ষণাবেক্ষণের (Maintenance) কারণে বন্ধ আছে।\n"
                    "অনুগ্রহ করে কিছুক্ষণ পরে আবার চেষ্টা করুন।"
                )
                return None
        return await handler(event, data)
