"""
Admin API
System administration, configuration, and audit endpoints.
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel
from datetime import datetime

from app.db.session import get_db
from app.core.security import require_roles
from app.models import User, UserRole, SystemConfig, CategoryDepartmentMapping, Department, Ticket, TicketStatus
from app.models.sla import SLAPolicy
from app.models.ticket import TicketPriority
from app.models.kb_article import KBArticle, KBArticleStatus
from app.services.audit_service import AuditService
from app.services.ticket_service import TicketService
from app.services.ml_service import MLService
from app.services.kb_service import KBService
from app.core.logging import log_audit
from app.api.tickets import TicketResponse, ticket_to_response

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
    escalated_count: int
    sla_response_breached_count: int
    sla_resolution_breached_count: int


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
    
    # Get counts via COUNT queries (no full row loads)
    total_tickets = db.query(func.count(Ticket.id)).scalar() or 0
    pending_review = len(ticket_service.get_tickets_for_admin_review())
    escalated_count = db.query(func.count(Ticket.id)).filter(
        Ticket.escalated == True,
        Ticket.status.not_in([TicketStatus.RESOLVED, TicketStatus.CLOSED])
    ).scalar() or 0
    sla_response_breached_count = db.query(func.count(Ticket.id)).filter(
        Ticket.sla_response_breached == True,
        Ticket.status.not_in([TicketStatus.RESOLVED, TicketStatus.CLOSED])
    ).scalar() or 0
    sla_resolution_breached_count = db.query(func.count(Ticket.id)).filter(
        Ticket.sla_resolution_breached == True,
        Ticket.status.not_in([TicketStatus.RESOLVED, TicketStatus.CLOSED])
    ).scalar() or 0
    
    return SystemStatusResponse(
        database="connected",
        ml_models=ml_ready,
        kb_index=kb_loaded,
        llm_available=llm_available,
        total_tickets=total_tickets,
        pending_review=pending_review,
        escalated_count=escalated_count,
        sla_response_breached_count=sla_response_breached_count,
        sla_resolution_breached_count=sla_resolution_breached_count,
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

    # Fix A: Backend validation guards
    if request.key == "ml_confidence_threshold":
        try:
            v = float(request.value)
            if not (0.0 <= v <= 1.0):
                raise ValueError()
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="ml_confidence_threshold must be a float in [0.0, 1.0]"
            )
    if request.key == "assignment_strategy":
        if request.value not in ("lowest_load", "round_robin"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="assignment_strategy must be 'lowest_load' or 'round_robin'"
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


@router.get("/tickets/pending-review", response_model=List[TicketResponse])
def get_pending_review_tickets(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """
    Get tickets requiring admin review.

    These are tickets where ML confidence was below threshold.
    Returns the full TicketResponse schema so the frontend receives all
    required fields (id, status, requires_admin_review, etc.).
    """
    ticket_service = TicketService(db)
    tickets = ticket_service.get_tickets_for_admin_review()
    return [ticket_to_response(t) for t in tickets]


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
    
    # Validate approved_category against known category-department mappings
    if request.approved_category:
        from app.models.audit import CategoryDepartmentMapping
        valid_mapping = db.query(CategoryDepartmentMapping).filter(
            CategoryDepartmentMapping.category == request.approved_category
        ).first()
        if not valid_mapping:
            valid_categories = [
                m.category for m in db.query(CategoryDepartmentMapping.category).all()
            ]
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid category '{request.approved_category}'. "
                       f"Valid categories: {sorted(valid_categories)}"
            )
    
    ticket = ticket_service.admin_review_ticket(
        ticket=ticket,
        admin=current_user,
        approved_category=request.approved_category,
        approved_priority=request.approved_priority
    )
    
    # After admin review, attempt automatic assignment
    assignment_result = None
    try:
        from app.services.assignment_service import AssignmentService
        assignment_service = AssignmentService(db)
        assignment = assignment_service.assign_ticket(ticket)
        if assignment:
            db.commit()
            assignment_result = {
                "engineer_id": assignment.engineer_id,
                "engineer_name": assignment.engineer.user.name,
                "department": assignment.assigned_department,
            }
    except Exception as e:
        # Assignment failure should not block the review response
        log_audit(
            action="POST_REVIEW_ASSIGNMENT_FAILED",
            actor_type="SYSTEM",
            resource_type="TICKET",
            resource_id=ticket_id,
            details=f"Auto-assignment after review failed: {str(e)}",
        )
    
    return {
        "message": "Ticket reviewed successfully",
        "ticket_id": ticket_id,
        "category": ticket.ml_category,
        "priority": ticket.ml_priority.value if ticket.ml_priority else None,
        "assignment": assignment_result,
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


# ── SLA Policy Endpoints ───────────────────────────────────────────────────────

class SLAPolicyResponse(BaseModel):
    """SLA Policy response."""
    id: int
    priority: str
    response_time_minutes: int
    resolution_time_minutes: int
    updated_at: datetime
    updated_by: Optional[int]


class UpdateSLAPolicyRequest(BaseModel):
    """Update SLA policy request."""
    response_time_minutes: int
    resolution_time_minutes: int


@router.get("/sla", response_model=List[SLAPolicyResponse])
def get_sla_policies(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get all SLA policies."""
    policies = db.query(SLAPolicy).order_by(SLAPolicy.priority).all()
    return [
        SLAPolicyResponse(
            id=p.id,
            priority=p.priority.value,
            response_time_minutes=p.response_time_minutes,
            resolution_time_minutes=p.resolution_time_minutes,
            updated_at=p.updated_at,
            updated_by=p.updated_by,
        )
        for p in policies
    ]


@router.put("/sla/{priority}", response_model=SLAPolicyResponse)
def update_sla_policy(
    priority: str,
    request: UpdateSLAPolicyRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """
    Update SLA policy for a given priority.
    Only existing priorities may be updated — no new priorities allowed.
    Does NOT modify SLA breach detection logic.
    """
    if request.response_time_minutes <= 0 or request.resolution_time_minutes <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SLA times must be positive integers"
        )
    # Fix B: resolution must exceed response
    if request.resolution_time_minutes <= request.response_time_minutes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="resolution_time_minutes must be greater than response_time_minutes"
        )
    # Validate priority string against enum
    try:
        priority_enum = TicketPriority(priority)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid priority '{priority}'. Valid: {[p.value for p in TicketPriority]}"
        )

    policy = db.query(SLAPolicy).filter(SLAPolicy.priority == priority_enum).first()
    if not policy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"SLA policy for priority '{priority}' not found"
        )

    old_response = policy.response_time_minutes
    old_resolution = policy.resolution_time_minutes
    policy.response_time_minutes = request.response_time_minutes
    policy.resolution_time_minutes = request.resolution_time_minutes
    policy.updated_by = current_user.id
    db.commit()
    db.refresh(policy)

    log_audit(
        action="SLA_POLICY_UPDATED",
        actor_type="USER",
        resource_type="SLA_POLICY",
        resource_id=priority,
        details=(
            f"Response: {old_response}m→{request.response_time_minutes}m, "
            f"Resolution: {old_resolution}m→{request.resolution_time_minutes}m"
        ),
        actor_id=current_user.id,
    )

    return SLAPolicyResponse(
        id=policy.id,
        priority=policy.priority.value,
        response_time_minutes=policy.response_time_minutes,
        resolution_time_minutes=policy.resolution_time_minutes,
        updated_at=policy.updated_at,
        updated_by=policy.updated_by,
    )


# ── Category→Department Mapping Endpoints ─────────────────────────────────────

class MappingResponse(BaseModel):
    """Category→Department mapping response."""
    id: int
    category: str
    department_id: int
    department_name: str
    updated_at: datetime


class UpdateMappingRequest(BaseModel):
    """Update category→department mapping request."""
    department_id: int


@router.get("/mappings", response_model=List[MappingResponse])
def get_category_mappings(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get all category→department mappings."""
    mappings = db.query(CategoryDepartmentMapping).order_by(
        CategoryDepartmentMapping.category
    ).all()
    dept_index = {d.id: d.name for d in db.query(Department).all()}
    return [
        MappingResponse(
            id=m.id,
            category=m.category,
            department_id=m.department_id,
            department_name=dept_index.get(m.department_id, "Unknown"),
            updated_at=m.updated_at,
        )
        for m in mappings
    ]


@router.put("/mappings/{category}", response_model=MappingResponse)
def update_category_mapping(
    category: str,
    request: UpdateMappingRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """
    Update the department for a category.
    Category must already exist in the mapping table.
    Department must exist.
    Does NOT modify assignment engine routing logic.
    """
    dept = db.query(Department).filter(Department.id == request.department_id).first()
    if not dept:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Department {request.department_id} not found"
        )

    mapping = db.query(CategoryDepartmentMapping).filter(
        CategoryDepartmentMapping.category == category
    ).first()
    if not mapping:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mapping for category '{category}' not found"
        )

    old_dept_id = mapping.department_id
    mapping.department_id = request.department_id
    db.commit()
    db.refresh(mapping)

    log_audit(
        action="CATEGORY_MAPPING_UPDATED",
        actor_type="USER",
        resource_type="CATEGORY_MAPPING",
        resource_id=category,
        details=f"Department changed from {old_dept_id} to {request.department_id}",
        actor_id=current_user.id,
    )

    return MappingResponse(
        id=mapping.id,
        category=mapping.category,
        department_id=mapping.department_id,
        department_name=dept.name,
        updated_at=mapping.updated_at,
    )


# ── Knowledge Base Approval Endpoints ──────────────────────────────────────────

class KBArticleResponse(BaseModel):
    """KB article response."""
    id: int
    kb_id: str
    title: str
    problem: str
    resolution: str
    category: Optional[str]
    tags: Optional[str]
    source_ticket_id: Optional[str]
    status: str
    approved_by: Optional[int]
    approved_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class CreateKBArticleRequest(BaseModel):
    """Create KB article from resolved ticket."""
    source_ticket_id: str
    title: str
    problem: str
    resolution: str
    category: Optional[str] = None
    tags: Optional[str] = None


class UpdateKBArticleRequest(BaseModel):
    """Update KB article content."""
    title: Optional[str] = None
    problem: Optional[str] = None
    resolution: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[str] = None


class ResolvedTicketResponse(BaseModel):
    """Simplified resolved ticket for KB candidate list."""
    ticket_id: str
    title: str
    description: str
    ml_category: Optional[str]
    resolution_summary: Optional[str]
    resolved_at: Optional[datetime]
    already_in_kb: bool


@router.get("/kb/resolved-tickets", response_model=List[ResolvedTicketResponse])
def get_resolved_tickets_for_kb(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """
    Get resolved/closed tickets that could be added to KB.
    Only tickets with a resolution_summary are eligible.
    """
    tickets = db.query(Ticket).filter(
        Ticket.status.in_([TicketStatus.RESOLVED, TicketStatus.CLOSED]),
        Ticket.resolution_summary.isnot(None),
        Ticket.resolution_summary != "",
    ).order_by(Ticket.resolved_at.desc()).all()

    # Check which are already in KB
    existing_ids = {
        a.source_ticket_id
        for a in db.query(KBArticle.source_ticket_id).filter(
            KBArticle.source_ticket_id.isnot(None)
        ).all()
    }

    return [
        ResolvedTicketResponse(
            ticket_id=t.ticket_id,
            title=t.title,
            description=t.description,
            ml_category=t.ml_category,
            resolution_summary=t.resolution_summary,
            resolved_at=t.resolved_at,
            already_in_kb=t.ticket_id in existing_ids,
        )
        for t in tickets
    ]


@router.get("/kb/articles", response_model=List[KBArticleResponse])
def get_kb_articles(
    status_filter: Optional[str] = None,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get all KB articles, optionally filtered by status."""
    query = db.query(KBArticle)
    if status_filter:
        try:
            st = KBArticleStatus(status_filter)
            query = query.filter(KBArticle.status == st)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status: {status_filter}. Valid: {[s.value for s in KBArticleStatus]}"
            )
    articles = query.order_by(KBArticle.created_at.desc()).all()
    return [
        KBArticleResponse(
            id=a.id,
            kb_id=a.kb_id,
            title=a.title,
            problem=a.problem,
            resolution=a.resolution,
            category=a.category,
            tags=a.tags,
            source_ticket_id=a.source_ticket_id,
            status=a.status.value,
            approved_by=a.approved_by,
            approved_at=a.approved_at,
            created_at=a.created_at,
            updated_at=a.updated_at,
        )
        for a in articles
    ]


@router.post("/kb/articles", response_model=KBArticleResponse, status_code=201)
def create_kb_article(
    request: CreateKBArticleRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a new KB article from a resolved ticket."""
    # Verify source ticket
    ticket = db.query(Ticket).filter(Ticket.ticket_id == request.source_ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="Source ticket not found")
    if ticket.status not in [TicketStatus.RESOLVED, TicketStatus.CLOSED]:
        raise HTTPException(status_code=400, detail="Ticket must be resolved or closed")

    # Check for duplicate
    existing = db.query(KBArticle).filter(
        KBArticle.source_ticket_id == request.source_ticket_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="KB article already exists for this ticket")

    # Generate KB ID
    last_article = db.query(KBArticle).order_by(KBArticle.id.desc()).first()
    next_num = (last_article.id + 1) if last_article else 1
    kb_id = f"KBA_{next_num:06d}"

    article = KBArticle(
        kb_id=kb_id,
        title=request.title,
        problem=request.problem,
        resolution=request.resolution,
        category=request.category,
        tags=request.tags,
        source_ticket_id=request.source_ticket_id,
        status=KBArticleStatus.PENDING,
    )
    db.add(article)
    db.commit()
    db.refresh(article)

    log_audit(
        action="KB_ARTICLE_CREATED",
        actor_type="USER",
        resource_type="KB_ARTICLE",
        resource_id=kb_id,
        details=f"Created from ticket {request.source_ticket_id}",
        actor_id=current_user.id,
    )

    return KBArticleResponse(
        id=article.id, kb_id=article.kb_id, title=article.title,
        problem=article.problem, resolution=article.resolution,
        category=article.category, tags=article.tags,
        source_ticket_id=article.source_ticket_id,
        status=article.status.value, approved_by=article.approved_by,
        approved_at=article.approved_at, created_at=article.created_at,
        updated_at=article.updated_at,
    )


@router.post("/kb/articles/{article_id}/approve", response_model=KBArticleResponse)
def approve_kb_article(
    article_id: int,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Approve a pending KB article."""
    article = db.query(KBArticle).filter(KBArticle.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="KB article not found")
    if article.status != KBArticleStatus.PENDING:
        raise HTTPException(status_code=400, detail="Only pending articles can be approved")

    article.status = KBArticleStatus.APPROVED
    article.approved_by = current_user.id
    article.approved_at = datetime.utcnow()
    db.commit()
    db.refresh(article)

    log_audit(
        action="KB_ARTICLE_APPROVED",
        actor_type="USER",
        resource_type="KB_ARTICLE",
        resource_id=article.kb_id,
        details=f"Approved by admin {current_user.id}",
        actor_id=current_user.id,
    )

    return KBArticleResponse(
        id=article.id, kb_id=article.kb_id, title=article.title,
        problem=article.problem, resolution=article.resolution,
        category=article.category, tags=article.tags,
        source_ticket_id=article.source_ticket_id,
        status=article.status.value, approved_by=article.approved_by,
        approved_at=article.approved_at, created_at=article.created_at,
        updated_at=article.updated_at,
    )


@router.post("/kb/articles/{article_id}/reject", response_model=KBArticleResponse)
def reject_kb_article(
    article_id: int,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Reject a pending KB article."""
    article = db.query(KBArticle).filter(KBArticle.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="KB article not found")
    if article.status != KBArticleStatus.PENDING:
        raise HTTPException(status_code=400, detail="Only pending articles can be rejected")

    article.status = KBArticleStatus.REJECTED
    db.commit()
    db.refresh(article)

    log_audit(
        action="KB_ARTICLE_REJECTED",
        actor_type="USER",
        resource_type="KB_ARTICLE",
        resource_id=article.kb_id,
        details=f"Rejected by admin {current_user.id}",
        actor_id=current_user.id,
    )

    return KBArticleResponse(
        id=article.id, kb_id=article.kb_id, title=article.title,
        problem=article.problem, resolution=article.resolution,
        category=article.category, tags=article.tags,
        source_ticket_id=article.source_ticket_id,
        status=article.status.value, approved_by=article.approved_by,
        approved_at=article.approved_at, created_at=article.created_at,
        updated_at=article.updated_at,
    )


@router.put("/kb/articles/{article_id}", response_model=KBArticleResponse)
def update_kb_article(
    article_id: int,
    request: UpdateKBArticleRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Update KB article content."""
    article = db.query(KBArticle).filter(KBArticle.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="KB article not found")

    if request.title is not None:
        article.title = request.title
    if request.problem is not None:
        article.problem = request.problem
    if request.resolution is not None:
        article.resolution = request.resolution
    if request.category is not None:
        article.category = request.category
    if request.tags is not None:
        article.tags = request.tags

    db.commit()
    db.refresh(article)

    log_audit(
        action="KB_ARTICLE_UPDATED",
        actor_type="USER",
        resource_type="KB_ARTICLE",
        resource_id=article.kb_id,
        details=f"Updated by admin {current_user.id}",
        actor_id=current_user.id,
    )

    return KBArticleResponse(
        id=article.id, kb_id=article.kb_id, title=article.title,
        problem=article.problem, resolution=article.resolution,
        category=article.category, tags=article.tags,
        source_ticket_id=article.source_ticket_id,
        status=article.status.value, approved_by=article.approved_by,
        approved_at=article.approved_at, created_at=article.created_at,
        updated_at=article.updated_at,
    )


@router.delete("/kb/articles/{article_id}")
def delete_kb_article(
    article_id: int,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Delete a KB article."""
    article = db.query(KBArticle).filter(KBArticle.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail="KB article not found")

    kb_id = article.kb_id
    db.delete(article)
    db.commit()

    log_audit(
        action="KB_ARTICLE_DELETED",
        actor_type="USER",
        resource_type="KB_ARTICLE",
        resource_id=kb_id,
        details=f"Deleted by admin {current_user.id}",
        actor_id=current_user.id,
    )

    return {"message": f"KB article {kb_id} deleted"}
