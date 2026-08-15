from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class AdminCategoryStates(StatesGroup):
    waiting_name = State()
    waiting_description = State()
    waiting_icon = State()
    waiting_sort_order = State()

    editing_field = State()  # which field is being edited
    editing_value = State()


class AdminServiceStates(StatesGroup):
    waiting_category = State()
    waiting_provider = State()
    waiting_api_service_id = State()
    waiting_name = State()
    waiting_description = State()
    waiting_requirements = State()
    waiting_cost_price = State()
    waiting_selling_price = State()
    waiting_min_qty = State()
    waiting_max_qty = State()
    waiting_delivery_time = State()


class OrderStates(StatesGroup):
    waiting_target = State()
    waiting_quantity = State()
    confirming = State()


class DepositStates(StatesGroup):
    waiting_amount = State()
    waiting_sender_number = State()
    waiting_transaction_id = State()
    confirming = State()
