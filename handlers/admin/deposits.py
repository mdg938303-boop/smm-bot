from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Deposit, DepositStatus, Transaction, TransactionType, User
from database.settings_repo import get_setting
from keyboards.admin import (
    BTN_A_DEP_APPROVED,
    BTN_A_DEP_HISTORY,
    BTN_A_DEP_PENDING,
    BTN_A_DEP_REJECTED,
    BTN_A_DEPOSITS,
    admin_deposits_keyboard,
)
from keyboards.inline import admin_deposit_review_keyboard
from services.referral_service import try_reward_referral
from utils.audit import log_action
from utils.filters import IsAdmin

router = Router(name="admin_deposits")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class RejectReasonStates(StatesGroup):
    waiting_reason = State()


@router.message(F.text == BTN_A_DEPOSITS)
async def open_deposits_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("💳 ডিপোজিট ম্যানেজমেন্ট", reply_markup=admin_deposits_keyboard())


async def _list_deposits(message: Message, session: AsyncSession, status: DepositStatus | None) -> None:
    query = select(Deposit).order_by(Deposit.created_at.desc()).limit(20)
    if status is not None:
        query = query.where(Deposit.status == status)
    deposits = (await session.scalars(query)).all()

    if not deposits:
        await message.answer("কোনো ডিপোজিট পাওয়া যায়নি।")
        return

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    for d in deposits:
        user = await session.get(User, d.user_id)
        text = (
            f"🆔 {d.deposit_uid}\n"
            f"User: {user.first_name if user else '-'} (@{user.username if user else '-'}) | "
            f"ID: {user.telegram_id if user else '-'}\n"
            f"মেথড: {d.payment_method}\n"
            f"পরিমাণ: {d.amount:.2f} {currency}\n"
            f"সেন্ডার নাম্বার: {d.sender_number}\n"
            f"Transaction ID: {d.transaction_id}\n"
            f"স্ট্যাটাস: {d.status.value}\n"
            f"তারিখ: {d.created_at.strftime('%d-%m-%Y %H:%M')}"
        )
        if d.status == DepositStatus.PENDING_REVIEW:
            await message.answer(text, reply_markup=admin_deposit_review_keyboard(d.id))
        else:
            await message.answer(text)


@router.message(F.text == BTN_A_DEP_PENDING)
async def deposits_pending(message: Message, session: AsyncSession) -> None:
    await _list_deposits(message, session, DepositStatus.PENDING_REVIEW)


@router.message(F.text == BTN_A_DEP_APPROVED)
async def deposits_approved(message: Message, session: AsyncSession) -> None:
    await _list_deposits(message, session, DepositStatus.APPROVED)


@router.message(F.text == BTN_A_DEP_REJECTED)
async def deposits_rejected(message: Message, session: AsyncSession) -> None:
    await _list_deposits(message, session, DepositStatus.REJECTED)


@router.message(F.text == BTN_A_DEP_HISTORY)
async def deposits_history(message: Message, session: AsyncSession) -> None:
    await _list_deposits(message, session, None)


@router.callback_query(F.data.startswith("dep_approve:"))
async def approve_deposit(callback: CallbackQuery, session: AsyncSession) -> None:
    deposit_id = int(callback.data.split(":", 1)[1])
    deposit = await session.get(Deposit, deposit_id)
    if not deposit:
        await callback.answer("ডিপোজিট পাওয়া যায়নি।", show_alert=True)
        return
    if deposit.status != DepositStatus.PENDING_REVIEW:
        await callback.answer("এই ডিপোজিট আগেই প্রসেস করা হয়েছে।", show_alert=True)
        return

    user = await session.get(User, deposit.user_id)
    if not user:
        await callback.answer("ইউজার পাওয়া যায়নি।", show_alert=True)
        return

    balance_before = user.balance
    user.balance = user.balance + deposit.amount
    session.add(
        Transaction(
            user_id=user.id,
            type=TransactionType.DEPOSIT,
            amount=deposit.amount,
            balance_before=balance_before,
            balance_after=user.balance,
            reference_type="deposit",
            reference_id=deposit.id,
            note=f"Deposit #{deposit.deposit_uid} approved",
        )
    )
    deposit.status = DepositStatus.APPROVED
    deposit.reviewed_by = callback.from_user.id
    await session.commit()

    await log_action(session, callback.from_user.id, "DEPOSIT_APPROVED", "deposit", deposit.id)

    # প্রথম approved deposit হলে referral reward trigger করা হয়।
    await try_reward_referral(session, user)

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY
    await callback.message.edit_text(callback.message.text + "\n\n✅ Approved")
    await callback.answer("ডিপোজিট Approve করা হয়েছে।")

    try:
        await callback.bot.send_message(
            user.telegram_id,
            f"✅ আপনার ডিপোজিট ({deposit.amount:.2f} {currency}) অনুমোদিত হয়েছে।\n"
            f"নতুন ব্যালেন্স: {user.balance:.2f} {currency}",
        )
    except Exception:  # noqa: BLE001
        pass


@router.callback_query(F.data.startswith("dep_reject:"))
async def reject_deposit_prompt(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    deposit_id = int(callback.data.split(":", 1)[1])
    deposit = await session.get(Deposit, deposit_id)
    if not deposit or deposit.status != DepositStatus.PENDING_REVIEW:
        await callback.answer("এই ডিপোজিট আর পেন্ডিং নেই।", show_alert=True)
        return

    await state.set_state(RejectReasonStates.waiting_reason)
    await state.update_data(deposit_id=deposit_id)
    await callback.message.answer("Reject করার কারণ লিখুন (না থাকলে '-' পাঠান):")
    await callback.answer()


@router.message(RejectReasonStates.waiting_reason)
async def reject_deposit_save(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    deposit = await session.get(Deposit, data["deposit_id"])
    if not deposit or deposit.status != DepositStatus.PENDING_REVIEW:
        await state.clear()
        await message.answer("এই ডিপোজিট আর পেন্ডিং নেই।")
        return

    reason = None if message.text.strip() == "-" else message.text.strip()
    deposit.status = DepositStatus.REJECTED
    deposit.rejection_reason = reason
    deposit.reviewed_by = message.from_user.id
    await session.commit()

    await log_action(session, message.from_user.id, "DEPOSIT_REJECTED", "deposit", deposit.id, reason)

    user = await session.get(User, deposit.user_id)
    await state.clear()
    await message.answer(f"❌ ডিপোজিট {deposit.deposit_uid} Reject করা হয়েছে।")

    if user:
        try:
            text = "❌ আপনার ডিপোজিট রিকোয়েস্ট প্রত্যাখ্যাত হয়েছে।"
            if reason:
                text += f"\nকারণ: {reason}"
            await message.bot.send_message(user.telegram_id, text)
        except Exception:  # noqa: BLE001
            pass
