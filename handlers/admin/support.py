from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import SupportTicket, TicketStatus, User
from keyboards.admin import BTN_A_SUPPORT
from utils.audit import log_action
from utils.filters import IsAdmin

router = Router(name="admin_support")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class ReplyTicketStates(StatesGroup):
    waiting_reply = State()


@router.message(F.text == BTN_A_SUPPORT)
async def list_open_tickets(message: Message, session: AsyncSession) -> None:
    tickets = (
        await session.scalars(
            select(SupportTicket)
            .where(SupportTicket.status != TicketStatus.CLOSED)
            .order_by(SupportTicket.created_at.desc())
            .limit(20)
        )
    ).all()

    if not tickets:
        await message.answer("🎫 কোনো খোলা টিকেট নেই।")
        return

    for t in tickets:
        user = await session.get(User, t.user_id)
        text = (
            f"🎫 {t.ticket_uid}\n"
            f"User: {user.telegram_id if user else '-'} (@{user.username if user else '-'})\n"
            f"মেসেজ: {t.message}\n"
            f"স্ট্যাটাস: {t.status.value}"
        )
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="💬 Reply", callback_data=f"ticket_reply:{t.id}"),
                    InlineKeyboardButton(text="✅ Close", callback_data=f"ticket_close:{t.id}"),
                ]
            ]
        )
        await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("ticket_reply:"))
async def start_reply(callback: CallbackQuery, state: FSMContext) -> None:
    ticket_id = int(callback.data.split(":", 1)[1])
    await state.set_state(ReplyTicketStates.waiting_reply)
    await state.update_data(ticket_id=ticket_id)
    await callback.message.answer("💬 উত্তর লিখুন:")
    await callback.answer()


@router.message(ReplyTicketStates.waiting_reply)
async def save_reply(message: Message, state: FSMContext, session: AsyncSession) -> None:
    data = await state.get_data()
    ticket = await session.get(SupportTicket, data["ticket_id"])
    if not ticket:
        await state.clear()
        await message.answer("টিকেট পাওয়া যায়নি।")
        return

    ticket.admin_reply = message.text.strip()
    ticket.status = TicketStatus.ANSWERED
    await session.commit()

    await log_action(session, message.from_user.id, "TICKET_REPLIED", "ticket", ticket.id)

    user = await session.get(User, ticket.user_id)
    await state.clear()
    await message.answer("✅ উত্তর পাঠানো হয়েছে।")

    if user:
        try:
            await message.bot.send_message(
                user.telegram_id,
                f"💬 আপনার টিকেট {ticket.ticket_uid}-এর উত্তর:\n\n{ticket.admin_reply}",
            )
        except Exception:  # noqa: BLE001
            pass


@router.callback_query(F.data.startswith("ticket_close:"))
async def close_ticket(callback: CallbackQuery, session: AsyncSession) -> None:
    ticket_id = int(callback.data.split(":", 1)[1])
    ticket = await session.get(SupportTicket, ticket_id)
    if not ticket:
        await callback.answer("টিকেট পাওয়া যায়নি।", show_alert=True)
        return

    ticket.status = TicketStatus.CLOSED
    await session.commit()
    await log_action(session, callback.from_user.id, "TICKET_CLOSED", "ticket", ticket.id)
    await callback.answer("টিকেট বন্ধ করা হয়েছে।")
    await callback.message.edit_text(callback.message.text + "\n\n✅ Closed")
