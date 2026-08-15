from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import SupportTicket, TicketStatus, User
from keyboards.customer import (
    BTN_BACK,
    BTN_SUPPORT,
    BTN_TICKET_CREATE,
    BTN_TICKET_MY,
    main_menu_keyboard,
    support_menu_keyboard,
)

router = Router(name="support")


class CreateTicketStates(StatesGroup):
    waiting_message = State()


@router.message(F.text == BTN_SUPPORT)
async def open_support_menu(message: Message) -> None:
    await message.answer("🎫 সাপোর্ট", reply_markup=support_menu_keyboard())


@router.message(F.text == BTN_TICKET_CREATE)
async def start_ticket(message: Message, state: FSMContext) -> None:
    await state.set_state(CreateTicketStates.waiting_message)
    await message.answer("📝 আপনার সমস্যা লিখুন:")


@router.message(CreateTicketStates.waiting_message)
async def save_ticket(message: Message, state: FSMContext, session: AsyncSession) -> None:
    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if not user:
        await message.answer("অনুগ্রহ করে প্রথমে /start দিন।")
        return

    ticket = SupportTicket(user_id=user.id, message=message.text.strip())
    session.add(ticket)
    await session.commit()
    await session.refresh(ticket)

    await state.clear()
    await message.answer(f"✅ টিকেট তৈরি হয়েছে: {ticket.ticket_uid}\nআমরা শীঘ্রই উত্তর দেব।", reply_markup=support_menu_keyboard())

    for admin_id in settings.admin_ids:
        try:
            await message.bot.send_message(
                admin_id,
                f"🎫 নতুন সাপোর্ট টিকেট\n\n"
                f"Ticket: {ticket.ticket_uid}\n"
                f"User: {user.telegram_id} (@{user.username or '-'})\n"
                f"মেসেজ: {ticket.message}",
            )
        except Exception:  # noqa: BLE001
            pass


@router.message(F.text == BTN_TICKET_MY)
async def my_tickets(message: Message, session: AsyncSession) -> None:
    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if not user:
        await message.answer("অনুগ্রহ করে প্রথমে /start দিন।")
        return

    tickets = (
        await session.scalars(
            select(SupportTicket).where(SupportTicket.user_id == user.id).order_by(SupportTicket.created_at.desc()).limit(10)
        )
    ).all()

    if not tickets:
        await message.answer("আপনার কোনো টিকেট নেই।")
        return

    for t in tickets:
        text = (
            f"🎫 {t.ticket_uid}\n"
            f"স্ট্যাটাস: {t.status.value}\n"
            f"মেসেজ: {t.message}\n"
        )
        if t.admin_reply:
            text += f"\n💬 উত্তর: {t.admin_reply}"
        await message.answer(text)


@router.message(F.text == BTN_BACK)
async def support_back(message: Message) -> None:
    await message.answer("প্রধান মেনু।", reply_markup=main_menu_keyboard())
