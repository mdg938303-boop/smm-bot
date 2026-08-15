from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.models import Order, OrderStatus, User
from database.settings_repo import get_setting, is_maintenance_mode
from keyboards.customer import BTN_DASHBOARD, BTN_HELP, BTN_PROFILE, main_menu_keyboard

router = Router(name="start")


async def get_or_create_user(session: AsyncSession, message: Message) -> User:
    """Fetch the user by telegram_id, or create one on first contact.

    Handles an optional /start <referral_code> deep-link to record referrals.
    """
    tg = message.from_user
    user = await session.scalar(select(User).where(User.telegram_id == tg.id))
    if user:
        # Keep profile fields fresh (username/name can change on Telegram).
        user.username = tg.username
        user.first_name = tg.first_name
        user.last_name = tg.last_name
        await session.commit()
        return user

    user = User(
        telegram_id=tg.id,
        username=tg.username,
        first_name=tg.first_name,
        last_name=tg.last_name,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def _apply_referral_if_any(session: AsyncSession, new_user: User, payload: str | None) -> None:
    if not payload or new_user.referred_by is not None:
        return
    referrer = await session.scalar(select(User).where(User.referral_code == payload))
    if referrer and referrer.id != new_user.id:
        new_user.referred_by = referrer.id
        await session.commit()
        # Reward logic (referral_enabled / referral_reward) is handled once
        # the referee completes their qualifying action — see handlers/referral.py.


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, command: CommandObject) -> None:
    if await is_maintenance_mode(session) and message.from_user.id not in settings.admin_ids:
        await message.answer(
            "🔧 বট বর্তমানে রক্ষণাবেক্ষণের (Maintenance) কারণে বন্ধ আছে।\n"
            "অনুগ্রহ করে কিছুক্ষণ পরে আবার চেষ্টা করুন।"
        )
        return

    is_new = (await session.scalar(select(User).where(User.telegram_id == message.from_user.id))) is None
    user = await get_or_create_user(session, message)

    if is_new:
        await _apply_referral_if_any(session, user, command.args)

    bot_name = await get_setting(session, "bot_display_name") or settings.BOT_NAME
    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    text = (
        f"👋 স্বাগতম {bot_name}-এ!\n\n"
        f"💰 ব্যালেন্স: {user.balance:.2f} {currency}\n\n"
        "নিচের অপশন থেকে একটি বেছে নিন 👇"
    )
    await message.answer(text, reply_markup=main_menu_keyboard())


@router.message(F.text == BTN_HELP)
async def show_help(message: Message, session: AsyncSession) -> None:
    support_username = settings.SUPPORT_USERNAME
    lines = [
        "ℹ️ সহায়তা\n",
        "🛍️ সার্ভিসসমূহ — উপলব্ধ ক্যাটাগরি ও সার্ভিস দেখুন এবং অর্ডার করুন।",
        "💰 ওয়ালেট — ব্যালেন্স দেখুন ও ডিপোজিট করুন।",
        "📦 আমার অর্ডার — আপনার অর্ডারের অবস্থা দেখুন।",
        "🎫 সাপোর্ট — কোনো সমস্যায় টিকেট তৈরি করুন।",
    ]
    if support_username:
        lines.append(f"\nসরাসরি যোগাযোগ: @{support_username}")
    await message.answer("\n".join(lines))


@router.message(F.text == BTN_PROFILE)
async def show_profile(message: Message, session: AsyncSession) -> None:
    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if not user:
        await message.answer("অনুগ্রহ করে প্রথমে /start দিন।")
        return

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY
    order_count = await session.scalar(
        select(func.count(Order.id)).where(Order.user_id == user.id)
    )
    status_text = "🟢 সক্রিয়" if user.status.value == "ACTIVE" else "🔴 ব্লক করা হয়েছে"

    username_line = f"ইউজারনেম: @{user.username}\n" if user.username else "ইউজারনেম: -\n"
    text = (
        "👤 প্রোফাইল\n\n"
        f"নাম: {user.first_name or ''} {user.last_name or ''}\n"
        f"{username_line}"
    )
    text += (
        f"Telegram ID: {user.telegram_id}\n"
        f"ব্যালেন্স: {user.balance:.2f} {currency}\n"
        f"মোট অর্ডার: {order_count or 0}\n"
        f"অ্যাকাউন্ট স্ট্যাটাস: {status_text}\n"
        f"যোগদানের তারিখ: {user.created_at.strftime('%d-%m-%Y')}\n"
    )
    await message.answer(text)


@router.message(F.text == BTN_DASHBOARD)
async def show_dashboard(message: Message, session: AsyncSession) -> None:
    user = await session.scalar(select(User).where(User.telegram_id == message.from_user.id))
    if not user:
        await message.answer("অনুগ্রহ করে প্রথমে /start দিন।")
        return

    currency = await get_setting(session, "currency") or settings.DEFAULT_CURRENCY

    total_orders = await session.scalar(select(func.count(Order.id)).where(Order.user_id == user.id))
    completed = await session.scalar(
        select(func.count(Order.id)).where(Order.user_id == user.id, Order.status == OrderStatus.COMPLETED)
    )
    pending = await session.scalar(
        select(func.count(Order.id)).where(
            Order.user_id == user.id, Order.status.in_([OrderStatus.PENDING, OrderStatus.PROCESSING])
        )
    )

    text = (
        "📊 ড্যাশবোর্ড\n\n"
        f"👤 নাম: {user.first_name or ''}\n"
        f"🆔 Telegram ID: {user.telegram_id}\n\n"
        f"💰 বর্তমান ব্যালেন্স: {user.balance:.2f} {currency}\n"
        f"🛒 মোট অর্ডার: {total_orders or 0}\n"
        f"✅ সম্পন্ন অর্ডার: {completed or 0}\n"
        f"⏳ পেন্ডিং অর্ডার: {pending or 0}\n\n"
        f"📅 যোগদানের তারিখ: {user.created_at.strftime('%d-%m-%Y')}"
    )
    await message.answer(text)


