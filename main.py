from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import settings
from database.engine import async_session, init_db
from handlers import bonus, history, my_orders, order, referral, services, start, support, wallet
from handlers.admin import api_providers as admin_api_providers
from handlers.admin import bonuses_admin as admin_bonuses
from handlers.admin import broadcast as admin_broadcast
from handlers.admin import categories as admin_categories
from handlers.admin import dashboard as admin_dashboard
from handlers.admin import deposits as admin_deposits
from handlers.admin import finance as admin_finance
from handlers.admin import logs as admin_logs
from handlers.admin import menu as admin_menu
from handlers.admin import orders as admin_orders
from handlers.admin import referrals_admin as admin_referrals
from handlers.admin import services as admin_services
from handlers.admin import settings as admin_settings
from handlers.admin import support as admin_support
from handlers.admin import users as admin_users
from middlewares.block_check import BlockCheckMiddleware
from middlewares.db_session import DbSessionMiddleware
from middlewares.maintenance import MaintenanceMiddleware
from services.order_sync import sync_all_processing_orders

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

ORDER_SYNC_INTERVAL_SECONDS = 120


async def main() -> None:
    await init_db()

    bot = Bot(token=settings.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())

    # মিডলওয়্যার অর্ডার গুরুত্বপূর্ণ: session সবার আগে দরকার, তারপর
    # maintenance/block-check যেগুলো session ব্যবহার করে।
    dp.update.middleware(DbSessionMiddleware(async_session))
    dp.message.middleware(MaintenanceMiddleware())
    dp.message.middleware(BlockCheckMiddleware())

    # -------------------------------------------------------------------
    # Admin routers আগে include করা হয়েছে যাতে admin-only Reply Keyboard
    # লেবেলগুলো (যেমন "🔙 এডমিন মেনু") কাস্টমার handler-এ চলে না যায়।
    # -------------------------------------------------------------------
    dp.include_router(admin_menu.router)
    dp.include_router(admin_categories.router)
    dp.include_router(admin_services.router)
    dp.include_router(admin_api_providers.router)
    dp.include_router(admin_orders.router)
    dp.include_router(admin_deposits.router)
    dp.include_router(admin_users.router)
    dp.include_router(admin_finance.router)
    dp.include_router(admin_bonuses.router)
    dp.include_router(admin_referrals.router)
    dp.include_router(admin_support.router)
    dp.include_router(admin_broadcast.router)
    dp.include_router(admin_settings.router)
    dp.include_router(admin_logs.router)
    dp.include_router(admin_dashboard.router)

    # -------------------------------------------------------------------
    # Customer routers
    # -------------------------------------------------------------------
    dp.include_router(start.router)
    dp.include_router(services.router)
    dp.include_router(order.router)
    dp.include_router(my_orders.router)
    dp.include_router(wallet.router)
    dp.include_router(history.router)
    dp.include_router(referral.router)
    dp.include_router(bonus.router)
    dp.include_router(support.router)

    # -------------------------------------------------------------------
    # Background job: periodic order status sync (spec section 11)
    # -------------------------------------------------------------------
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        sync_all_processing_orders,
        "interval",
        seconds=ORDER_SYNC_INTERVAL_SECONDS,
        args=[bot, async_session],
        id="order_status_sync",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()

    logger.info("বট চালু হচ্ছে...")
    await bot.delete_webhook(drop_pending_updates=True)
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    asyncio.run(main())
