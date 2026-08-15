from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AuditLog


async def log_action(
    session: AsyncSession,
    actor_telegram_id: int,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    details: str | None = None,
) -> None:
    session.add(
        AuditLog(
            actor_telegram_id=actor_telegram_id,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            details=details,
        )
    )
    await session.commit()
