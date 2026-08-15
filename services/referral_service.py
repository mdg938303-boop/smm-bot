from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Referral, Transaction, TransactionType, User
from database.settings_repo import get_setting


async def try_reward_referral(session: AsyncSession, referee: User) -> None:
    """referee-এর প্রথম approved deposit-এর পর একবারই referrer কে reward দেওয়া হয়।"""
    if not referee.referred_by:
        return

    enabled = (await get_setting(session, "referral_enabled")) == "on"
    if not enabled:
        return

    existing = await session.scalar(select(Referral).where(Referral.referee_id == referee.id))
    if existing and existing.reward_paid:
        return

    reward_raw = await get_setting(session, "referral_reward")
    try:
        reward_amount = Decimal(reward_raw or "0")
    except Exception:  # noqa: BLE001
        reward_amount = Decimal("0")

    if reward_amount <= 0:
        return

    referrer = await session.get(User, referee.referred_by)
    if not referrer:
        return

    if not existing:
        existing = Referral(referrer_id=referrer.id, referee_id=referee.id)
        session.add(existing)

    balance_before = referrer.balance
    referrer.balance = referrer.balance + reward_amount
    session.add(
        Transaction(
            user_id=referrer.id,
            type=TransactionType.REFERRAL,
            amount=reward_amount,
            balance_before=balance_before,
            balance_after=referrer.balance,
            reference_type="referral",
            reference_id=referee.id,
            note=f"Referral reward for inviting user #{referee.id}",
        )
    )
    existing.reward_paid = True
    existing.reward_amount = reward_amount
    await session.commit()
