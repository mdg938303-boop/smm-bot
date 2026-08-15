from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Setting

# Defaults used only when the admin hasn't configured a value yet.
# These are NOT business data (no prices/services) — just bot behaviour.
_DEFAULTS: dict[str, str] = {
    "bot_display_name": "SMM Panel Bot",
    "currency": "BDT",
    "maintenance_mode": "off",
    "min_deposit": "50",
    "max_deposit": "50000",
    "bkash_number": "",
    "nagad_number": "",
    "bkash_instructions": "",
    "nagad_instructions": "",
    "referral_reward": "0",
    "referral_enabled": "off",
    "bonus_amount": "0",
    "bonus_cooldown_hours": "24",
    "bonus_enabled": "off",
}


async def get_setting(session: AsyncSession, key: str) -> str:
    row = await session.scalar(select(Setting).where(Setting.key == key))
    if row is not None:
        return row.value
    return _DEFAULTS.get(key, "")


async def set_setting(session: AsyncSession, key: str, value: str) -> None:
    row = await session.scalar(select(Setting).where(Setting.key == key))
    if row is None:
        session.add(Setting(key=key, value=value))
    else:
        row.value = value
    await session.commit()


async def is_maintenance_mode(session: AsyncSession) -> bool:
    return (await get_setting(session, "maintenance_mode")) == "on"
