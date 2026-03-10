"""
Logging Module
Structured logging and audit trail management.
"""

import logging
import sys
import json
from pathlib import Path
from datetime import datetime

from app.core.config import settings


def setup_logging() -> logging.Logger:
    """
    Configure application logging.
    Creates both file and console handlers.
    """
    # Create logs directory if needed
    log_path = Path(settings.LOG_FILE)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Create logger
    logger = logging.getLogger("aura_desk")
    logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper()))
    
    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # File handler
    file_handler = logging.FileHandler(settings.LOG_FILE, encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)
    console_handler.setFormatter(formatter)
    
    # Add handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


# Initialize logger
logger = setup_logging()


def log_audit(
    action: str,
    actor_type: str,
    resource_type: str,
    resource_id: str = None,
    details: str = None,
    actor_id: int = None
) -> None:
    """
    Log an audit event to both the file logger and the audit_logs DB table.
    
    Args:
        action: The action performed
        actor_type: Type of actor (USER, SYSTEM, ML, ASSIGNMENT_ENGINE)
        resource_type: Type of resource affected
        resource_id: ID of the affected resource
        details: Additional details (plain string or JSON)
        actor_id: ID of the user performing the action
    """
    # 1. Always log to file
    audit_msg = f"AUDIT | {action} | {actor_type} | {resource_type}"
    if resource_id:
        audit_msg += f" | ID: {resource_id}"
    if details:
        audit_msg += f" | {details}"
    if actor_id:
        audit_msg += f" | Actor: {actor_id}"
    
    logger.info(audit_msg)

    # 2. Persist to database (best-effort — never let DB errors break the caller)
    try:
        from app.db.session import SessionLocal
        from app.models.audit import AuditLog

        db = SessionLocal()
        try:
            # If details is a plain string, wrap it as JSON for consistency
            details_json = None
            if details:
                try:
                    json.loads(details)  # already JSON?
                    details_json = details
                except (json.JSONDecodeError, TypeError):
                    details_json = json.dumps({"info": details})

            entry = AuditLog(
                action=action,
                actor_type=actor_type,
                resource_type=resource_type,
                resource_id=resource_id,
                details=details_json,
                actor_id=actor_id,
            )
            db.add(entry)
            db.commit()
        except Exception as db_err:
            db.rollback()
            logger.warning(f"Failed to persist audit log to DB: {db_err}")
        finally:
            db.close()
    except Exception as import_err:
        # During early startup the DB may not be ready — silently skip
        logger.debug(f"Audit DB persistence skipped: {import_err}")
