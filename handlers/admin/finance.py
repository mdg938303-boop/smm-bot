from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Order, OrderStatus
from database.settings_repo import get_setting
from keyboards.admin import BTN_A_FINANCE
from utils.filters import IsAdmin

router = Router(name="admin_finance")
router.message.filter(IsAdmin())


@router.message(F.text == BTN_A_FINANCE)
async def show_finance(message: Message, session: AsyncSession) -> None:
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    counted_statuses = [OrderStatus.PROCESSING, OrderStatus.COMPLETED, OrderStatus.PARTIAL, OrderStatus.REFUNDED]

    gross_sales = await session.scalar(
        select(func.coalesce(func.sum(Order.selling_price), 0)).where(Order.status.in_(counted_statuses))
    ) or 0
    api_cost = await session.scalar(
        select(func.coalesce(func.sum(Order.cost_price), 0)).where(Order.status.in_(counted_statuses))
    ) or 0
    refunds = await session.scalar(
        select(func.coalesce(func.sum(Order.selling_price), 0)).where(Order.status == OrderStatus.REFUNDED)
    ) or 0

    net_revenue = gross_sales - refunds
    estimated_profit = net_revenue - api_cost

    text = (
        "💰 ফাইন্যান্স রিপোর্ট\n\n"
        f"Gross Sales: {gross_sales:.2f} {currency}\n"
        f"API Cost: {api_cost:.2f} {currency}\n"
        f"Refunds: {refunds:.2f} {currency}\n"
        f"Net Revenue: {net_revenue:.2f} {currency}\n"
        f"Estimated Profit: {estimated_profit:.2f} {currency}"
    )
    await message.answer(text)
