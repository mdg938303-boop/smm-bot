from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message

from config import is_admin


class IsAdmin(BaseFilter):
    """Server-side authorization filter.

    This is the ONLY thing that decides admin access — it reads from
    config.ADMIN_IDS (env var), never from anything the client sends.
    """

    async def __call__(self, message: Message) -> bool:
        return is_admin(message.from_user.id)
