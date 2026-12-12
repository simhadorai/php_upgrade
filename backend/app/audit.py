from sqlalchemy.orm import Session
from .models import AuditLog


def record_audit(db: Session, action: str, subject_type: str, subject_id: int | str, *, project_id: int | None = None, details: dict | None = None, actor: str = "local-user") -> None:
    """Record metadata only. Never pass credentials, source content, or findings evidence."""
    db.add(AuditLog(action=action, subject_type=subject_type, subject_id=str(subject_id), project_id=project_id, actor=actor, details=details or {}))
