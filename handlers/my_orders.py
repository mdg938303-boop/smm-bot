from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Order, OrderStatus, User
from database.settings_repo import get_setting
from keyboards.customer import (
    BTN_MY_ORDERS,
    BTN_ORDERS_ALL,
    BTN_ORDERS_CANCELLED,
    BTN_ORDERS_COMPLETED,
    BTN_ORDERS_PENDING,
    BTN_ORDERS_PROCESSING,
    my_orders_menu_keyboard,
)

router = Router(name="my_orders")

STATUS_LABELS = {
    OrderStatus.PENDING: "⏳ পেন্ডিং",
    OrderStatus.PROCESSING: "⚙️ প্রসেসিং",
    OrderStatus.PARTIAL: "🟡 আংশিক",
    OrderStatus.COMPLETED: "✅ সম্পন্ন",
    OrderStatus.CANCELLED: "❌ বাতিল",
    OrderStatus.FAILED: "❌ ব্যর্থ",
    OrderStatus.REFUNDED: "↩️ রিফান্ডেড",
}


@router.message(F.text == BTN_MY_ORDERS)
async def open_my_orders(message: Message) -> None:
    await message.answer("📦 আমার অর্ডার — একটি ফিল্টার বেছে নিন:", reply_markup=my_orders_menu_keyboard())


async def _list_orders(message: Message, session: AsyncSession, status: OrderStatus | None) -> None:
    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if not user:
        await message.answer("অনুগ্রহ করে প্রথমে /start দিন।")
        return

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    query = select(Order).where(Order.user_id == user.id)
    if status is not None:
        query = query.where(Order.status == status)
    query = query.order_by(Order.created_at.desc()).limit(20)

    orders = (await session.scalars(query)).all()
    if not orders:
        await message.answer("এই ফিল্টারে কোনো অর্ডার পাওয়া যায়নি।")
        return

    for o in orders:
        text = (
            f"🆔 {o.order_uid}\n"
            f"টার্গেট: {o.target}\n"
            f"পরিমাণ: {o.quantity}\n"
            f"মূল্য: {o.selling_price:.2f} {currency}\n"
            f"স্ট্যাটাস: {STATUS_LABELS.get(o.status, o.status.value)}\n"
            f"অগ্রগতি: {o.progress}%\n"
            f"তারিখ: {o.created_at.strftime('%d-%m-%Y %H:%M')}"
        )
        await message.answer(text)


@router.message(F.text == BTN_ORDERS_ALL)
async def orders_all(message: Message, session: AsyncSession) -> None:
    await _list_orders(message, session, None)


@router.message(F.text == BTN_ORDERS_PENDING)
async def orders_pending(message: Message, session: AsyncSession) -> None:
    await _list_orders(message, session, OrderStatus.PENDING)


@router.message(F.text == BTN_ORDERS_PROCESSING)
async def orders_processing(message: Message, session: AsyncSession) -> None:
    await _list_orders(message, session, OrderStatus.PROCESSING)


@router.message(F.text == BTN_ORDERS_COMPLETED)
async def orders_completed(message: Message, session: AsyncSession) -> None:
    await _list_orders(message, session, OrderStatus.COMPLETED)


@router.message(F.text == BTN_ORDERS_CANCELLED)
async def orders_cancelled(message: Message, session: AsyncSession) -> None:
    await _list_orders(message, session, OrderStatus.CANCELLED)
