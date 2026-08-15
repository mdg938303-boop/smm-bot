from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Referral, User
from database.settings_repo import get_setting
from keyboards.admin import BTN_A_REFERRALS
from utils.filters import IsAdmin

router = Router(name="admin_referrals")
router.message.filter(IsAdmin())


@router.message(F.text == BTN_A_REFERRALS)
async def show_referrals(message: Message, session: AsyncSession) -> None:
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY
    enabled = (await get_setting(session, "referral_enabled")) == "on"
    reward = await get_setting(session, "referral_reward")

    total_referrals = await session.scalar(select(func.count(Referral.id))) or 0
    paid_referrals = await session.scalar(select(func.count(Referral.id)).where(Referral.reward_paid.is_(True))) or 0
    total_paid = await session.scalar(select(func.coalesce(func.sum(Referral.reward_amount), 0)).where(Referral.reward_paid.is_(True))) or 0

    top_rows = (
        await session.execute(
            select(Referral.referrer_id, func.count(Referral.id).label("cnt"))
            .where(Referral.reward_paid.is_(True))
            .group_by(Referral.referrer_id)
            .order_by(func.count(Referral.id).desc())
            .limit(5)
        )
    ).all()

    text = (
        "👥 রেফারেল ওভারভিউ\n\n"
        f"স্ট্যাটাস: {'🟢 চালু' if enabled else '🔴 বন্ধ'}\n"
        f"প্রতি রেফারেল পুরস্কার: {reward} {currency}\n\n"
        f"মোট রেফারেল: {total_referrals}\n"
        f"পুরস্কৃত রেফারেল: {paid_referrals}\n"
        f"মোট পরিশোধিত: {total_paid:.2f} {currency}\n"
    )

    if top_rows:
        text += "\n🏆 টপ রেফারার:\n"
        for referrer_id, cnt in top_rows:
            u = await session.get(User, referrer_id)
            name = f"@{u.username}" if u and u.username else (u.first_name if u else str(referrer_id))
            text += f"  {name} — {cnt} জন\n"

    text += "\n(রেফারেল চালু/বন্ধ ও পুরস্কারের পরিমাণ ⚙️ সেটিংস থেকে পরিবর্তন করুন।)"
    await message.answer(text)
