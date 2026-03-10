"""
Assignment API
Ticket assignment and reassignment endpoints.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel
from datetime import datetime

from app.db.session import get_db
from app.services.ticket_service import TicketService
from app.services.assignment_service import AssignmentService, OverridePermissionError, OverrideValidationError
from app.core.security import get_current_user, require_roles
from app.models import User, UserRole, Engineer, Assignment, Department, Ticket, TicketStatus
from app.assignment.rules import AssignmentRules

# Active ticket statuses — mirrors users.py / matcher.py definition
_ACTIVE_STATUSES = (TicketStatus.OPEN, TicketStatus.IN_PROGRESS, TicketStatus.WAITING)


def _get_active_ticket_count(db: Session, engineer_id: int) -> int:
    """Compute active ticket count dynamically — no stored column."""
    count = db.query(func.count(Ticket.id)).filter(
        Ticket.assigned_engineer_id == engineer_id,
        Ticket.status.in_(_ACTIVE_STATUSES)
    ).scalar()
    return count or 0

router = APIRouter(prefix="/assignments", tags=["Assignments"])


class ManualAssignRequest(BaseModel):
    """Manual assignment request."""
    engineer_id: int
    reason: str


class OverrideAssignRequest(BaseModel):
    """Override assignment request (Tech Lead / Admin)."""
    new_engineer_id: int
    reason: str


class AssignmentResponse(BaseModel):
    """Assignment response schema."""
    id: int
    ticket_id: int
    ticket_number: str
    engineer_id: int
    engineer_name: str
    assigned_category: str
    assigned_department: str
    assignment_method: str
    assignment_reason: str
    matched_skills: Optional[str]
    skill_match_score: Optional[float]
    is_manual_override: bool
    assigned_at: datetime
    
    class Config:
        from_attributes = True


class EngineerResponse(BaseModel):
    """Engineer response for assignment options."""
    id: int
    user_id: int
    name: str
    email: str
    department_id: int
    department_name: str
    skills: List[str]
    current_ticket_count: int
    max_tickets: int
    is_available: bool


class CategoryMappingResponse(BaseModel):
    """Category-Department mapping response."""
    category: str
    department_id: int
    department_name: str


@router.get("/{ticket_id}", response_model=Optional[AssignmentResponse])
def get_assignment(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get assignment details for a ticket."""
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)
    
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found"
        )
    
    assignment_service = AssignmentService(db)
    assignment = assignment_service.get_assignment_for_ticket(ticket)
    
    if not assignment:
        return None
    
    return AssignmentResponse(
        id=assignment.id,
        ticket_id=assignment.ticket_id,
        ticket_number=ticket.ticket_id,
        engineer_id=assignment.engineer_id,
        engineer_name=assignment.engineer.user.name,
        assigned_category=assignment.assigned_category,
        assigned_department=assignment.assigned_department,
        assignment_method=assignment.assignment_method,
        assignment_reason=assignment.assignment_reason,
        matched_skills=assignment.matched_skills,
        skill_match_score=assignment.skill_match_score,
        is_manual_override=assignment.is_manual_override,
        assigned_at=assignment.assigned_at
    )


@router.post("/{ticket_id}/manual")
def manual_assign_ticket(
    ticket_id: str,
    request: ManualAssignRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.TECH_LEAD])),
    db: Session = Depends(get_db)
):
    """
    Manually assign a ticket to an engineer.
    
    Admin/Tech Lead only. Used when automatic assignment fails
    or needs to be overridden.
    """
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)
    
    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found"
        )
    
    if ticket.assigned_engineer_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ticket already assigned. Use reassign endpoint."
        )
    
    assignment_service = AssignmentService(db)
    
    try:
        assignment = assignment_service.manual_assign(
            ticket=ticket,
            engineer_id=request.engineer_id,
            reason=request.reason,
            admin_id=current_user.id
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    
    return {
        "message": "Ticket assigned successfully",
        "ticket_id": ticket_id,
        "engineer_id": assignment.engineer_id,
        "assignment_id": assignment.id
    }


@router.post("/{ticket_id}/override")
def override_ticket_assignment(
    ticket_id: str,
    request: OverrideAssignRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.TECH_LEAD])),
    db: Session = Depends(get_db)
):
    """
    Override ticket assignment (Tech Lead or Admin).

    Tech Lead: can only reassign tickets within their own department.
    Admin: can reassign any ticket.

    Resets SLA state and recomputes deadlines.
    Does NOT affect the round-robin AssignmentPointer.
    """
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)

    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found"
        )

    assignment_service = AssignmentService(db)

    try:
        assignment = assignment_service.override_assignment(
            ticket_id=ticket.id,
            new_engineer_id=request.new_engineer_id,
            actor=current_user,
            reason=request.reason
        )
    except OverridePermissionError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except OverrideValidationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

    return {
        "message": "Ticket reassigned successfully",
        "ticket_id": ticket_id,
        "new_engineer_id": assignment.engineer_id,
        "assignment_id": assignment.id,
        "delegation_level": assignment.delegation_level
    }


@router.get("/engineers/available", response_model=List[EngineerResponse])
def get_available_engineers(
    department_id: Optional[int] = None,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.TECH_LEAD])),
    db: Session = Depends(get_db)
):
    """
    Get list of available engineers for manual assignment.

    Filters:
    - is_available == True
    - dynamic active ticket count < max_tickets  (no stored column)

    Optionally filter by department.
    """
    # Subquery: count active tickets per engineer
    active_count_sq = (
        db.query(
            Ticket.assigned_engineer_id.label("engineer_id"),
            func.count(Ticket.id).label("active_count")
        )
        .filter(Ticket.status.in_(_ACTIVE_STATUSES))
        .group_by(Ticket.assigned_engineer_id)
        .subquery()
    )

    query = (
        db.query(Engineer)
        .outerjoin(
            active_count_sq,
            Engineer.id == active_count_sq.c.engineer_id
        )
        .filter(
            Engineer.is_available == True,
            func.coalesce(active_count_sq.c.active_count, 0) < Engineer.max_tickets
        )
    )

    if department_id:
        query = query.filter(Engineer.department_id == department_id)

    engineers = query.order_by(Engineer.id).all()

    return [
        EngineerResponse(
            id=eng.id,
            user_id=eng.user_id,
            name=eng.user.name,
            email=eng.user.email,
            department_id=eng.department_id,
            department_name=eng.department.name,
            skills=[skill.name for skill in eng.skills],
            current_ticket_count=_get_active_ticket_count(db, eng.id),
            max_tickets=eng.max_tickets,
            is_available=eng.is_available
        )
        for eng in engineers
    ]


@router.get("/mappings/category-department", response_model=List[CategoryMappingResponse])
def get_category_mappings(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get all category-department mappings."""
    rules = AssignmentRules(db)
    mappings = rules.get_all_mappings()
    
    return [CategoryMappingResponse(**m) for m in mappings]
