from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Transaction, TransactionType, User
from database.settings_repo import get_setting
from keyboards.customer import BTN_HISTORY

router = Router(name="history")

TYPE_LABELS = {
    TransactionType.DEPOSIT: "💵 ডিপোজিট",
    TransactionType.PURCHASE: "🛒 ক্রয়",
    TransactionType.REFUND: "↩️ রিফান্ড",
    TransactionType.BONUS: "🎁 বোনাস",
    TransactionType.REFERRAL: "👥 রেফারেল",
    TransactionType.ADMIN_CREDIT: "➕ এডমিন ক্রেডিট",
    TransactionType.ADMIN_DEBIT: "➖ এডমিন ডেবিট",
}


@router.message(F.text == BTN_HISTORY)
async def show_history(message: Message, session: AsyncSession) -> None:
    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if not user:
        await message.answer("অনুগ্রহ করে প্রথমে /start দিন।")
        return

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    txns = (
        await session.scalars(
            select(Transaction).where(Transaction.user_id == user.id).order_by(Transaction.created_at.desc()).limit(20)
        )
    ).all()

    if not txns:
        await message.answer("📜 এখনো কোনো লেনদেন নেই।")
        return

    lines = ["📜 সাম্প্রতিক লেনদেন:\n"]
    for t in txns:
        sign = "+" if t.amount >= 0 else ""
        lines.append(
            f"{TYPE_LABELS.get(t.type, t.type.value)} | {sign}{t.amount:.2f} {currency} "
            f"(নতুন ব্যালেন্স: {t.balance_after:.2f}) — {t.created_at.strftime('%d-%m-%Y %H:%M')}"
        )
    await message.answer("\n".join(lines))
