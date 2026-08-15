from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Order, OrderEvent, OrderStatus, User
from database.settings_repo import get_setting
from keyboards.admin import BTN_A_ORDERS
from keyboards.inline import admin_order_actions_keyboard
from services.refund_service import RefundError, refund_order
from utils.audit import log_action
from utils.filters import IsAdmin

router = Router(name="admin_orders")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

FILTER_LABELS = {
    "all": "📋 সকল",
    "pending": "⏳ পেন্ডিং",
    "processing": "⚙️ প্রসেসিং",
    "completed": "✅ সম্পন্ন",
    "failed": "❌ ব্যর্থ",
    "cancelled": "❌ বাতিল",
    "refunded": "↩️ রিফান্ডেড",
}

STATUS_MAP = {
    "pending": OrderStatus.PENDING,
    "processing": OrderStatus.PROCESSING,
    "completed": OrderStatus.COMPLETED,
    "failed": OrderStatus.FAILED,
    "cancelled": OrderStatus.CANCELLED,
    "refunded": OrderStatus.REFUNDED,
}


@router.message(F.text == BTN_A_ORDERS)
async def open_orders_menu(message: Message) -> None:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=label, callback_data=f"ordfilter:{key}")]
            for key, label in FILTER_LABELS.items()
        ]
    )
    await message.answer("📦 অর্ডার ফিল্টার বেছে নিন:", reply_markup=kb)


@router.callback_query(F.data.startswith("ordfilter:"))
async def list_orders(callback: CallbackQuery, session: AsyncSession) -> None:
    key = callback.data.split(":", 1)[1]
    query = select(Order).order_by(Order.created_at.desc()).limit(15)
    if key != "all":
        query = query.where(Order.status == STATUS_MAP[key])
    orders = (await session.scalars(query)).all()

    await callback.answer()
    if not orders:
        await callback.message.answer("এই ফিল্টারে কোনো অর্ডার পাওয়া যায়নি।")
        return

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    for o in orders:
        user = await session.get(User, o.user_id)
        text = (
            f"🆔 {o.order_uid}\n"
            f"User: {user.telegram_id if user else '-'} (@{user.username if user else '-'})\n"
            f"টার্গেট: {o.target}\n"
            f"পরিমাণ: {o.quantity}\n"
            f"Selling: {o.selling_price:.2f} {currency} | Cost: {o.cost_price:.2f} | Profit: {o.profit:.2f}\n"
            f"API Order ID: {o.api_order_id or '-'}\n"
            f"স্ট্যাটাস: {o.status.value} | Progress: {o.progress}%\n"
            f"তারিখ: {o.created_at.strftime('%d-%m-%Y %H:%M')}"
        )
        await callback.message.answer(text, reply_markup=admin_order_actions_keyboard(o.id))


@router.callback_query(F.data.startswith("ord_processing:"))
async def set_processing(callback: CallbackQuery, session: AsyncSession) -> None:
    await _transition(callback, session, OrderStatus.PROCESSING)


@router.callback_query(F.data.startswith("ord_complete:"))
async def set_complete(callback: CallbackQuery, session: AsyncSession) -> None:
    await _transition(callback, session, OrderStatus.COMPLETED)


@router.callback_query(F.data.startswith("ord_cancel:"))
async def set_cancel(callback: CallbackQuery, session: AsyncSession) -> None:
    await _transition(callback, session, OrderStatus.CANCELLED)


# একটি অর্ডার কোন স্ট্যাটাস থেকে কোন স্ট্যাটাসে যেতে পারে তার বৈধ ম্যাপ —
# spec অনুযায়ী "Only allow status changes according to valid state transitions".
VALID_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING: {OrderStatus.PROCESSING, OrderStatus.CANCELLED, OrderStatus.FAILED},
    OrderStatus.PROCESSING: {OrderStatus.PARTIAL, OrderStatus.COMPLETED, OrderStatus.CANCELLED},
    OrderStatus.PARTIAL: {OrderStatus.COMPLETED, OrderStatus.CANCELLED},
    OrderStatus.COMPLETED: set(),
    OrderStatus.CANCELLED: set(),
    OrderStatus.FAILED: set(),
    OrderStatus.REFUNDED: set(),
}


async def _transition(callback: CallbackQuery, session: AsyncSession, new_status: OrderStatus) -> None:
    order_id = int(callback.data.split(":", 1)[1])
    order = await session.get(Order, order_id)
    if not order:
        await callback.answer("অর্ডার পাওয়া যায়নি।", show_alert=True)
        return

    if new_status not in VALID_TRANSITIONS.get(order.status, set()):
        await callback.answer(f"'{order.status.value}' থেকে '{new_status.value}'-এ পরিবর্তন সম্ভব নয়।", show_alert=True)
        return

    order.status = new_status
    session.add(OrderEvent(order_id=order.id, event_type=new_status.value, message=f"Changed by admin {callback.from_user.id}"))
    await session.commit()

    await log_action(session, callback.from_user.id, "ORDER_STATUS_CHANGED", "order", order.id, new_status.value)
    await callback.answer(f"স্ট্যাটাস আপডেট হয়েছে: {new_status.value}")

    user = await session.get(User, order.user_id)
    if user:
        try:
            await callback.bot.send_message(
                user.telegram_id, f"📦 আপনার অর্ডার {order.order_uid}-এর স্ট্যাটাস: {new_status.value}"
            )
        except Exception:  # noqa: BLE001
            pass


@router.callback_query(F.data.startswith("ord_refund:"))
async def refund(callback: CallbackQuery, session: AsyncSession) -> None:
    order_id = int(callback.data.split(":", 1)[1])
    order = await session.get(Order, order_id)
    if not order:
        await callback.answer("অর্ডার পাওয়া যায়নি।", show_alert=True)
        return

    try:
        await refund_order(session, order, callback.from_user.id)
    except RefundError as exc:
        await callback.answer(str(exc), show_alert=True)
        return

    await log_action(session, callback.from_user.id, "ORDER_REFUNDED", "order", order.id)
    await callback.answer("রিফান্ড সম্পন্ন হয়েছে।")

    user = await session.get(User, order.user_id)
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY
    if user:
        try:
            await callback.bot.send_message(
                user.telegram_id,
                f"↩️ আপনার অর্ডার {order.order_uid}-এর জন্য {order.selling_price:.2f} {currency} রিফান্ড করা হয়েছে।",
            )
        except Exception:  # noqa: BLE001
            pass
