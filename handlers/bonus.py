from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import BonusClaim, Transaction, TransactionType, User
from database.settings_repo import get_setting
from keyboards.customer import BTN_BONUS

router = Router(name="bonus")


@router.message(F.text == BTN_BONUS)
async def claim_bonus(message: Message, session: AsyncSession) -> None:
    enabled = (await get_setting(session, "bonus_enabled")) == "on"
    if not enabled:
        await message.answer("🎁 এই মুহূর্তে বোনাস সিস্টেম চালু নেই।")
        return

    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if not user:
        await message.answer("অনুগ্রহ করে প্রথমে /start দিন।")
        return

    cooldown_hours = int(await get_setting(session, "bonus_cooldown_hours") or "24")
    last_claim = await session.scalar(
        select(BonusClaim).where(BonusClaim.user_id == user.id).order_by(BonusClaim.claimed_at.desc())
    )

    now = datetime.now(timezone.utc)
    if last_claim:
        last_claim_at = last_claim.claimed_at
        if last_claim_at.tzinfo is None:
            last_claim_at = last_claim_at.replace(tzinfo=timezone.utc)
        next_allowed = last_claim_at + timedelta(hours=cooldown_hours)
        if now < next_allowed:
            remaining = next_allowed - now
            hours, rem = divmod(int(remaining.total_seconds()), 3600)
            minutes = rem // 60
            await message.answer(f"⏳ পরবর্তী বোনাসের জন্য আরও {hours} ঘণ্টা {minutes} মিনিট অপেক্ষা করুন।")
            return

    amount_raw = await get_setting(session, "bonus_amount")
    try:
        amount = Decimal(amount_raw or "0")
    except Exception:  # noqa: BLE001
        amount = Decimal("0")

    if amount <= 0:
        await message.answer("🎁 বোনাসের পরিমাণ সেট করা নেই। এডমিনের সাথে যোগাযোগ করুন।")
        return

    balance_before = user.balance
    user.balance = user.balance + amount
    session.add(
        Transaction(
            user_id=user.id,
            type=TransactionType.BONUS,
            amount=amount,
            balance_before=balance_before,
            balance_after=user.balance,
            reference_type="bonus",
            note="Daily bonus claim",
        )
    )
    session.add(BonusClaim(user_id=user.id, amount=amount))
    await session.commit()

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY
    await message.answer(
        f"🎉 অভিনন্দন! আপনি {amount:.2f} {currency} বোনাস পেয়েছেন।\n"
        f"নতুন ব্যালেন্স: {user.balance:.2f} {currency}"
    )
