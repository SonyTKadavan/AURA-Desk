"""
Tickets API
Ticket creation, status updates, and retrieval endpoints.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from app.db.session import get_db
from app.services.ticket_service import TicketService
from app.services.assignment_service import AssignmentService
from app.services.kb_service import KBService
from app.core.security import get_current_user, require_roles
from app.models import User, UserRole, Ticket, TicketStatus, TicketPriority, Engineer

router = APIRouter(prefix="/tickets", tags=["Tickets"])


# Request/Response Schemas
class CreateTicketRequest(BaseModel):
    """Create ticket request."""
    title: str
    description: str
    attachment_path: Optional[str] = None


class UpdateStatusRequest(BaseModel):
    """Update ticket status request."""
    status: str
    resolution_summary: Optional[str] = None


class TicketResponse(BaseModel):
    """Ticket response schema."""
    id: int
    ticket_id: str
    title: str
    description: str
    status: str
    ml_category: Optional[str] = None
    ml_priority: Optional[str] = None
    ml_final_confidence: Optional[float] = None
    is_ml_classified: bool
    requires_admin_review: bool
    assigned_engineer_id: Optional[int] = None
    assigned_engineer_name: Optional[str] = None
    resolution_summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    sla_response_due_at: Optional[datetime] = None
    sla_resolution_due_at: Optional[datetime] = None
    sla_response_breached: bool = False
    sla_resolution_breached: bool = False
    
    class Config:
        from_attributes = True


class ClassifyAndAssignResponse(BaseModel):
    """Response for classify and assign operation."""
    ticket_id: str
    classification: dict
    assignment: Optional[dict]
    requires_admin_review: bool


class KBSuggestionResponse(BaseModel):
    """KB suggestion response."""
    kb_articles: List[dict]
    summary: Optional[str]
    llm_success: bool
    llm_error: Optional[str] = None


# Helper function to convert ticket to response
def ticket_to_response(ticket: Ticket) -> TicketResponse:
    engineer_name = None
    if ticket.assigned_engineer and ticket.assigned_engineer.user:
        engineer_name = ticket.assigned_engineer.user.name
    
    return TicketResponse(
        id=ticket.id,
        ticket_id=ticket.ticket_id,
        title=ticket.title,
        description=ticket.description,
        status=ticket.status.value,
        ml_category=ticket.ml_category,
        ml_priority=ticket.ml_priority.value if ticket.ml_priority else None,
        ml_final_confidence=ticket.ml_final_confidence,
        is_ml_classified=ticket.is_ml_classified,
        requires_admin_review=ticket.requires_admin_review,
        assigned_engineer_id=ticket.assigned_engineer_id,
        assigned_engineer_name=engineer_name,
        resolution_summary=ticket.resolution_summary,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        sla_response_due_at=ticket.sla_response_due_at,
        sla_resolution_due_at=ticket.sla_resolution_due_at,
        sla_response_breached=ticket.sla_response_breached,
        sla_resolution_breached=ticket.sla_resolution_breached,
    )


@router.post("", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def create_ticket(
    request: CreateTicketRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new support ticket.
    
    - **title**: Brief ticket title
    - **description**: Detailed description of the issue
    - **attachment_path**: Optional path to attachment file
    """
    if not request.title.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Title cannot be empty"
        )
    if not request.description.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Description cannot be empty"
        )
    
    ticket_service = TicketService(db)
    ticket = ticket_service.create_ticket(
        user=current_user,
        title=request.title,
        description=request.description,
        attachment_path=request.attachment_path
    )
    
    return ticket_to_response(ticket)


@router.get("", response_model=List[TicketResponse])
def get_tickets(
    status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get tickets based on user role.
    
    - Users see their own tickets
    - Engineers see assigned tickets
    - Admins see all tickets
    """
    ticket_service = TicketService(db)
    
    if current_user.role == UserRole.USER:
        tickets = ticket_service.get_user_tickets(current_user)
    elif current_user.role in [UserRole.ENGINEER, UserRole.TECH_LEAD]:
        engineer = db.query(Engineer).filter(Engineer.user_id == current_user.id).first()
        if engineer:
            tickets = ticket_service.get_engineer_tickets(engineer)
        else:
            tickets = []
    else:  # Admin
        filter_status = TicketStatus(status) if status else None
        tickets = ticket_service.get_all_tickets(status=filter_status)
    
    return [ticket_to_response(t) for t in tickets]


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific ticket by ID."""
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)
    
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found"
        )
    
    # Check access
    if current_user.role == UserRole.USER and ticket.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    # ENGINEER can only read their own assigned tickets.
    if current_user.role == UserRole.ENGINEER:
        engineer = db.query(Engineer).filter(
            Engineer.user_id == current_user.id
        ).first()
        if not engineer or ticket.assigned_engineer_id != engineer.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )

    return ticket_to_response(ticket)


@router.post("/{ticket_id}/kb-suggestions", response_model=KBSuggestionResponse)
async def get_kb_suggestions(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get Knowledge Base suggestions for self-service resolution.
    
    Returns similar KB articles and LLM-generated summary.
    """
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)
    
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found"
        )
    
    # Ownership guard: users can only request KB suggestions for their own tickets
    if current_user.role == UserRole.USER and ticket.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )

    # Engineers can only access KB suggestions for their assigned tickets
    if current_user.role == UserRole.ENGINEER:
        engineer = db.query(Engineer).filter(Engineer.user_id == current_user.id).first()
        if not engineer or ticket.assigned_engineer_id != engineer.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
    
    # Terminal status guard: no KB retrieval on closed/resolved tickets
    if ticket.status in (TicketStatus.CLOSED, TicketStatus.RESOLVED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot request KB suggestions for a closed or resolved ticket"
        )
    
    kb_service = KBService(db)
    result = await kb_service.get_ticket_suggestions(ticket)
    
    # KB retrieval is side-effect free — self_service_attempted is set
    # only when the user makes an explicit decision (self-resolve or escalate).
    
    return KBSuggestionResponse(**result)


@router.post("/{ticket_id}/self-resolve")
def self_resolve_ticket(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Mark ticket as resolved by self-service.
    User indicates KB suggestions solved their issue.
    """
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)
    
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found"
        )
    
    if ticket.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only ticket creator can self-resolve"
        )
    
    # Terminal status guard
    if ticket.status in (TicketStatus.CLOSED, TicketStatus.RESOLVED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ticket is already closed or resolved"
        )
    
    # Idempotency guard: prevent duplicate self-resolve
    if ticket.self_service_resolved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ticket has already been self-resolved"
        )
    
    ticket_service.mark_self_service_attempted(ticket, resolved=True)
    
    return {"message": "Ticket resolved via self-service", "ticket_id": ticket_id}


@router.post("/{ticket_id}/classify-and-assign", response_model=ClassifyAndAssignResponse)
def classify_and_assign_ticket(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Classify ticket with ML and attempt automatic assignment.
    
    This is called when user indicates self-service didn't help.
    Triggers the full ML classification and rule-based assignment flow.
    """
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)
    
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found"
        )
    
    # Ownership guard — USER can only classify their own tickets
    if current_user.role == UserRole.USER and ticket.created_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied"
        )
    
    # Terminal status guard
    if ticket.status in (TicketStatus.CLOSED, TicketStatus.RESOLVED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot classify a closed or resolved ticket"
        )
    
    # Strict idempotency — classification must only run once
    if ticket.is_ml_classified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ticket has already been classified"
        )
    
    assignment_service = AssignmentService(db)

    try:
        result = assignment_service.classify_and_assign(ticket)

        # Record self-service attempt AFTER successful classification.
        # flush_only=True keeps this inside the same atomic transaction.
        ticket_service.mark_self_service_attempted(ticket, resolved=False, flush_only=True)

        # ── SINGLE COMMIT for the entire classify-and-assign pipeline ──────────
        db.commit()

    except Exception:
        db.rollback()
        raise

    return ClassifyAndAssignResponse(**result)


@router.patch("/{ticket_id}/status", response_model=TicketResponse)
def update_ticket_status(
    ticket_id: str,
    request: UpdateStatusRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update ticket status.
    
    - Engineers can update assigned tickets
    - Resolution summary required when resolving
    """
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)
    
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found"
        )
    
    # Check permission
    if current_user.role == UserRole.USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Users cannot update ticket status"
        )
    
    if current_user.role == UserRole.ENGINEER:
        engineer = db.query(Engineer).filter(Engineer.user_id == current_user.id).first()
        if not engineer or ticket.assigned_engineer_id != engineer.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Can only update assigned tickets"
            )
    
    try:
        new_status = TicketStatus(request.status)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status. Valid values: {[s.value for s in TicketStatus]}"
        )
    
    ticket = ticket_service.update_ticket_status(
        ticket=ticket,
        new_status=new_status,
        user=current_user,
        resolution_summary=request.resolution_summary
    )
    
    return ticket_to_response(ticket)
