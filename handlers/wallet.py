from __future__ import annotations

from decimal import Decimal, InvalidOperation

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings, is_admin as _is_admin  # noqa: F401  (kept for symmetry with other admin notifs)
from database.models import Deposit, Transaction, TransactionType, User
from database.settings_repo import get_setting
from keyboards.customer import (
    BTN_BACK,
    BTN_BKASH,
    BTN_DEPOSIT,
    BTN_NAGAD,
    BTN_TRANSACTIONS,
    BTN_WALLET,
    deposit_method_keyboard,
    main_menu_keyboard,
    wallet_menu_keyboard,
)
from keyboards.inline import deposit_confirm_keyboard
from utils.states import DepositStates

router = Router(name="wallet")


@router.message(F.text == BTN_WALLET)
async def open_wallet(message: Message, session: AsyncSession) -> None:
    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if not user:
        await message.answer("অনুগ্রহ করে প্রথমে /start দিন।")
        return

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    total_deposited = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user.id, Transaction.type == TransactionType.DEPOSIT
        )
    )
    total_spent = await session.scalar(
        select(func.coalesce(func.sum(-Transaction.amount), 0)).where(
            Transaction.user_id == user.id, Transaction.type == TransactionType.PURCHASE
        )
    )
    total_refunded = await session.scalar(
        select(func.coalesce(func.sum(Transaction.amount), 0)).where(
            Transaction.user_id == user.id, Transaction.type == TransactionType.REFUND
        )
    )

    text = (
        "💰 ওয়ালেট\n\n"
        f"💰 বর্তমান ব্যালেন্স: {user.balance:.2f} {currency}\n"
        f"💵 মোট ডিপোজিট: {total_deposited:.2f} {currency}\n"
        f"🛒 মোট খরচ: {total_spent:.2f} {currency}\n"
        f"↩️ মোট রিফান্ড: {total_refunded:.2f} {currency}"
    )
    await message.answer(text, reply_markup=wallet_menu_keyboard())


@router.message(F.text == BTN_BACK)
async def wallet_back(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("প্রধান মেনু।", reply_markup=main_menu_keyboard())


@router.message(F.text == BTN_DEPOSIT)
async def choose_deposit_method(message: Message) -> None:
    await message.answer("💳 পেমেন্ট মেথড বেছে নিন:", reply_markup=deposit_method_keyboard())


@router.message(F.text == BTN_TRANSACTIONS)
async def wallet_transactions_redirect(message: Message, session: AsyncSession) -> None:
    # history.py-তে থাকা একই লজিক পুনর্ব্যবহার করা হলো (একই তথ্য, ভিন্ন বাটন থেকে)।
    from handlers.history import show_history  # local import avoids circular import

    await show_history(message, session)


async def _start_deposit(message: Message, state: FSMContext, method: str) -> None:
    await state.set_state(DepositStates.waiting_amount)
    await state.update_data(method=method)
    await message.answer(f"💰 জমাকৃত টাকার পরিমাণ লিখুন (শুধু সংখ্যা):")


@router.message(F.text == BTN_BKASH)
async def start_bkash_deposit(message: Message, state: FSMContext, session: AsyncSession) -> None:
    number = await get_setting(session, "bkash_number")
    instructions = await get_setting(session, "bkash_instructions")
    min_dep = await get_setting(session, "min_deposit")
    max_dep = await get_setting(session, "max_deposit")

    if not number:
        await message.answer("⚠️ বিকাশ পেমেন্ট এখনো কনফিগার করা হয়নি। এডমিনের সাথে যোগাযোগ করুন।")
        return

    text = (
        "💚 বিকাশ (bKash) দিয়ে ডিপোজিট\n\n"
        f"এই নাম্বারে সেন্ড মানি করুন:\n📞 {number}\n\n"
        f"সর্বনিম্ন: {min_dep}\nসর্বোচ্চ: {max_dep}\n"
    )
    if instructions:
        text += f"\nনির্দেশনা: {instructions}\n"
    await message.answer(text)
    await _start_deposit(message, state, "bKash")


@router.message(F.text == BTN_NAGAD)
async def start_nagad_deposit(message: Message, state: FSMContext, session: AsyncSession) -> None:
    number = await get_setting(session, "nagad_number")
    instructions = await get_setting(session, "nagad_instructions")
    min_dep = await get_setting(session, "min_deposit")
    max_dep = await get_setting(session, "max_deposit")

    if not number:
        await message.answer("⚠️ নগদ পেমেন্ট এখনো কনফিগার করা হয়নি। এডমিনের সাথে যোগাযোগ করুন।")
        return

    text = (
        "🟠 নগদ (Nagad) দিয়ে ডিপোজিট\n\n"
        f"এই নাম্বারে সেন্ড মানি করুন:\n📞 {number}\n\n"
        f"সর্বনিম্ন: {min_dep}\nসর্বোচ্চ: {max_dep}\n"
    )
    if instructions:
        text += f"\nনির্দেশনা: {instructions}\n"
    await message.answer(text)
    await _start_deposit(message, state, "Nagad")


@router.message(DepositStates.waiting_amount)
async def deposit_receive_amount(message: Message, state: FSMContext, session: AsyncSession) -> None:
    raw = message.text.strip() if message.text else ""
    try:
        amount = Decimal(raw)
    except InvalidOperation:
        await message.answer("দয়া করে একটি বৈধ সংখ্যা লিখুন।")
        return

    min_dep = Decimal(await get_setting(session, "min_deposit") or "0")
    max_dep = Decimal(await get_setting(session, "max_deposit") or "999999999")
    if amount < min_dep or amount > max_dep:
        await message.answer(f"⚠️ পরিমাণ অবশ্যই {min_dep} থেকে {max_dep}-এর মধ্যে হতে হবে।")
        return

    await state.update_data(amount=str(amount))
    await state.set_state(DepositStates.waiting_sender_number)
    await message.answer("📱 যে নাম্বার থেকে টাকা পাঠিয়েছেন তা লিখুন:")


@router.message(DepositStates.waiting_sender_number)
async def deposit_receive_sender(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.strip():
        await message.answer("দয়া করে একটি বৈধ নাম্বার লিখুন।")
        return
    await state.update_data(sender_number=message.text.strip())
    await state.set_state(DepositStates.waiting_transaction_id)
    await message.answer("🧾 Transaction ID লিখুন:")


@router.message(DepositStates.waiting_transaction_id)
async def deposit_receive_trxid(message: Message, state: FSMContext, session: AsyncSession) -> None:
    trx_id = message.text.strip() if message.text else ""
    if not trx_id:
        await message.answer("দয়া করে একটি বৈধ Transaction ID লিখুন।")
        return

    existing = await session.scalar(select(Deposit).where(Deposit.transaction_id == trx_id))
    if existing:
        await message.answer("⚠️ এই Transaction ID ইতিমধ্যে ব্যবহার করা হয়েছে। দয়া করে সঠিক ID দিন।")
        return

    await state.update_data(transaction_id=trx_id)
    await state.set_state(DepositStates.confirming)

    data = await state.get_data()
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY
    text = (
        "🧾 ডিপোজিট সামারি\n\n"
        f"পেমেন্ট মেথড: {data['method']}\n"
        f"পরিমাণ: {data['amount']} {currency}\n"
        f"সেন্ডার নাম্বার: {data['sender_number']}\n"
        f"Transaction ID: {data['transaction_id']}"
    )
    await message.answer(text, reply_markup=deposit_confirm_keyboard())


@router.callback_query(DepositStates.confirming, F.data == "deposit_submit")
async def deposit_submit(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    user = await session.scalar(select(User).where(User.telegram_id == callback.from_user.id))
    if not user:
        await callback.answer("সমস্যা হয়েছে।", show_alert=True)
        return

    # Re-check uniqueness right before insert to close the race window.
    existing = await session.scalar(select(Deposit).where(Deposit.transaction_id == data["transaction_id"]))
    if existing:
        await callback.message.edit_text("⚠️ এই Transaction ID ইতিমধ্যে ব্যবহার করা হয়েছে।")
        await state.clear()
        await callback.answer()
        return

    deposit = Deposit(
        user_id=user.id,
        payment_method=data["method"],
        amount=Decimal(data["amount"]),
        sender_number=data["sender_number"],
        transaction_id=data["transaction_id"],
    )
    session.add(deposit)
    await session.commit()
    await session.refresh(deposit)

    await state.clear()
    await callback.message.edit_text(
        "⏳ ডিপোজিট সাবমিট হয়েছে সফলভাবে।\nআপনার অনুরোধটি এডমিন রিভিউয়ের অপেক্ষায় আছে।"
    )
    await callback.answer()

    # Notify all admins
    from config import settings as _settings

    for admin_id in _settings.admin_ids:
        try:
            currency = await get_setting(session, "currency") or _settings.DEFAULT_CURRENCY
            text = (
                "💳 নতুন ডিপোজিট রিকোয়েস্ট\n\n"
                f"Deposit ID: {deposit.deposit_uid}\n"
                f"User: {user.first_name} (@{user.username or '-'}) | ID: {user.telegram_id}\n"
                f"মেথড: {deposit.payment_method}\n"
                f"পরিমাণ: {deposit.amount:.2f} {currency}\n"
                f"সেন্ডার নাম্বার: {deposit.sender_number}\n"
                f"Transaction ID: {deposit.transaction_id}"
            )
            from keyboards.inline import admin_deposit_review_keyboard

            await callback.bot.send_message(
                admin_id, text, reply_markup=admin_deposit_review_keyboard(deposit.id)
            )
        except Exception:  # noqa: BLE001
            pass


@router.callback_query(F.data == "deposit_cancel")
async def deposit_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("❌ ডিপোজিট বাতিল করা হয়েছে।")
    await callback.answer()
