"""
Section 11 (Order Status Sync) implementation.

APScheduler periodically calls sync_all_processing_orders(), which:
- fetches every order currently PROCESSING/PARTIAL that has an api_order_id
- calls the provider's status endpoint
- updates internal status/progress/start_count/current_count
- notifies the customer when an order newly reaches COMPLETED
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from aiogram import Bot
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from database.models import ApiProvider, Order, OrderEvent, OrderStatus, User
from services.api_client import ApiClientError, SmmApiClient

logger = logging.getLogger(__name__)

# বাইরের API-এর status string আমাদের internal OrderStatus-এ ম্যাপ করা।
# প্রোভাইডাররা সাধারণত এই common values ব্যবহার করে; দরকার হলে বাড়ানো যাবে।
_STATUS_MAP = {
    "pending": OrderStatus.PENDING,
    "in progress": OrderStatus.PROCESSING,
    "processing": OrderStatus.PROCESSING,
    "partial": OrderStatus.PARTIAL,
    "completed": OrderStatus.COMPLETED,
    "canceled": OrderStatus.CANCELLED,
    "cancelled": OrderStatus.CANCELLED,
}


async def sync_all_processing_orders(bot: Bot, session_pool: async_sessionmaker) -> None:
    async with session_pool() as session:
        orders = (
            await session.scalars(
                select(Order).where(
                    Order.status.in_([OrderStatus.PROCESSING, OrderStatus.PARTIAL]),
                    Order.api_order_id.is_not(None),
                )
            )
        ).all()

        for order in orders:
            provider = await session.get(ApiProvider, order.api_provider_id) if order.api_provider_id else None
            if not provider or not provider.is_active:
                continue

            client = SmmApiClient(provider.base_url, provider.api_key, provider.api_secret)
            try:
                result = await client.get_status(order.api_order_id)
            except ApiClientError as exc:
                logger.info("Order %s status sync failed: %s", order.order_uid, exc)
                continue

            raw_status = str(result.get("status", "")).strip().lower()
            new_status = _STATUS_MAP.get(raw_status)

            was_completed = order.status == OrderStatus.COMPLETED
            if new_status and new_status != order.status:
                order.status = new_status
                session.add(
                    OrderEvent(order_id=order.id, event_type=f"SYNC_{new_status.value}", message=f"api_status={raw_status}")
                )

            order.api_status = raw_status or order.api_status
            if "start_count" in result:
                try:
                    order.start_count = int(result["start_count"])
                except (TypeError, ValueError):
                    pass
            if "remains" in result and order.start_count is not None:
                try:
                    remains = int(result["remains"])
                    order.current_count = order.start_count + (order.quantity - remains)
                    order.progress = max(0, min(100, round(((order.quantity - remains) / order.quantity) * 100)))
                except (TypeError, ValueError, ZeroDivisionError):
                    pass

            order.last_api_sync = datetime.now(timezone.utc)
            if order.status == OrderStatus.COMPLETED and not order.completed_at:
                order.completed_at = order.last_api_sync

            await session.commit()

            if order.status == OrderStatus.COMPLETED and not was_completed:
                user = await session.get(User, order.user_id)
                if user:
                    try:
                        await bot.send_message(
                            user.telegram_id, f"✅ আপনার অর্ডার {order.order_uid} সম্পন্ন হয়েছে!"
                        )
                    except Exception:  # noqa: BLE001
                        pass
