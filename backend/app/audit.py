from fastapi import Header
from sqlalchemy.orm import Session

from app.models import AuditLog


def current_actor(x_user: str | None = Header(default=None)) -> str | None:
    """Тимчасова заглушка автентифікації: ім'я користувача з заголовка X-User.

    Буде замінено на перевірку токена Microsoft Entra ID (OIDC).
    """
    return x_user


def record(
    db: Session, actor: str | None, entity_type: str, entity_id: int, action: str, changes: dict
) -> None:
    db.add(
        AuditLog(
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            changes=changes,
        )
    )
