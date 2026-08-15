"""
Inline Keyboard শুধু সেখানেই ব্যবহার করা হয়েছে যেখানে সত্যিই দরকার:
Confirm/Cancel, Buy Now, Approve/Reject, নির্দিষ্ট আইটেম সিলেকশন, Pagination।
মূল নেভিগেশন সবসময় Reply Keyboard-এ থাকবে (keyboards/customer.py দ্রষ্টব্য)।
"""
from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from database.models import Category, Service


def categories_keyboard(categories: list[Category]) -> InlineKeyboardMarkup:
    rows = []
    for c in categories:
        label = f"{c.icon or '📁'} {c.name}"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"cat:{c.id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def services_keyboard(services: list[Service]) -> InlineKeyboardMarkup:
    rows = []
    for s in services:
        rows.append([InlineKeyboardButton(text=s.name, callback_data=f"svc:{s.id}")])
    rows.append([InlineKeyboardButton(text="🔙 ক্যাটাগরিতে ফিরুন", callback_data="cat_back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_detail_keyboard(service_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🛒 অর্ডার করুন", callback_data=f"order_start:{service_id}")],
            [InlineKeyboardButton(text="🔙 সার্ভিস লিস্টে ফিরুন", callback_data="svc_back")],
        ]
    )


def order_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ অর্ডার নিশ্চিত করুন", callback_data="order_confirm"),
                InlineKeyboardButton(text="❌ বাতিল", callback_data="order_cancel"),
            ]
        ]
    )


def deposit_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ ডিপোজিট সাবমিট করুন", callback_data="deposit_submit"),
                InlineKeyboardButton(text="❌ বাতিল", callback_data="deposit_cancel"),
            ]
        ]
    )


def admin_deposit_review_keyboard(deposit_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Approve", callback_data=f"dep_approve:{deposit_id}"),
                InlineKeyboardButton(text="❌ Reject", callback_data=f"dep_reject:{deposit_id}"),
            ]
        ]
    )


def admin_category_row_keyboard(category_id: int, is_active: bool) -> InlineKeyboardMarkup:
    toggle_text = "🔴 নিষ্ক্রিয় করুন" if is_active else "🟢 সক্রিয় করুন"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✏️ Edit", callback_data=f"cat_edit:{category_id}"),
                InlineKeyboardButton(text=toggle_text, callback_data=f"cat_toggle:{category_id}"),
            ],
            [InlineKeyboardButton(text="🗑️ Delete", callback_data=f"cat_delete:{category_id}")],
        ]
    )


def admin_order_actions_keyboard(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⚙️ Processing", callback_data=f"ord_processing:{order_id}"),
                InlineKeyboardButton(text="✅ Complete", callback_data=f"ord_complete:{order_id}"),
            ],
            [
                InlineKeyboardButton(text="❌ Cancel", callback_data=f"ord_cancel:{order_id}"),
                InlineKeyboardButton(text="↩️ Refund", callback_data=f"ord_refund:{order_id}"),
            ],
        ]
    )


def confirm_cancel_keyboard(confirm_cb: str, cancel_cb: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ নিশ্চিত করুন", callback_data=confirm_cb),
                InlineKeyboardButton(text="❌ বাতিল", callback_data=cancel_cb),
            ]
        ]
    )
