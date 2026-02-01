"""
Admin API
System administration, configuration, and audit endpoints.
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from app.db.session import get_db
from app.core.security import require_roles
from app.models import User, UserRole, SystemConfig, CategoryDepartmentMapping, Department
from app.services.audit_service import AuditService
from app.services.ticket_service import TicketService
from app.services.ml_service import MLService
from app.services.kb_service import KBService
from app.core.logging import log_audit

router = APIRouter(prefix="/admin", tags=["Admin"])


class UpdateConfigRequest(BaseModel):
    """Update configuration request."""
    key: str
    value: str


class ConfigResponse(BaseModel):
    """Configuration response."""
    key: str
    value: str
    description: Optional[str]
    updated_at: datetime


class AuditLogResponse(BaseModel):
    """Audit log response."""
    id: int
    timestamp: datetime
    actor_type: str
    actor_id: Optional[int]
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Optional[str]
    reason: Optional[str]


class SystemStatusResponse(BaseModel):
    """System status response."""
    database: str
    ml_models: bool
    kb_index: bool
    llm_available: bool
    total_tickets: int
    pending_review: int


class AdminReviewRequest(BaseModel):
    """Admin review ticket request."""
    approved_category: Optional[str] = None
    approved_priority: Optional[str] = None


@router.get("/status", response_model=SystemStatusResponse)
async def get_system_status(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """
    Get overall system status.
    
    Returns health status of all system components.
    """
    ticket_service = TicketService(db)
    ml_service = MLService(db)
    kb_service = KBService(db)
    
    # Check components
    ml_ready = ml_service.is_ready() or ml_service.load_models()
    kb_loaded = kb_service.load_index()
    llm_available = await kb_service.check_llm_health()
    
    # Get counts
    all_tickets = ticket_service.get_all_tickets(limit=10000)
    pending_review = ticket_service.get_tickets_for_admin_review()
    
    return SystemStatusResponse(
        database="connected",
        ml_models=ml_ready,
        kb_index=kb_loaded,
        llm_available=llm_available,
        total_tickets=len(all_tickets),
        pending_review=len(pending_review)
    )


@router.get("/config", response_model=List[ConfigResponse])
def get_all_config(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get all system configuration values."""
    configs = db.query(SystemConfig).all()
    
    return [
        ConfigResponse(
            key=c.key,
            value=c.value,
            description=c.description,
            updated_at=c.updated_at
        )
        for c in configs
    ]


@router.put("/config", response_model=ConfigResponse)
def update_config(
    request: UpdateConfigRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """
    Update a system configuration value.
    
    Configurable items:
    - ml_confidence_threshold: Minimum confidence for auto-assignment
    - assignment_strategy: Engineer selection strategy
    - max_kb_suggestions: Maximum KB suggestions to show
    """
    config = db.query(SystemConfig).filter(SystemConfig.key == request.key).first()
    
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Configuration key not found: {request.key}"
        )
    
    old_value = config.value
    config.value = request.value
    config.updated_by = current_user.id
    db.commit()
    db.refresh(config)
    
    log_audit(
        action="CONFIG_UPDATED",
        actor_type="USER",
        resource_type="CONFIG",
        resource_id=request.key,
        details=f"Changed from '{old_value}' to '{request.value}'",
        actor_id=current_user.id
    )
    
    return ConfigResponse(
        key=config.key,
        value=config.value,
        description=config.description,
        updated_at=config.updated_at
    )


@router.get("/tickets/pending-review")
def get_pending_review_tickets(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """
    Get tickets requiring admin review.
    
    These are tickets where ML confidence was below threshold.
    """
    ticket_service = TicketService(db)
    tickets = ticket_service.get_tickets_for_admin_review()
    
    return [
        {
            "ticket_id": t.ticket_id,
            "title": t.title,
            "description": t.description[:200] + "..." if len(t.description) > 200 else t.description,
            "ml_category": t.ml_category,
            "ml_priority": t.ml_priority.value if t.ml_priority else None,
            "ml_final_confidence": t.ml_final_confidence,
            "created_at": t.created_at
        }
        for t in tickets
    ]


@router.post("/tickets/{ticket_id}/review")
def review_ticket(
    ticket_id: str,
    request: AdminReviewRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """
    Admin reviews and approves/corrects ticket classification.
    
    After review, ticket can proceed to assignment.
    """
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)
    
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found"
        )
    
    if not ticket.requires_admin_review:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ticket does not require admin review"
        )
    
    ticket = ticket_service.admin_review_ticket(
        ticket=ticket,
        admin=current_user,
        approved_category=request.approved_category,
        approved_priority=request.approved_priority
    )
    
    return {
        "message": "Ticket reviewed successfully",
        "ticket_id": ticket_id,
        "category": ticket.ml_category,
        "priority": ticket.ml_priority.value if ticket.ml_priority else None
    }


@router.get("/audit-logs", response_model=List[AuditLogResponse])
def get_audit_logs(
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    hours: int = 24,
    limit: int = 100,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """
    Get audit logs.
    
    Logs cannot be deleted (governance requirement).
    """
    audit_service = AuditService(db)
    
    from datetime import timedelta
    start_date = datetime.utcnow() - timedelta(hours=hours)
    
    logs = audit_service.get_logs(
        action=action,
        resource_type=resource_type,
        start_date=start_date,
        limit=limit
    )
    
    return [
        AuditLogResponse(
            id=log.id,
            timestamp=log.timestamp,
            actor_type=log.actor_type,
            actor_id=log.actor_id,
            action=log.action,
            resource_type=log.resource_type,
            resource_id=log.resource_id,
            details=log.details,
            reason=log.reason
        )
        for log in logs
    ]


@router.get("/audit-logs/summary")
def get_audit_summary(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get audit log summary statistics."""
    audit_service = AuditService(db)
    return audit_service.get_summary()


@router.get("/ml/info")
def get_ml_info(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get ML model information."""
    ml_service = MLService(db)
    return ml_service.get_model_info()


@router.get("/kb/stats")
def get_kb_stats(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get Knowledge Base statistics."""
    kb_service = KBService(db)
    return kb_service.get_kb_stats()
