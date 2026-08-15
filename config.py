"""
Central configuration for the bot.
Everything sensitive (tokens, keys, DB URL) comes from environment
variables — NEVER hard-coded here and NEVER committed to git.
"""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    BOT_TOKEN: str
    ADMIN_IDS: str = ""
    DATABASE_URL: str
    BOT_NAME: str = "SMM Panel Bot"
    DEFAULT_CURRENCY: str = "BDT"
    DEFAULT_TIMEZONE: str = "Asia/Dhaka"
    SUPPORT_USERNAME: str = ""

    @property
    def admin_ids(self) -> set[int]:
        """Parse the comma-separated ADMIN_IDS string into a set of ints.

        This is the ONLY source of truth for who is an admin. Admin status
        is never derived from anything the Telegram client sends.
        """
        ids: set[int] = set()
        for part in self.ADMIN_IDS.split(","):
            part = part.strip()
            if part.isdigit():
                ids.add(int(part))
        return ids


settings = Settings()


def is_admin(telegram_id: int) -> bool:
    """Server-side authority check — never trust a client-supplied admin flag."""
    return telegram_id in settings.admin_ids
