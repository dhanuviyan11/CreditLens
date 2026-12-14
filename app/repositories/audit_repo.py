"""Audit event repository."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.db.models.audit_event import AuditEvent


def record_audit_event(
    db: Session,
    *,
    entity_type: str,
    entity_id: uuid.UUID,
    action: str,
    actor: str = "system",
    before_state: dict[str, Any] | None = None,
    after_state: dict[str, Any] | None = None,
) -> AuditEvent:
    """Add an immutable audit event to the current transaction."""
    event = AuditEvent(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor=actor,
        before_state=before_state,
        after_state=after_state,
    )
    db.add(event)
    return event
