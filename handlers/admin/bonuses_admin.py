from __future__ import annotations

from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import BonusClaim
from database.settings_repo import get_setting
from keyboards.admin import BTN_A_BONUSES
from utils.filters import IsAdmin

router = Router(name="admin_bonuses")
router.message.filter(IsAdmin())


@router.message(F.text == BTN_A_BONUSES)
async def show_bonuses(message: Message, session: AsyncSession) -> None:
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY
    enabled = (await get_setting(session, "bonus_enabled")) == "on"
    amount = await get_setting(session, "bonus_amount")
    cooldown = await get_setting(session, "bonus_cooldown_hours")

    since_24h = datetime.now(timezone.utc) - timedelta(hours=24)
    claims_today = await session.scalar(select(func.count(BonusClaim.id)).where(BonusClaim.claimed_at >= since_24h)) or 0
    total_paid = await session.scalar(select(func.coalesce(func.sum(BonusClaim.amount), 0))) or 0

    text = (
        "🎁 বোনাস ওভারভিউ\n\n"
        f"স্ট্যাটাস: {'🟢 চালু' if enabled else '🔴 বন্ধ'}\n"
        f"পরিমাণ: {amount} {currency}\n"
        f"কুলডাউন: {cooldown} ঘণ্টা\n\n"
        f"গত ২৪ ঘণ্টায় দাবি: {claims_today}\n"
        f"সর্বমোট প্রদত্ত বোনাস: {total_paid:.2f} {currency}\n\n"
        "(পরিমাণ/কুলডাউন/চালু-বন্ধ ⚙️ সেটিংস থেকে পরিবর্তন করুন।)"
    )
    await message.answer(text)
