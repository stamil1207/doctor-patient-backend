from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, event
from sqlalchemy.orm import Mapped, Session, mapped_column


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuditMixin:
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=_utcnow,
        onupdate=_utcnow,
        nullable=True,
    )
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    updated_by: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)


def _apply_audit_metadata(session: Session, *_: object) -> None:
    current_user_id = session.info.get("current_user_id")
    if current_user_id is None:
        return

    for obj in session.new:
        if isinstance(obj, AuditMixin):
            if obj.created_by is None:
                obj.created_by = current_user_id
            obj.updated_by = current_user_id

    for obj in session.dirty:
        if isinstance(obj, AuditMixin) and session.is_modified(obj, include_collections=False):
            obj.updated_by = current_user_id


def register_audit_listeners(session_cls: type[Session]) -> None:
    event.listen(session_cls, "before_flush", _apply_audit_metadata)
