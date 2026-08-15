from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from database.settings_repo import get_setting, set_setting
from keyboards.admin import BTN_A_SETTINGS
from utils.audit import log_action
from utils.filters import IsAdmin

router = Router(name="admin_settings")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class EditSettingStates(StatesGroup):
    waiting_value = State()


# key -> (লেবেল, hint)
EDITABLE_SETTINGS: dict[str, str] = {
    "bot_display_name": "বটের নাম",
    "currency": "কারেন্সি (যেমন BDT)",
    "min_deposit": "সর্বনিম্ন ডিপোজিট",
    "max_deposit": "সর্বোচ্চ ডিপোজিট",
    "bkash_number": "বিকাশ নাম্বার",
    "bkash_instructions": "বিকাশ নির্দেশনা",
    "nagad_number": "নগদ নাম্বার",
    "nagad_instructions": "নগদ নির্দেশনা",
    "referral_reward": "রেফারেল পুরস্কার (পরিমাণ)",
    "bonus_amount": "বোনাসের পরিমাণ",
    "bonus_cooldown_hours": "বোনাস কুলডাউন (ঘণ্টা)",
}

# on/off ধরনের টগল সেটিংস, আলাদাভাবে হ্যান্ডেল হয়
TOGGLE_SETTINGS: dict[str, str] = {
    "maintenance_mode": "🔧 Maintenance Mode",
    "referral_enabled": "👥 Referral System",
    "bonus_enabled": "🎁 Bonus System",
}


@router.message(F.text == BTN_A_SETTINGS)
async def show_settings(message: Message, session: AsyncSession) -> None:
    rows = []
    for key, label in EDITABLE_SETTINGS.items():
        value = await get_setting(session, key)
        rows.append([InlineKeyboardButton(text=f"{label}: {value or '-'}", callback_data=f"setedit:{key}")])
    for key, label in TOGGLE_SETTINGS.items():
        value = await get_setting(session, key)
        status = "🟢 ON" if value == "on" else "🔴 OFF"
        rows.append([InlineKeyboardButton(text=f"{label}: {status}", callback_data=f"settoggle:{key}")])

    await message.answer("⚙️ সেটিংস — এডিট করতে একটি অপশনে ট্যাপ করুন:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(F.data.startswith("settoggle:"))
async def toggle_setting(callback: CallbackQuery, session: AsyncSession) -> None:
    key = callback.data.split(":", 1)[1]
    current = await get_setting(session, key)
    new_value = "off" if current == "on" else "on"
    await set_setting(session, key, new_value)
    await log_action(session, callback.from_user.id, "SETTING_TOGGLED", "setting", None, f"{key}={new_value}")
    await callback.answer(f"{TOGGLE_SETTINGS.get(key, key)}: {'ON' if new_value == 'on' else 'OFF'}")
    await show_settings(callback.message, session)


@router.callback_query(F.data.startswith("setedit:"))
async def prompt_edit(callback: CallbackQuery, state: FSMContext) -> None:
    key = callback.data.split(":", 1)[1]
    await state.set_state(EditSettingStates.waiting_value)
    await state.update_data(setting_key=key)
    label = EDITABLE_SETTINGS.get(key, key)
    await callback.message.answer(f"'{label}'-এর নতুন মান লিখুন:")
    await callback.answer()


@router.message(EditSettingStates.waiting_value)
async def save_edit(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    key = data["setting_key"]
    value = message.text.strip()
    await set_setting(session, key, value)
    await log_action(session, message.from_user.id, "SETTING_UPDATED", "setting", None, f"{key}={value}")
    await state.clear()
    await message.answer(f"✅ আপডেট হয়েছে: {EDITABLE_SETTINGS.get(key, key)} = {value}")
