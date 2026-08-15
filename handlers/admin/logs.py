from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AuditLog
from keyboards.admin import BTN_A_LOGS
from utils.filters import IsAdmin

router = Router(name="admin_logs")
router.message.filter(IsAdmin())


@router.message(F.text == BTN_A_LOGS)
async def show_logs(message: Message, session: AsyncSession) -> None:
    logs = (await session.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(20))).all()
    if not logs:
        await message.answer("📜 কোনো লগ পাওয়া যায়নি।")
        return

    lines = ["📜 সাম্প্রতিক এডমিন কার্যক্রম:\n"]
    for log in logs:
        target = f" [{log.target_type}#{log.target_id}]" if log.target_type else ""
        details = f" — {log.details}" if log.details else ""
        lines.append(
            f"{log.created_at.strftime('%d-%m %H:%M')} | {log.actor_telegram_id} | {log.action}{target}{details}"
        )
    await message.answer("\n".join(lines))
