from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from keyboards.admin import BTN_A_BACK, admin_main_keyboard
from utils.filters import IsAdmin

router = Router(name="admin_menu")
router.message.filter(IsAdmin())  # প্রতিটি handler এই router-এ শুধু admin-দের জন্য


@router.message(Command("admin"))
async def open_admin_panel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("🛠️ এডমিন প্যানেলে স্বাগতম।", reply_markup=admin_main_keyboard())


@router.message(F.text == BTN_A_BACK)
async def back_to_admin_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("🛠️ এডমিন মেনু।", reply_markup=admin_main_keyboard())
