from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Referral, User
from database.settings_repo import get_setting
from keyboards.customer import BTN_REFER

router = Router(name="referral")


@router.message(F.text == BTN_REFER)
async def show_referral(message: Message, session: AsyncSession) -> None:
    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if not user:
        await message.answer("অনুগ্রহ করে প্রথমে /start দিন।")
        return

    bot_username = (await message.bot.get_me()).username
    referral_link = f"https://t.me/{bot_username}?start={user.referral_code}"

    total_referrals = await session.scalar(select(func.count(Referral.id)).where(Referral.referrer_id == user.id))
    successful = await session.scalar(
        select(func.count(Referral.id)).where(Referral.referrer_id == user.id, Referral.reward_paid.is_(True))
    )
    earnings = await session.scalar(
        select(func.coalesce(func.sum(Referral.reward_amount), 0)).where(
            Referral.referrer_id == user.id, Referral.reward_paid.is_(True)
        )
    )

    enabled = (await get_setting(session, "referral_enabled")) == "on"
    reward = await get_setting(session, "referral_reward")
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    text = (
        "👥 রেফার করে আয় করুন\n\n"
        f"🔗 আপনার রেফারেল লিংক:\n{referral_link}\n\n"
        f"মোট রেফারেল: {total_referrals or 0}\n"
        f"সফল রেফারেল: {successful or 0}\n"
        f"মোট আয়: {earnings or 0:.2f} {currency}\n"
    )
    if enabled:
        text += f"\nপ্রতি সফল রেফারেলে পুরস্কার: {reward} {currency}"
    else:
        text += "\n⚠️ রেফারেল প্রোগ্রাম বর্তমানে বন্ধ আছে।"

    await message.answer(text)
