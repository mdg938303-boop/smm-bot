from __future__ import annotations

from decimal import Decimal, InvalidOperation

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import ApiProvider, Category, Service
from keyboards.admin import BTN_A_SERVICES, BTN_A_SVC_ADD, BTN_A_SVC_LIST, admin_services_keyboard
from utils.audit import log_action
from utils.filters import IsAdmin
from utils.states import AdminServiceStates

router = Router(name="admin_services")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(F.text == BTN_A_SERVICES)
async def open_services_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("🛍️ সার্ভিস ম্যানেজমেন্ট", reply_markup=admin_services_keyboard())


# ---------------------------------------------------------------------------
# ➕ সার্ভিস যোগ করা
# ---------------------------------------------------------------------------

@router.message(F.text == BTN_A_SVC_ADD)
async def start_add_service(message: Message, state: FSMContext, session: AsyncSession) -> None:
    categories = (await session.scalars(select(Category).order_by(Category.name))).all()
    if not categories:
        await message.answer("⚠️ আগে অন্তত একটি ক্যাটাগরি তৈরি করুন।")
        return

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"{c.icon or '📁'} {c.name}", callback_data=f"svcadd_cat:{c.id}")]
            for c in categories
        ]
    )
    await state.set_state(AdminServiceStates.waiting_category)
    await message.answer("কোন ক্যাটাগরিতে সার্ভিস যোগ করবেন?", reply_markup=kb)


@router.callback_query(AdminServiceStates.waiting_category, F.data.startswith("svcadd_cat:"))
async def pick_category(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    category_id = int(callback.data.split(":", 1)[1])
    await state.update_data(category_id=category_id)

    providers = (await session.scalars(select(ApiProvider).where(ApiProvider.is_active.is_(True)))).all()
    rows = [
        [InlineKeyboardButton(text=p.name, callback_data=f"svcadd_prov:{p.id}")] for p in providers
    ]
    rows.append([InlineKeyboardButton(text="🚫 কোনো API নেই (ম্যানুয়াল)", callback_data="svcadd_prov:none")])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)

    await state.set_state(AdminServiceStates.waiting_provider)
    await callback.message.edit_text("কোন API প্রোভাইডার ব্যবহার হবে?", reply_markup=kb)
    await callback.answer()


@router.callback_query(AdminServiceStates.waiting_provider, F.data.startswith("svcadd_prov:"))
async def pick_provider(callback: CallbackQuery, state: FSMContext) -> None:
    raw = callback.data.split(":", 1)[1]
    provider_id = None if raw == "none" else int(raw)
    await state.update_data(api_provider_id=provider_id)

    if provider_id is None:
        await state.update_data(api_service_id=None)
        await state.set_state(AdminServiceStates.waiting_name)
        await callback.message.edit_text("সার্ভিসের নাম লিখুন:")
    else:
        await state.set_state(AdminServiceStates.waiting_api_service_id)
        await callback.message.edit_text("প্রোভাইডারের API Service ID লিখুন:")
    await callback.answer()


@router.message(AdminServiceStates.waiting_api_service_id)
async def add_service_api_id(message: Message, state: FSMContext) -> None:
    await state.update_data(api_service_id=message.text.strip())
    await state.set_state(AdminServiceStates.waiting_name)
    await message.answer("সার্ভিসের নাম লিখুন:")


@router.message(AdminServiceStates.waiting_name)
async def add_service_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())
    await state.set_state(AdminServiceStates.waiting_description)
    await message.answer("বিবরণ লিখুন (না থাকলে '-'):")


@router.message(AdminServiceStates.waiting_description)
async def add_service_description(message: Message, state: FSMContext) -> None:
    desc = None if message.text.strip() == "-" else message.text.strip()
    await state.update_data(description=desc)
    await state.set_state(AdminServiceStates.waiting_requirements)
    await message.answer("শর্তাবলী/Requirements লিখুন (না থাকলে '-'):")


@router.message(AdminServiceStates.waiting_requirements)
async def add_service_requirements(message: Message, state: FSMContext) -> None:
    req = None if message.text.strip() == "-" else message.text.strip()
    await state.update_data(requirements=req)
    await state.set_state(AdminServiceStates.waiting_cost_price)
    await message.answer("API Cost Price লিখুন (প্রতি ইউনিট, শুধু সংখ্যা):")


def _parse_decimal(text: str) -> Decimal | None:
    try:
        return Decimal(text.strip())
    except InvalidOperation:
        return None


@router.message(AdminServiceStates.waiting_cost_price)
async def add_service_cost(message: Message, state: FSMContext) -> None:
    value = _parse_decimal(message.text)
    if value is None or value < 0:
        await message.answer("দয়া করে একটি বৈধ সংখ্যা লিখুন।")
        return
    await state.update_data(cost_price=str(value))
    await state.set_state(AdminServiceStates.waiting_selling_price)
    await message.answer("Selling Price লিখুন (প্রতি ইউনিট, কাস্টমারের জন্য):")


@router.message(AdminServiceStates.waiting_selling_price)
async def add_service_selling(message: Message, state: FSMContext) -> None:
    value = _parse_decimal(message.text)
    if value is None or value < 0:
        await message.answer("দয়া করে একটি বৈধ সংখ্যা লিখুন।")
        return
    await state.update_data(selling_price=str(value))
    await state.set_state(AdminServiceStates.waiting_min_qty)
    await message.answer("Minimum Quantity লিখুন:")


@router.message(AdminServiceStates.waiting_min_qty)
async def add_service_min(message: Message, state: FSMContext) -> None:
    if not message.text.strip().isdigit():
        await message.answer("দয়া করে একটি বৈধ সংখ্যা লিখুন।")
        return
    await state.update_data(min_quantity=int(message.text.strip()))
    await state.set_state(AdminServiceStates.waiting_max_qty)
    await message.answer("Maximum Quantity লিখুন:")


@router.message(AdminServiceStates.waiting_max_qty)
async def add_service_max(message: Message, state: FSMContext) -> None:
    if not message.text.strip().isdigit():
        await message.answer("দয়া করে একটি বৈধ সংখ্যা লিখুন।")
        return
    data = await state.get_data()
    max_q = int(message.text.strip())
    if max_q < data["min_quantity"]:
        await message.answer("Maximum অবশ্যই Minimum-এর চেয়ে বড় বা সমান হতে হবে।")
        return
    await state.update_data(max_quantity=max_q)
    await state.set_state(AdminServiceStates.waiting_delivery_time)
    await message.answer("আনুমানিক ডেলিভারি সময় লিখুন (যেমন '1-2 ঘণ্টা'), না থাকলে '-':")


@router.message(AdminServiceStates.waiting_delivery_time)
async def add_service_delivery(message: Message, state: FSMContext, session: AsyncSession) -> None:
    delivery = None if message.text.strip() == "-" else message.text.strip()
    data = await state.get_data()

    cost = Decimal(data["cost_price"])
    selling = Decimal(data["selling_price"])

    service = Service(
        category_id=data["category_id"],
        api_provider_id=data.get("api_provider_id"),
        api_service_id=data.get("api_service_id"),
        name=data["name"],
        description=data.get("description"),
        requirements=data.get("requirements"),
        cost_price=cost,
        selling_price=selling,
        min_quantity=data["min_quantity"],
        max_quantity=data["max_quantity"],
        delivery_time=delivery,
        is_active=True,
    )
    session.add(service)
    await session.commit()
    await session.refresh(service)

    await log_action(session, message.from_user.id, "SERVICE_CREATED", "service", service.id, service.name)

    profit = selling - cost
    await state.clear()
    await message.answer(
        f"✅ সার্ভিস তৈরি হয়েছে: {service.name}\n"
        f"Cost: {cost} | Selling: {selling} | Profit/unit: {profit}",
        reply_markup=admin_services_keyboard(),
    )


# ---------------------------------------------------------------------------
# 📋 সার্ভিস লিস্ট + Enable/Disable/Delete
# ---------------------------------------------------------------------------

@router.message(F.text == BTN_A_SVC_LIST)
async def list_services(message: Message, session: AsyncSession) -> None:
    services = (await session.scalars(select(Service).order_by(Service.sort_order, Service.name))).all()
    if not services:
        await message.answer("এখনো কোনো সার্ভিস তৈরি করা হয়নি।")
        return

    for s in services:
        status = "🟢 সক্রিয়" if s.is_active else "🔴 নিষ্ক্রিয়"
        profit = s.selling_price - s.cost_price
        text = (
            f"📦 {s.name}\n"
            f"Cost: {s.cost_price} | Selling: {s.selling_price} | Profit/unit: {profit}\n"
            f"Min-Max: {s.min_quantity}-{s.max_quantity}\n"
            f"স্ট্যাটাস: {status}"
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="🔴 নিষ্ক্রিয় করুন" if s.is_active else "🟢 সক্রিয় করুন",
                        callback_data=f"svc_toggle:{s.id}",
                    ),
                    InlineKeyboardButton(text="🗑️ Delete", callback_data=f"svc_delete:{s.id}"),
                ]
            ]
        )
        await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("svc_toggle:"))
async def toggle_service(callback: CallbackQuery, session: AsyncSession) -> None:
    service_id = int(callback.data.split(":", 1)[1])
    service = await session.get(Service, service_id)
    if not service:
        await callback.answer("সার্ভিস পাওয়া যায়নি।", show_alert=True)
        return
    service.is_active = not service.is_active
    await session.commit()
    await log_action(session, callback.from_user.id, "SERVICE_TOGGLED", "service", service.id)
    await callback.answer("স্ট্যাটাস আপডেট হয়েছে।")


@router.callback_query(F.data.startswith("svc_delete:"))
async def delete_service(callback: CallbackQuery, session: AsyncSession) -> None:
    service_id = int(callback.data.split(":", 1)[1])
    service = await session.get(Service, service_id)
    if not service:
        await callback.answer("সার্ভিস পাওয়া যায়নি।", show_alert=True)
        return

    from database.models import Order

    has_orders = await session.scalar(select(Order.id).where(Order.service_id == service_id).limit(1))
    if has_orders:
        # অর্ডার হিস্টোরি সংরক্ষণের জন্য মুছে না ফেলে নিষ্ক্রিয় করে দেওয়া হয়।
        service.is_active = False
        await session.commit()
        await callback.answer("এই সার্ভিসে অর্ডার আছে, তাই মুছে ফেলার বদলে নিষ্ক্রিয় করা হলো।", show_alert=True)
        return

    name = service.name
    await session.delete(service)
    await session.commit()
    await log_action(session, callback.from_user.id, "SERVICE_DELETED", "service", service_id, name)
    await callback.message.edit_text(f"🗑️ মুছে ফেলা হয়েছে: {name}")
    await callback.answer()
