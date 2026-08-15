from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_A_DASHBOARD = "📊 ড্যাশবোর্ড"
BTN_A_CATEGORIES = "📂 ক্যাটাগরি"
BTN_A_SERVICES = "🛍️ সার্ভিস"
BTN_A_API = "🔌 API প্রোভাইডার"
BTN_A_ORDERS = "📦 অর্ডার"
BTN_A_DEPOSITS = "💳 ডিপোজিট"
BTN_A_USERS = "👥 ইউজার"
BTN_A_FINANCE = "💰 ফাইন্যান্স"
BTN_A_BONUSES = "🎁 বোনাস"
BTN_A_REFERRALS = "👥 রেফারেল"
BTN_A_SUPPORT = "🎫 সাপোর্ট"
BTN_A_BROADCAST = "📢 ব্রডকাস্ট"
BTN_A_SETTINGS = "⚙️ সেটিংস"
BTN_A_LOGS = "📜 লগ"

BTN_A_BACK = "🔙 এডমিন মেনু"

# Categories সাব-মেনু
BTN_A_CAT_ADD = "➕ ক্যাটাগরি যোগ করুন"
BTN_A_CAT_LIST = "📋 ক্যাটাগরি লিস্ট"

# Services সাব-মেনু
BTN_A_SVC_ADD = "➕ সার্ভিস যোগ করুন"
BTN_A_SVC_LIST = "📋 সকল সার্ভিস"

# API সাব-মেনু
BTN_A_API_ADD = "➕ প্রোভাইডার যোগ করুন"
BTN_A_API_LIST = "📋 প্রোভাইডার লিস্ট"
BTN_A_API_TEST = "🧪 কানেকশন টেস্ট"

# Deposits সাব-মেনু
BTN_A_DEP_PENDING = "⏳ পেন্ডিং"
BTN_A_DEP_APPROVED = "✅ Approved"
BTN_A_DEP_REJECTED = "❌ Rejected"
BTN_A_DEP_HISTORY = "📜 হিস্টোরি"


def admin_main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_A_DASHBOARD)],
            [KeyboardButton(text=BTN_A_CATEGORIES), KeyboardButton(text=BTN_A_SERVICES)],
            [KeyboardButton(text=BTN_A_API), KeyboardButton(text=BTN_A_ORDERS)],
            [KeyboardButton(text=BTN_A_DEPOSITS), KeyboardButton(text=BTN_A_USERS)],
            [KeyboardButton(text=BTN_A_FINANCE), KeyboardButton(text=BTN_A_BONUSES)],
            [KeyboardButton(text=BTN_A_REFERRALS), KeyboardButton(text=BTN_A_SUPPORT)],
            [KeyboardButton(text=BTN_A_BROADCAST), KeyboardButton(text=BTN_A_SETTINGS)],
            [KeyboardButton(text=BTN_A_LOGS)],
        ],
        resize_keyboard=True,
    )


def admin_categories_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_A_CAT_ADD)],
            [KeyboardButton(text=BTN_A_CAT_LIST)],
            [KeyboardButton(text=BTN_A_BACK)],
        ],
        resize_keyboard=True,
    )


def admin_services_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_A_SVC_ADD)],
            [KeyboardButton(text=BTN_A_SVC_LIST)],
            [KeyboardButton(text=BTN_A_BACK)],
        ],
        resize_keyboard=True,
    )


def admin_api_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_A_API_ADD)],
            [KeyboardButton(text=BTN_A_API_LIST)],
            [KeyboardButton(text=BTN_A_API_TEST)],
            [KeyboardButton(text=BTN_A_BACK)],
        ],
        resize_keyboard=True,
    )


def admin_deposits_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_A_DEP_PENDING)],
            [KeyboardButton(text=BTN_A_DEP_APPROVED), KeyboardButton(text=BTN_A_DEP_REJECTED)],
            [KeyboardButton(text=BTN_A_DEP_HISTORY)],
            [KeyboardButton(text=BTN_A_BACK)],
        ],
        resize_keyboard=True,
    )


def admin_back_only_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=BTN_A_BACK)]], resize_keyboard=True)
