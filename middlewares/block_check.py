from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject
from sqlalchemy import select

from config import is_admin
from database.models import User, UserStatus


class BlockCheckMiddleware(BaseMiddleware):
    """Stops a blocked user's messages from reaching any handler.
    Admins are never blocked by this — admin status is server-side (config).
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and event.from_user and not is_admin(event.from_user.id):
            session = data.get("session")
            if session is not None:
                user = await session.scalar(select(User).where(User.telegram_id == event.from_user.id))
                if user and user.status == UserStatus.BLOCKED:
                    await event.answer(
                        "🚫 আপনার অ্যাকাউন্ট ব্লক করা হয়েছে। সহায়তার জন্য সাপোর্টে যোগাযোগ করুন।"
                    )
                    return None
        return await handler(event, data)
