from __future__ import annotations

from decimal import Decimal

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Service, User
from database.settings_repo import get_setting
from keyboards.customer import main_menu_keyboard
from keyboards.inline import order_confirm_keyboard
from services.order_service import OrderValidationError, create_order, validate_order_inputs
from utils.states import OrderStates

router = Router(name="order")


@router.callback_query(F.data.startswith("order_start:"))
async def order_start(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    service_id = int(callback.data.split(":", 1)[1])
    service = await session.get(Service, service_id)
    if not service or not service.is_active:
        await callback.answer("এই সার্ভিসটি আর উপলব্ধ নেই।", show_alert=True)
        return

    await state.set_state(OrderStates.waiting_target)
    await state.update_data(service_id=service_id)
    await callback.message.answer("🔗 দয়া করে টার্গেট (লিংক/ইউজারনেম) পাঠান:")
    await callback.answer()


@router.message(OrderStates.waiting_target)
async def order_receive_target(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.strip():
        await message.answer("দয়া করে একটি বৈধ টার্গেট পাঠান।")
        return
    await state.update_data(target=message.text.strip())
    await state.set_state(OrderStates.waiting_quantity)
    await message.answer("🔢 পরিমাণ (quantity) লিখুন:")


@router.message(OrderStates.waiting_quantity)
async def order_receive_quantity(message: Message, state: FSMContext, session: AsyncSession) -> None:
    raw = message.text.strip() if message.text else ""
    if not raw.isdigit():
        await message.answer("দয়া করে একটি বৈধ সংখ্যা লিখুন।")
        return

    quantity = int(raw)
    data = await state.get_data()
    service_id = data["service_id"]
    target = data["target"]

    try:
        service = await validate_order_inputs(session, service_id, target, quantity)
    except OrderValidationError as exc:
        await message.answer(f"⚠️ {exc}")
        return

    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    total: Decimal = service.selling_price * quantity
    balance_after = user.balance - total

    await state.update_data(quantity=quantity)
    await state.set_state(OrderStates.confirming)

    text = (
        "🧾 অর্ডার সামারি\n\n"
        f"সার্ভিস: {service.name}\n"
        f"টার্গেট: {target}\n"
        f"পরিমাণ: {quantity}\n"
        f"একক মূল্য: {service.selling_price} {currency}\n"
        f"সর্বমোট: {total:.2f} {currency}\n\n"
        f"বর্তমান ব্যালেন্স: {user.balance:.2f} {currency}\n"
        f"অর্ডারের পর ব্যালেন্স: {balance_after:.2f} {currency}"
    )
    await message.answer(text, reply_markup=order_confirm_keyboard())


@router.callback_query(OrderStates.confirming, F.data == "order_confirm")
async def order_confirm(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    service = await session.get(Service, data["service_id"])
    user = await session.scalar(select(User).where(User.telegram_id == callback.from_user.id))

    if not service or not user:
        await callback.answer("সমস্যা হয়েছে, আবার চেষ্টা করুন।", show_alert=True)
        await state.clear()
        return

    await callback.message.edit_text("⏳ অর্ডার প্রসেস করা হচ্ছে...")

    try:
        result = await create_order(session, user, service, data["target"], data["quantity"])
    except OrderValidationError as exc:
        await callback.message.answer(f"⚠️ {exc}")
        await state.clear()
        await callback.answer()
        return

    await state.clear()
    footer = f"\n\nOrder ID: {result.order.order_uid}" if result.success else ""
    await callback.message.answer(result.message + footer, reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "order_cancel")
async def order_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("❌ অর্ডার বাতিল করা হয়েছে।")
    await callback.answer()
