"""
Assignment API
Ticket assignment and reassignment endpoints.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from app.db.session import get_db
from app.services.ticket_service import TicketService
from app.services.assignment_service import AssignmentService
from app.core.security import get_current_user, require_roles
from app.models import User, UserRole, Engineer, Assignment, Department
from app.assignment.rules import AssignmentRules

router = APIRouter(prefix="/assignments", tags=["Assignments"])


class ManualAssignRequest(BaseModel):
    """Manual assignment request."""
    engineer_id: int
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


@router.get("/engineers/available", response_model=List[EngineerResponse])
def get_available_engineers(
    department_id: Optional[int] = None,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.TECH_LEAD])),
    db: Session = Depends(get_db)
):
    """
    Get list of available engineers for manual assignment.
    
    Optionally filter by department.
    """
    query = db.query(Engineer).filter(
        Engineer.is_available == True,
        Engineer.current_ticket_count < Engineer.max_tickets
    )
    
    if department_id:
        query = query.filter(Engineer.department_id == department_id)
    
    engineers = query.all()
    
    return [
        EngineerResponse(
            id=eng.id,
            user_id=eng.user_id,
            name=eng.user.name,
            email=eng.user.email,
            department_id=eng.department_id,
            department_name=eng.department.name,
            skills=[skill.name for skill in eng.skills],
            current_ticket_count=eng.current_ticket_count,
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
