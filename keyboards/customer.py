"""
সব কাস্টমার-ফেসিং Reply Keyboard এখানে।
বাটনের টেক্সট নিজেই একটা "কমান্ড আইডি" হিসেবে কাজ করে — handler গুলো
এই একই টেক্সট ম্যাচ করে রুট করে (F.text == "...")।
"""
from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

# ---------------------------------------------------------------------------
# মূল মেনু বাটন লেবেল (একটা জায়গায় রাখা হলো যাতে handler আর keyboard sync থাকে)
# ---------------------------------------------------------------------------
BTN_SERVICES = "🛍️ সার্ভিসসমূহ"
BTN_MY_ORDERS = "📦 আমার অর্ডার"
BTN_WALLET = "💰 ওয়ালেট"
BTN_DASHBOARD = "📊 ড্যাশবোর্ড"

BTN_BONUS = "🎁 বোনাস"
BTN_REFER = "👥 রেফার করে আয় করুন"
BTN_HISTORY = "📜 লেনদেনের ইতিহাস"
BTN_SUPPORT = "🎫 সাপোর্ট"

BTN_PROFILE = "👤 প্রোফাইল"
BTN_HELP = "ℹ️ সহায়তা"

BTN_BACK = "🔙 ফিরে যান"

# Wallet সাব-মেনু
BTN_DEPOSIT = "💳 ডিপোজিট করুন"
BTN_TRANSACTIONS = "📜 লেনদেনসমূহ"
BTN_BKASH = "💚 বিকাশ (bKash)"
BTN_NAGAD = "🟠 নগদ (Nagad)"

# My Orders সাব-মেনু
BTN_ORDERS_ALL = "📋 সকল অর্ডার"
BTN_ORDERS_PENDING = "⏳ পেন্ডিং"
BTN_ORDERS_PROCESSING = "⚙️ প্রসেসিং"
BTN_ORDERS_COMPLETED = "✅ সম্পন্ন"
BTN_ORDERS_CANCELLED = "❌ বাতিল"

# Support সাব-মেনু
BTN_TICKET_CREATE = "📝 নতুন টিকেট"
BTN_TICKET_MY = "📋 আমার টিকেটসমূহ"


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_SERVICES), KeyboardButton(text=BTN_MY_ORDERS)],
            [KeyboardButton(text=BTN_WALLET), KeyboardButton(text=BTN_DASHBOARD)],
            [KeyboardButton(text=BTN_BONUS), KeyboardButton(text=BTN_REFER)],
            [KeyboardButton(text=BTN_HISTORY), KeyboardButton(text=BTN_SUPPORT)],
            [KeyboardButton(text=BTN_PROFILE), KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
    )


def wallet_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_DEPOSIT)],
            [KeyboardButton(text=BTN_TRANSACTIONS)],
            [KeyboardButton(text=BTN_BACK)],
        ],
        resize_keyboard=True,
    )


def deposit_method_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_BKASH), KeyboardButton(text=BTN_NAGAD)],
            [KeyboardButton(text=BTN_BACK)],
        ],
        resize_keyboard=True,
    )


def my_orders_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_ORDERS_ALL)],
            [KeyboardButton(text=BTN_ORDERS_PENDING), KeyboardButton(text=BTN_ORDERS_PROCESSING)],
            [KeyboardButton(text=BTN_ORDERS_COMPLETED), KeyboardButton(text=BTN_ORDERS_CANCELLED)],
            [KeyboardButton(text=BTN_BACK)],
        ],
        resize_keyboard=True,
    )


def support_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_TICKET_CREATE)],
            [KeyboardButton(text=BTN_TICKET_MY)],
            [KeyboardButton(text=BTN_BACK)],
        ],
        resize_keyboard=True,
    )


def back_only_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=BTN_BACK)]], resize_keyboard=True)
