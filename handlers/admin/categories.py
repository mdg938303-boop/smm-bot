from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Category
from keyboards.admin import (
    BTN_A_BACK,
    BTN_A_CAT_ADD,
    BTN_A_CAT_LIST,
    BTN_A_CATEGORIES,
    admin_categories_keyboard,
)
from keyboards.inline import admin_category_row_keyboard
from utils.audit import log_action
from utils.filters import IsAdmin
from utils.states import AdminCategoryStates

router = Router(name="admin_categories")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(F.text == BTN_A_CATEGORIES)
async def open_categories_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("📂 ক্যাটাগরি ম্যানেজমেন্ট", reply_markup=admin_categories_keyboard())


# ---------------------------------------------------------------------------
# ➕ ক্যাটাগরি যোগ করা (৪-ধাপের FSM)
# ---------------------------------------------------------------------------

@router.message(F.text == BTN_A_CAT_ADD)
async def start_add_category(message: Message, state: FSMContext) -> None:
    await state.set_state(AdminCategoryStates.waiting_name)
    await message.answer(
        "➕ নতুন ক্যাটাগরি যোগ করা হচ্ছে।\n\nক্যাটাগরির নাম লিখুন:",
        reply_markup=None,
    )


@router.message(AdminCategoryStates.waiting_name)
async def add_category_name(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.strip():
        await message.answer("দয়া করে একটি বৈধ নাম লিখুন।")
        return
    await state.update_data(name=message.text.strip())
    await state.set_state(AdminCategoryStates.waiting_description)
    await message.answer("বিবরণ (description) লিখুন — না থাকলে '-' পাঠান:")


@router.message(AdminCategoryStates.waiting_description)
async def add_category_description(message: Message, state: FSMContext) -> None:
    desc = None if message.text.strip() == "-" else message.text.strip()
    await state.update_data(description=desc)
    await state.set_state(AdminCategoryStates.waiting_icon)
    await message.answer("একটি ইমোজি/আইকন পাঠান (যেমন 📱) — না থাকলে '-' পাঠান:")


@router.message(AdminCategoryStates.waiting_icon)
async def add_category_icon(message: Message, state: FSMContext) -> None:
    icon = None if message.text.strip() == "-" else message.text.strip()
    await state.update_data(icon=icon)
    await state.set_state(AdminCategoryStates.waiting_sort_order)
    await message.answer("Sort Order লিখুন (সংখ্যা, যেমন 1, 2, 3...) — না থাকলে 0 পাঠান:")


@router.message(AdminCategoryStates.waiting_sort_order)
async def add_category_sort_order(message: Message, state: FSMContext, session: AsyncSession) -> None:
    raw = message.text.strip()
    if not raw.lstrip("-").isdigit():
        await message.answer("দয়া করে একটি সংখ্যা লিখুন।")
        return

    data = await state.get_data()
    category = Category(
        name=data["name"],
        description=data.get("description"),
        icon=data.get("icon"),
        sort_order=int(raw),
        is_active=True,
    )
    session.add(category)
    await session.commit()
    await session.refresh(category)

    await log_action(
        session, message.from_user.id, "CATEGORY_CREATED", "category", category.id, category.name
    )

    await state.clear()
    await message.answer(
        f"✅ ক্যাটাগরি তৈরি হয়েছে: {category.icon or '📁'} {category.name}",
        reply_markup=admin_categories_keyboard(),
    )


# ---------------------------------------------------------------------------
# 📋 ক্যাটাগরি লিস্ট + Enable/Disable/Edit/Delete
# ---------------------------------------------------------------------------

@router.message(F.text == BTN_A_CAT_LIST)
async def list_categories(message: Message, session: AsyncSession) -> None:
    categories = (await session.scalars(select(Category).order_by(Category.sort_order, Category.name))).all()

    if not categories:
        await message.answer("এখনো কোনো ক্যাটাগরি তৈরি করা হয়নি। '➕ ক্যাটাগরি যোগ করুন' দিয়ে শুরু করুন।")
        return

    for c in categories:
        status = "🟢 সক্রিয়" if c.is_active else "🔴 নিষ্ক্রিয়"
        text = (
            f"{c.icon or '📁'} {c.name}\n"
            f"বিবরণ: {c.description or '-'}\n"
            f"Sort Order: {c.sort_order}\n"
            f"স্ট্যাটাস: {status}"
        )
        await message.answer(text, reply_markup=admin_category_row_keyboard(c.id, c.is_active))


@router.callback_query(F.data.startswith("cat_toggle:"))
async def toggle_category(callback: CallbackQuery, session: AsyncSession) -> None:
    category_id = int(callback.data.split(":", 1)[1])
    category = await session.get(Category, category_id)
    if not category:
        await callback.answer("ক্যাটাগরিটি পাওয়া যায়নি।", show_alert=True)
        return

    category.is_active = not category.is_active
    await session.commit()
    await log_action(
        session,
        callback.from_user.id,
        "CATEGORY_TOGGLED",
        "category",
        category.id,
        f"is_active={category.is_active}",
    )

    status = "🟢 সক্রিয়" if category.is_active else "🔴 নিষ্ক্রিয়"
    await callback.answer(f"স্ট্যাটাস আপডেট হয়েছে: {status}")
    await callback.message.edit_reply_markup(reply_markup=admin_category_row_keyboard(category.id, category.is_active))


@router.callback_query(F.data.startswith("cat_delete:"))
async def delete_category(callback: CallbackQuery, session: AsyncSession) -> None:
    category_id = int(callback.data.split(":", 1)[1])
    category = await session.get(Category, category_id)
    if not category:
        await callback.answer("ক্যাটাগরিটি পাওয়া যায়নি।", show_alert=True)
        return

    # Guard: don't allow deleting a category that still has services under it —
    # this would orphan Service.category_id and break customer browsing.
    from database.models import Service

    has_services = await session.scalar(select(Service.id).where(Service.category_id == category_id).limit(1))
    if has_services:
        await callback.answer(
            "এই ক্যাটাগরির অধীনে সার্ভিস আছে। আগে সেগুলো মুছুন বা অন্য ক্যাটাগরিতে সরান।",
            show_alert=True,
        )
        return

    name = category.name
    await session.delete(category)
    await session.commit()
    await log_action(session, callback.from_user.id, "CATEGORY_DELETED", "category", category_id, name)

    await callback.message.edit_text(f"🗑️ ক্যাটাগরি মুছে ফেলা হয়েছে: {name}")
    await callback.answer()


@router.callback_query(F.data.startswith("cat_edit:"))
async def edit_category_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    category_id = int(callback.data.split(":", 1)[1])
    await state.set_state(AdminCategoryStates.editing_value)
    await state.update_data(editing_category_id=category_id)
    await callback.message.answer("নতুন নাম লিখুন (শুধু নাম পরিবর্তন হবে):")
    await callback.answer()


@router.message(AdminCategoryStates.editing_value)
async def edit_category_save(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    category_id = data.get("editing_category_id")
    category = await session.get(Category, category_id) if category_id else None
    if not category:
        await state.clear()
        await message.answer("ক্যাটাগরিটি আর পাওয়া যাচ্ছে না।")
        return

    old_name = category.name
    category.name = message.text.strip()
    await session.commit()
    await log_action(
        session,
        message.from_user.id,
        "CATEGORY_RENAMED",
        "category",
        category.id,
        f"{old_name} -> {category.name}",
    )

    await state.clear()
    await message.answer(f"✅ নাম আপডেট হয়েছে: {category.name}", reply_markup=admin_categories_keyboard())
