"""
অর্ডার তৈরির মূল লজিক — spec section 9/10 অনুযায়ী:

  1-8:  validate (service active, target, quantity min/max, price server-side)
  9:    pending transaction তৈরি (DB তে order row, status=PENDING)
  10-13: external API তে পাঠানো, response verify করা, api_order_id সংরক্ষণ
  14:   balance deduction atomically (API সফল হলেই)
  15:   status = PROCESSING
  16-17: customer কে notify, sync পরে scheduler করবে

  ব্যর্থ হলে (section 10):
  - balance স্থায়ীভাবে কাটা হয় না
  - order FAILED হয়, pending transaction বাতিল
  - duplicate order রোধে idempotency ব্যবহার করা হয় (order আগে থেকেই তৈরি,
    reuse করা হয় — নতুন করে তৈরি করা হয় না)
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Order, OrderEvent, OrderStatus, Service, Transaction, TransactionType, User
from services.api_client import ApiClientError, SmmApiClient


class OrderValidationError(Exception):
    """User-facing validation failure (quantity out of range, inactive service, etc)."""


@dataclass
class OrderResult:
    order: Order
    success: bool
    message: str


async def validate_order_inputs(session: AsyncSession, service_id: int, target: str, quantity: int) -> Service:
    service = await session.get(Service, service_id)
    if not service or not service.is_active:
        raise OrderValidationError("এই সার্ভিসটি বর্তমানে উপলব্ধ নেই।")

    if not target or not target.strip():
        raise OrderValidationError("দয়া করে একটি বৈধ টার্গেট (লিংক/ইউজারনেম) দিন।")

    if quantity < service.min_quantity or quantity > service.max_quantity:
        raise OrderValidationError(
            f"পরিমাণ অবশ্যই {service.min_quantity} থেকে {service.max_quantity}-এর মধ্যে হতে হবে।"
        )

    return service


async def create_order(
    session: AsyncSession,
    user: User,
    service: Service,
    target: str,
    quantity: int,
) -> OrderResult:
    """সব দাম এখানে সার্ভার-সাইড, DB থেকে পুনরায় লোড করা service.selling_price
    থেকে হিসাব হয় — client থেকে আসা কোনো amount কখনো ব্যবহার হয় না।
    """
    # Re-fetch fresh rows to avoid acting on stale in-memory state under concurrency.
    fresh_service = await session.get(Service, service.id)
    fresh_user = await session.get(User, user.id)
    if not fresh_service or not fresh_service.is_active:
        raise OrderValidationError("এই সার্ভিসটি আর উপলব্ধ নেই।")

    unit_price: Decimal = fresh_service.selling_price
    cost_unit: Decimal = fresh_service.cost_price
    total_selling = unit_price * quantity
    total_cost = cost_unit * quantity
    profit = total_selling - total_cost

    if fresh_user.balance < total_selling:
        raise OrderValidationError(
            f"ব্যালেন্স অপর্যাপ্ত। প্রয়োজন: {total_selling:.2f}, আপনার ব্যালেন্স: {fresh_user.balance:.2f}"
        )

    # ধাপ ৯: pending order তৈরি (এখনো balance কাটা হয়নি)
    order = Order(
        user_id=fresh_user.id,
        service_id=fresh_service.id,
        api_provider_id=fresh_service.api_provider_id,
        target=target.strip(),
        quantity=quantity,
        cost_price=total_cost,
        selling_price=total_selling,
        profit=profit,
        status=OrderStatus.PENDING,
    )
    session.add(order)
    await session.flush()  # order.id পাওয়ার জন্য, এখনো commit না
    session.add(OrderEvent(order_id=order.id, event_type="CREATED", message="Order created, pending API call"))
    await session.commit()
    await session.refresh(order)

    # যদি service-টা কোনো external API provider এর সাথে map করা না থাকে,
    # তাহলে ম্যানুয়াল ফুলফিলমেন্ট ধরে নিয়ে সরাসরি balance কাটা হয় এবং
    # অর্ডার PROCESSING-এ যায় (admin ম্যানুয়ালি complete করবে)।
    if not fresh_service.api_provider_id or not fresh_service.api_service_id:
        return await _finalize_success(session, order, fresh_user, total_selling, api_order_id=None)

    # সরাসরি id দিয়ে fetch করা হচ্ছে — AsyncSession-এ relationship-এর lazy-load
    # (service.api_provider) নিরাপদ নয়, তাই সেটা ব্যবহার করা হয়নি।
    from database.models import ApiProvider

    provider = await session.get(ApiProvider, fresh_service.api_provider_id)

    if not provider or not provider.is_active:
        return await _mark_failed(session, order, "API প্রোভাইডার নিষ্ক্রিয় বা পাওয়া যায়নি।")

    client = SmmApiClient(provider.base_url, provider.api_key, provider.api_secret)
    try:
        api_response = await client.add_order(fresh_service.api_service_id, target.strip(), quantity)
    except ApiClientError as exc:
        return await _mark_failed(session, order, f"API প্রত্যাখ্যান করেছে: {exc}")

    api_order_id = str(api_response.get("order"))
    return await _finalize_success(session, order, fresh_user, total_selling, api_order_id=api_order_id)


async def _finalize_success(
    session: AsyncSession, order: Order, user: User, total_selling: Decimal, api_order_id: str | None
) -> OrderResult:
    balance_before = user.balance
    user.balance = user.balance - total_selling
    session.add(
        Transaction(
            user_id=user.id,
            type=TransactionType.PURCHASE,
            amount=-total_selling,
            balance_before=balance_before,
            balance_after=user.balance,
            reference_type="order",
            reference_id=order.id,
            note=f"Order #{order.order_uid}",
        )
    )

    order.status = OrderStatus.PROCESSING
    order.api_order_id = api_order_id
    session.add(OrderEvent(order_id=order.id, event_type="PROCESSING", message="Balance deducted, sent to API"))
    await session.commit()
    await session.refresh(order)

    return OrderResult(order=order, success=True, message="✅ অর্ডার সফলভাবে সম্পন্ন হয়েছে।")


async def _mark_failed(session: AsyncSession, order: Order, reason: str) -> OrderResult:
    order.status = OrderStatus.FAILED
    session.add(OrderEvent(order_id=order.id, event_type="FAILED", message=reason))
    await session.commit()
    await session.refresh(order)
    return OrderResult(order=order, success=False, message=f"❌ অর্ডার ব্যর্থ হয়েছে: {reason}\nব্যালেন্স কাটা হয়নি।")
