from __future__ import annotations

import asyncio

from aiogram import F, Router
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import User
from keyboards.admin import BTN_A_BROADCAST
from keyboards.inline import confirm_cancel_keyboard
from utils.audit import log_action
from utils.filters import IsAdmin

router = Router(name="admin_broadcast")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

BATCH_SIZE = 25
BATCH_DELAY_SECONDS = 1.0  # Telegram rate limit safety margin


class BroadcastStates(StatesGroup):
    waiting_text = State()
    confirming = State()


@router.message(F.text == BTN_A_BROADCAST)
async def start_broadcast(message: Message, state: FSMContext) -> None:
    await state.set_state(BroadcastStates.waiting_text)
    await message.answer("📢 ব্রডকাস্ট মেসেজ লিখুন:")


@router.message(BroadcastStates.waiting_text)
async def preview_broadcast(message: Message, state: FSMContext, session: AsyncSession) -> None:
    await state.update_data(text=message.text)
    await state.set_state(BroadcastStates.confirming)

    total_users = await session.scalar(select(User.id))
    from sqlalchemy import func

    count = await session.scalar(select(func.count(User.id)))

    await message.answer(
        f"নিচের মেসেজটি {count} জন ইউজারকে পাঠানো হবে:\n\n---\n{message.text}\n---",
        reply_markup=confirm_cancel_keyboard("broadcast_confirm", "broadcast_cancel"),
    )


@router.callback_query(BroadcastStates.confirming, F.data == "broadcast_confirm")
async def send_broadcast(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    text = data["text"]
    await state.clear()

    await callback.message.edit_text("📤 ব্রডকাস্ট পাঠানো শুরু হয়েছে...")
    await callback.answer()

    user_ids = (await session.scalars(select(User.telegram_id))).all()
    sent, failed = 0, 0

    for i in range(0, len(user_ids), BATCH_SIZE):
        batch = user_ids[i : i + BATCH_SIZE]
        for tg_id in batch:
            try:
                await callback.bot.send_message(tg_id, text)
                sent += 1
            except TelegramRetryAfter as exc:
                await asyncio.sleep(exc.retry_after)
                try:
                    await callback.bot.send_message(tg_id, text)
                    sent += 1
                except Exception:  # noqa: BLE001
                    failed += 1
            except TelegramForbiddenError:
                failed += 1  # user blocked the bot
            except Exception:  # noqa: BLE001
                failed += 1
        await asyncio.sleep(BATCH_DELAY_SECONDS)

    await log_action(session, callback.from_user.id, "BROADCAST_SENT", details=f"sent={sent}, failed={failed}")
    await callback.message.answer(f"✅ ব্রডকাস্ট সম্পন্ন।\nসফল: {sent} | ব্যর্থ: {failed}")


@router.callback_query(F.data == "broadcast_cancel")
async def cancel_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("❌ ব্রডকাস্ট বাতিল করা হয়েছে।")
    await callback.answer()
