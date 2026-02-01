"""
Logging Module
Structured logging and audit trail management.
"""

import logging
import sys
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
    Log an audit event.
    
    Args:
        action: The action performed
        actor_type: Type of actor (USER, SYSTEM, ML, ASSIGNMENT_ENGINE)
        resource_type: Type of resource affected
        resource_id: ID of the affected resource
        details: Additional details
        actor_id: ID of the user performing the action
    """
    audit_msg = f"AUDIT | {action} | {actor_type} | {resource_type}"
    if resource_id:
        audit_msg += f" | ID: {resource_id}"
    if details:
        audit_msg += f" | {details}"
    if actor_id:
        audit_msg += f" | Actor: {actor_id}"
    
    logger.info(audit_msg)
