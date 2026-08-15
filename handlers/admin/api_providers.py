from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import ApiProvider
from keyboards.admin import (
    BTN_A_API,
    BTN_A_API_ADD,
    BTN_A_API_LIST,
    BTN_A_API_TEST,
    admin_api_keyboard,
)
from services.api_client import ApiClientError, SmmApiClient
from utils.audit import log_action
from utils.filters import IsAdmin

router = Router(name="admin_api_providers")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class AddProviderStates(StatesGroup):
    waiting_name = State()
    waiting_base_url = State()
    waiting_api_key = State()
    waiting_api_secret = State()
    waiting_currency = State()


class TestProviderStates(StatesGroup):
    waiting_choice = State()


def _mask(value: str) -> str:
    if not value:
        return "-"
    return "•" * max(len(value) - 4, 4) + value[-4:]


@router.message(F.text == BTN_A_API)
async def open_api_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("🔌 API প্রোভাইডার ম্যানেজমেন্ট", reply_markup=admin_api_keyboard())


# ---------------------------------------------------------------------------
# ➕ Provider যোগ করা
# ---------------------------------------------------------------------------

@router.message(F.text == BTN_A_API_ADD)
async def start_add_provider(message: Message, state: FSMContext) -> None:
    await state.set_state(AddProviderStates.waiting_name)
    await message.answer("প্রোভাইডারের নাম লিখুন:")


@router.message(AddProviderStates.waiting_name)
async def add_provider_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())
    await state.set_state(AddProviderStates.waiting_base_url)
    await message.answer("API Base URL লিখুন (যেমন https://provider.com/api/v2):")


@router.message(AddProviderStates.waiting_base_url)
async def add_provider_url(message: Message, state: FSMContext) -> None:
    url = message.text.strip()
    if not url.startswith("http"):
        await message.answer("দয়া করে একটি বৈধ URL দিন (http/https দিয়ে শুরু)।")
        return
    await state.update_data(base_url=url)
    await state.set_state(AddProviderStates.waiting_api_key)
    await message.answer("API Key লিখুন:")


@router.message(AddProviderStates.waiting_api_key)
async def add_provider_key(message: Message, state: FSMContext) -> None:
    await state.update_data(api_key=message.text.strip())
    # নিরাপত্তার জন্য key যেই মেসেজে পাঠানো হয়েছে সেটা সাথে সাথে ডিলিট করার
    # চেষ্টা করা হয় (চ্যাট হিস্টোরিতে key যেন না থেকে যায়)।
    try:
        await message.delete()
    except Exception:  # noqa: BLE001
        pass
    await state.set_state(AddProviderStates.waiting_api_secret)
    await message.answer("API Secret লিখুন (না থাকলে '-' পাঠান):")


@router.message(AddProviderStates.waiting_api_secret)
async def add_provider_secret(message: Message, state: FSMContext) -> None:
    secret = None if message.text.strip() == "-" else message.text.strip()
    try:
        await message.delete()
    except Exception:  # noqa: BLE001
        pass
    await state.update_data(api_secret=secret)
    await state.set_state(AddProviderStates.waiting_currency)
    await message.answer("Currency কোড লিখুন (যেমন USD, BDT):")


@router.message(AddProviderStates.waiting_currency)
async def add_provider_currency(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    provider = ApiProvider(
        name=data["name"],
        base_url=data["base_url"],
        api_key=data["api_key"],
        api_secret=data.get("api_secret"),
        currency=message.text.strip().upper() or "USD",
        is_active=True,
    )
    session.add(provider)
    await session.commit()
    await session.refresh(provider)

    await log_action(session, message.from_user.id, "API_PROVIDER_CREATED", "api_provider", provider.id, provider.name)

    await state.clear()
    await message.answer(f"✅ প্রোভাইডার যোগ হয়েছে: {provider.name}", reply_markup=admin_api_keyboard())


# ---------------------------------------------------------------------------
# 📋 Provider লিস্ট
# ---------------------------------------------------------------------------

@router.message(F.text == BTN_A_API_LIST)
async def list_providers(message: Message, session: AsyncSession) -> None:
    providers = (await session.scalars(select(ApiProvider).order_by(ApiProvider.name))).all()
    if not providers:
        await message.answer("এখনো কোনো API প্রোভাইডার যোগ করা হয়নি।")
        return

    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    for p in providers:
        status = "🟢 সক্রিয়" if p.is_active else "🔴 নিষ্ক্রিয়"
        text = (
            f"🔌 {p.name}\n"
            f"Base URL: {p.base_url}\n"
            f"API Key: {_mask(p.api_key)}\n"
            f"Currency: {p.currency}\n"
            f"স্ট্যাটাস: {status}"
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="🔴 নিষ্ক্রিয় করুন" if p.is_active else "🟢 সক্রিয় করুন",
                        callback_data=f"prov_toggle:{p.id}",
                    ),
                    InlineKeyboardButton(text="🗑️ Delete", callback_data=f"prov_delete:{p.id}"),
                ],
                [InlineKeyboardButton(text="🧪 Test Connection", callback_data=f"prov_test:{p.id}")],
            ]
        )
        await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("prov_toggle:"))
async def toggle_provider(callback: CallbackQuery, session: AsyncSession) -> None:
    provider_id = int(callback.data.split(":", 1)[1])
    provider = await session.get(ApiProvider, provider_id)
    if not provider:
        await callback.answer("প্রোভাইডার পাওয়া যায়নি।", show_alert=True)
        return
    provider.is_active = not provider.is_active
    await session.commit()
    await log_action(session, callback.from_user.id, "API_PROVIDER_TOGGLED", "api_provider", provider.id)
    await callback.answer("স্ট্যাটাস আপডেট হয়েছে।")


@router.callback_query(F.data.startswith("prov_delete:"))
async def delete_provider(callback: CallbackQuery, session: AsyncSession) -> None:
    provider_id = int(callback.data.split(":", 1)[1])
    provider = await session.get(ApiProvider, provider_id)
    if not provider:
        await callback.answer("প্রোভাইডার পাওয়া যায়নি।", show_alert=True)
        return

    from database.models import Service

    linked = await session.scalar(select(Service.id).where(Service.api_provider_id == provider_id).limit(1))
    if linked:
        await callback.answer("এই প্রোভাইডারের সাথে সার্ভিস যুক্ত আছে। আগে সেগুলো আনম্যাপ/মুছুন।", show_alert=True)
        return

    name = provider.name
    await session.delete(provider)
    await session.commit()
    await log_action(session, callback.from_user.id, "API_PROVIDER_DELETED", "api_provider", provider_id, name)
    await callback.message.edit_text(f"🗑️ মুছে ফেলা হয়েছে: {name}")
    await callback.answer()


@router.callback_query(F.data.startswith("prov_test:"))
async def test_provider(callback: CallbackQuery, session: AsyncSession) -> None:
    provider_id = int(callback.data.split(":", 1)[1])
    provider = await session.get(ApiProvider, provider_id)
    if not provider:
        await callback.answer("প্রোভাইডার পাওয়া যায়নি।", show_alert=True)
        return

    await callback.answer("টেস্ট করা হচ্ছে...")
    client = SmmApiClient(provider.base_url, provider.api_key, provider.api_secret)
    try:
        result = await client.get_balance()
        await callback.message.answer(f"✅ কানেকশন সফল।\nResponse: {result}")
    except ApiClientError as exc:
        await callback.message.answer(f"❌ কানেকশন ব্যর্থ: {exc}")


@router.message(F.text == BTN_A_API_TEST)
async def test_provider_menu(message: Message, session: AsyncSession) -> None:
    providers = (await session.scalars(select(ApiProvider))).all()
    if not providers:
        await message.answer("কোনো প্রোভাইডার নেই। আগে একটি যোগ করুন।")
        return
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=p.name, callback_data=f"prov_test:{p.id}")] for p in providers]
    )
    await message.answer("কোন প্রোভাইডার টেস্ট করতে চান?", reply_markup=kb)
