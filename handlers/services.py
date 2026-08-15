from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Category, Service
from database.settings_repo import get_setting
from keyboards.customer import BTN_SERVICES
from keyboards.inline import categories_keyboard, service_detail_keyboard, services_keyboard

router = Router(name="services")

EMPTY_SERVICES_TEXT = (
    "😔 এই মুহূর্তে কোনো সার্ভিস উপলব্ধ নেই।\n"
    "অনুগ্রহ করে পরে আবার চেষ্টা করুন।"
)


@router.message(F.text == BTN_SERVICES)
async def show_categories(message: Message, session: AsyncSession) -> None:
    categories = (
        await session.scalars(
            select(Category).where(Category.is_active.is_(True)).order_by(Category.sort_order, Category.name)
        )
    ).all()

    if not categories:
        await message.answer(EMPTY_SERVICES_TEXT)
        return

    await message.answer("🛍️ একটি ক্যাটাগরি বেছে নিন:", reply_markup=categories_keyboard(list(categories)))


@router.callback_query(F.data.startswith("cat:"))
async def show_services_in_category(callback: CallbackQuery, session: AsyncSession) -> None:
    category_id = int(callback.data.split(":", 1)[1])
    category = await session.get(Category, category_id)
    if not category or not category.is_active:
        await callback.answer("এই ক্যাটাগরিটি আর উপলব্ধ নেই।", show_alert=True)
        return

    services = (
        await session.scalars(
            select(Service)
            .where(Service.category_id == category_id, Service.is_active.is_(True))
            .order_by(Service.sort_order, Service.name)
        )
    ).all()

    if not services:
        await callback.message.edit_text(
            f"{category.icon or '📁'} {category.name}\n\n" + EMPTY_SERVICES_TEXT
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        f"{category.icon or '📁'} {category.name} — একটি সার্ভিস বেছে নিন:",
        reply_markup=services_keyboard(list(services)),
    )
    await callback.answer()


@router.callback_query(F.data == "cat_back")
async def back_to_categories(callback: CallbackQuery, session: AsyncSession) -> None:
    categories = (
        await session.scalars(
            select(Category).where(Category.is_active.is_(True)).order_by(Category.sort_order, Category.name)
        )
    ).all()
    if not categories:
        await callback.message.edit_text(EMPTY_SERVICES_TEXT)
        await callback.answer()
        return
    await callback.message.edit_text(
        "🛍️ একটি ক্যাটাগরি বেছে নিন:", reply_markup=categories_keyboard(list(categories))
    )
    await callback.answer()


@router.callback_query(F.data.startswith("svc:"))
async def show_service_detail(callback: CallbackQuery, session: AsyncSession) -> None:
    service_id = int(callback.data.split(":", 1)[1])
    service = await session.get(Service, service_id)
    if not service or not service.is_active:
        await callback.answer("এই সার্ভিসটি আর উপলব্ধ নেই।", show_alert=True)
        return

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    text = (
        f"📦 {service.name}\n\n"
        f"📝 বিবরণ: {service.description or '-'}\n"
        f"💰 মূল্য: {service.selling_price} {currency} / প্রতি ইউনিট\n"
        f"🔢 সর্বনিম্ন: {service.min_quantity}\n"
        f"🔢 সর্বোচ্চ: {service.max_quantity}\n"
        f"⏱ আনুমানিক সময়: {service.delivery_time or 'জানানো হয়নি'}\n"
        f"📌 শর্তাবলী: {service.requirements or '-'}\n"
    )
    await callback.message.edit_text(text, reply_markup=service_detail_keyboard(service.id))
    await callback.answer()


@router.callback_query(F.data == "svc_back")
async def back_to_services(callback: CallbackQuery, session: AsyncSession) -> None:
    # svc_back doesn't carry the category id, so send the user back to the
    # category list — one tap away from their service list again.
    await back_to_categories(callback, session)
