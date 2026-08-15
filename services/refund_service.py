from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Order, OrderEvent, OrderStatus, Transaction, TransactionType, User


class RefundError(Exception):
    pass


async def refund_order(session: AsyncSession, order: Order, admin_telegram_id: int) -> None:
    if order.status == OrderStatus.REFUNDED:
        raise RefundError("এই অর্ডারটি আগেই রিফান্ড করা হয়েছে।")

    user = await session.get(User, order.user_id)
    if not user:
        raise RefundError("ইউজার পাওয়া যায়নি।")

    balance_before = user.balance
    user.balance = user.balance + order.selling_price
    session.add(
        Transaction(
            user_id=user.id,
            type=TransactionType.REFUND,
            amount=order.selling_price,
            balance_before=balance_before,
            balance_after=user.balance,
            reference_type="order",
            reference_id=order.id,
            note=f"Refund for order #{order.order_uid} by admin {admin_telegram_id}",
        )
    )
    order.status = OrderStatus.REFUNDED
    session.add(
        OrderEvent(order_id=order.id, event_type="REFUNDED", message=f"Refunded by admin {admin_telegram_id}")
    )
    await session.commit()
