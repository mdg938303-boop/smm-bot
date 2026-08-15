from __future__ import annotations

from datetime import datetime, timedelta, timezone

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Deposit, DepositStatus, Order, OrderStatus, User, UserStatus
from database.settings_repo import get_setting
from keyboards.admin import BTN_A_DASHBOARD
from utils.filters import IsAdmin

router = Router(name="admin_dashboard")
router.message.filter(IsAdmin())


async def _count_orders(session: AsyncSession, status: OrderStatus | None, since: datetime | None = None) -> int:
    query = select(func.count(Order.id))
    if status is not None:
        query = query.where(Order.status == status)
    if since is not None:
        query = query.where(Order.created_at >= since)
    return await session.scalar(query) or 0


@router.message(F.text == BTN_A_DASHBOARD)
async def show_dashboard(message: Message, session: AsyncSession) -> None:
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = now - timedelta(days=7)
    month_start = now - timedelta(days=30)

    total_users = await session.scalar(select(func.count(User.id))) or 0
    active_users = await session.scalar(select(func.count(User.id)).where(User.status == UserStatus.ACTIVE)) or 0

    total_orders = await _count_orders(session, None)
    pending_orders = await _count_orders(session, OrderStatus.PENDING)
    processing_orders = await _count_orders(session, OrderStatus.PROCESSING)
    completed_orders = await _count_orders(session, OrderStatus.COMPLETED)
    failed_orders = await _count_orders(session, OrderStatus.FAILED)

    pending_deposits = await session.scalar(
        select(func.count(Deposit.id)).where(Deposit.status == DepositStatus.PENDING_REVIEW)
    ) or 0
    total_deposits = await session.scalar(
        select(func.coalesce(func.sum(Deposit.amount), 0)).where(Deposit.status == DepositStatus.APPROVED)
    ) or 0

    total_sales = await session.scalar(
        select(func.coalesce(func.sum(Order.selling_price), 0)).where(
            Order.status.in_([OrderStatus.PROCESSING, OrderStatus.COMPLETED, OrderStatus.PARTIAL])
        )
    ) or 0
    total_api_cost = await session.scalar(
        select(func.coalesce(func.sum(Order.cost_price), 0)).where(
            Order.status.in_([OrderStatus.PROCESSING, OrderStatus.COMPLETED, OrderStatus.PARTIAL])
        )
    ) or 0
    total_refunds = await session.scalar(
        select(func.coalesce(func.sum(Order.selling_price), 0)).where(Order.status == OrderStatus.REFUNDED)
    ) or 0
    total_profit = (total_sales - total_api_cost) - total_refunds

    orders_today = await _count_orders(session, None, today_start)
    orders_week = await _count_orders(session, None, week_start)
    orders_month = await _count_orders(session, None, month_start)

    text = (
        "📊 এডমিন ড্যাশবোর্ড\n\n"
        f"👥 মোট ইউজার: {total_users} | সক্রিয়: {active_users}\n\n"
        f"🛒 মোট অর্ডার: {total_orders}\n"
        f"⏳ পেন্ডিং: {pending_orders} | ⚙️ প্রসেসিং: {processing_orders}\n"
        f"✅ সম্পন্ন: {completed_orders} | ❌ ব্যর্থ: {failed_orders}\n\n"
        f"💳 পেন্ডিং ডিপোজিট: {pending_deposits}\n"
        f"💵 মোট ডিপোজিট: {total_deposits:.2f} {currency}\n\n"
        f"💰 মোট বিক্রি: {total_sales:.2f} {currency}\n"
        f"🔌 মোট API খরচ: {total_api_cost:.2f} {currency}\n"
        f"↩️ মোট রিফান্ড: {total_refunds:.2f} {currency}\n"
        f"📈 আনুমানিক প্রফিট: {total_profit:.2f} {currency}\n\n"
        f"📅 আজকের অর্ডার: {orders_today}\n"
        f"📅 এই সপ্তাহের অর্ডার: {orders_week}\n"
        f"📅 এই মাসের অর্ডার: {orders_month}"
    )
    await message.answer(text)
