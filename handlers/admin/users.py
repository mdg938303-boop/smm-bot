from __future__ import annotations

from decimal import Decimal, InvalidOperation

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Transaction, TransactionType, User, UserStatus
from database.settings_repo import get_setting
from keyboards.admin import BTN_A_USERS, admin_back_only_keyboard
from utils.audit import log_action
from utils.filters import IsAdmin

router = Router(name="admin_users")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class SearchUserStates(StatesGroup):
    waiting_query = State()


class AdjustBalanceStates(StatesGroup):
    waiting_amount = State()
    waiting_reason = State()


def _user_actions_keyboard(user: User) -> InlineKeyboardMarkup:
    block_label = "🔓 Unblock" if user.status == UserStatus.BLOCKED else "🚫 Block"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=block_label, callback_data=f"user_toggleblock:{user.id}"),
                InlineKeyboardButton(text="💰 ব্যালেন্স এডজাস্ট", callback_data=f"user_adjust:{user.id}"),
            ]
        ]
    )


@router.message(F.text == BTN_A_USERS)
async def open_users_menu(message: Message, state: FSMContext) -> None:
    await state.set_state(SearchUserStates.waiting_query)
    await message.answer(
        "👥 ইউজার সার্চ করুন — Telegram ID বা ইউজারনেম লিখুন\n(অথবা 'all' লিখলে সাম্প্রতিক ২০ জন দেখাবে):",
        reply_markup=admin_back_only_keyboard(),
    )


@router.message(SearchUserStates.waiting_query)
async def search_user(message: Message, state: FSMContext, session: AsyncSession) -> None:
    query_text = message.text.strip()
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    if query_text.lower() == "all":
        users = (await session.scalars(select(User).order_by(User.created_at.desc()).limit(20))).all()
    elif query_text.isdigit():
        users = (await session.scalars(select(User).where(User.telegram_id == int(query_text)))).all()
    else:
        clean = query_text.lstrip("@")
        users = (await session.scalars(select(User).where(User.username.ilike(f"%{clean}%")).limit(20))).all()

    if not users:
        await message.answer("কোনো ইউজার পাওয়া যায়নি।")
        return

    for u in users:
        status = "🟢 সক্রিয়" if u.status == UserStatus.ACTIVE else "🔴 ব্লকড"
        text = (
            f"👤 {u.first_name or ''} (@{u.username or '-'})\n"
            f"Telegram ID: {u.telegram_id}\n"
            f"ব্যালেন্স: {u.balance:.2f} {currency}\n"
            f"স্ট্যাটাস: {status}\n"
            f"যোগদান: {u.created_at.strftime('%d-%m-%Y')}"
        )
        await message.answer(text, reply_markup=_user_actions_keyboard(u))


@router.callback_query(F.data.startswith("user_toggleblock:"))
async def toggle_block(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":", 1)[1])
    user = await session.get(User, user_id)
    if not user:
        await callback.answer("ইউজার পাওয়া যায়নি।", show_alert=True)
        return

    user.status = UserStatus.BLOCKED if user.status == UserStatus.ACTIVE else UserStatus.ACTIVE
    await session.commit()
    await log_action(session, callback.from_user.id, "USER_STATUS_CHANGED", "user", user.id, user.status.value)
    await callback.answer(f"স্ট্যাটাস পরিবর্তন হয়েছে: {user.status.value}")
    await callback.message.edit_reply_markup(reply_markup=_user_actions_keyboard(user))


@router.callback_query(F.data.startswith("user_adjust:"))
async def start_balance_adjust(callback: CallbackQuery, state: FSMContext) -> None:
    user_id = int(callback.data.split(":", 1)[1])
    await state.set_state(AdjustBalanceStates.waiting_amount)
    await state.update_data(target_user_id=user_id)
    await callback.message.answer(
        "পরিমাণ লিখুন (ব্যালেন্স বাড়াতে পজিটিভ সংখ্যা, কমাতে '-' দিয়ে শুরু করুন, যেমন -50):"
    )
    await callback.answer()


@router.message(AdjustBalanceStates.waiting_amount)
async def balance_adjust_amount(message: Message, state: FSMContext) -> None:
    try:
        amount = Decimal(message.text.strip())
    except InvalidOperation:
        await message.answer("দয়া করে একটি বৈধ সংখ্যা লিখুন।")
        return
    await state.update_data(amount=str(amount))
    await state.set_state(AdjustBalanceStates.waiting_reason)
    await message.answer("এডজাস্টমেন্টের কারণ লিখুন (আবশ্যক):")


@router.message(AdjustBalanceStates.waiting_reason)
async def balance_adjust_reason(message: Message, state: FSMContext, session: AsyncSession) -> None:
    reason = message.text.strip()
    if not reason:
        await message.answer("কারণ উল্লেখ করা আবশ্যক।")
        return

    data = await state.get_data()
    user = await session.get(User, data["target_user_id"])
    if not user:
        await state.clear()
        await message.answer("ইউজার পাওয়া যায়নি।")
        return

    amount = Decimal(data["amount"])
    balance_before = user.balance
    user.balance = user.balance + amount
    txn_type = TransactionType.ADMIN_CREDIT if amount >= 0 else TransactionType.ADMIN_DEBIT

    session.add(
        Transaction(
            user_id=user.id,
            type=txn_type,
            amount=amount,
            balance_before=balance_before,
            balance_after=user.balance,
            reference_type="admin_adjustment",
            note=reason,
        )
    )
    await session.commit()

    await log_action(
        session, message.from_user.id, "BALANCE_ADJUSTED", "user", user.id, f"amount={amount}, reason={reason}"
    )

    await state.clear()
    await message.answer(f"✅ ব্যালেন্স আপডেট হয়েছে। নতুন ব্যালেন্স: {user.balance:.2f}")

    try:
        await message.bot.send_message(
            user.telegram_id,
            f"ℹ️ আপনার ব্যালেন্স এডমিন দ্বারা {amount:+.2f} পরিবর্তন করা হয়েছে।\nকারণ: {reason}",
        )
    except Exception:  # noqa: BLE001
        pass
