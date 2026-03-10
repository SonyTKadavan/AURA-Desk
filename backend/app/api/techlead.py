"""
Tech Lead API Endpoints
Department-scoped read-only ticket access.
"""

from typing import Optional, List
from enum import Enum
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.db.session import get_db
from app.core.security import get_current_user, require_tech_lead
from app.models import User, TicketStatus, TicketPriority
from app.services.ticket_service import TicketService


router = APIRouter(prefix="/techlead", tags=["Tech Lead"])


class DepartmentTicketResponse(BaseModel):
    """Response schema for department tickets."""
    ticket_id: str
    title: str
    status: Optional[str] = None
    ml_priority: Optional[str] = None
    assigned_engineer_id: Optional[int] = None
    assigned_engineer_user_id: Optional[int] = None
    sla_response_due_at: Optional[str] = None
    sla_resolution_due_at: Optional[str] = None
    sla_response_breached: Optional[bool] = None
    sla_resolution_breached: Optional[bool] = None
    escalated: Optional[bool] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


@router.get(
    "/tickets",
    response_model=List[DepartmentTicketResponse],
    summary="Get department tickets",
    description="Get tickets scoped to the tech lead's department with optional filters. "
                "Admins can see all tickets. Tech Leads see only their department's tickets."
)
async def get_department_tickets(
    status: Optional[TicketStatus] = Query(
        None,
        description="Filter by ticket status"
    ),
    escalated: Optional[bool] = Query(
        None,
        description="Filter by escalation status"
    ),
    sla_response_breached: Optional[bool] = Query(
        None,
        description="Filter by SLA response breach status"
    ),
    sla_resolution_breached: Optional[bool] = Query(
        None,
        description="Filter by SLA resolution breach status"
    ),
    priority: Optional[TicketPriority] = Query(
        None,
        description="Filter by ML-assigned priority"
    ),
    breach_or_escalated: Optional[bool] = Query(
        None,
        description="If true, return tickets where escalated=true OR sla_response_breached=true OR sla_resolution_breached=true. Combined with AND when other filters are also present."
    ),
    current_user: User = Depends(require_tech_lead),
    db: Session = Depends(get_db)
) -> List[DepartmentTicketResponse]:
    """
    Get tickets scoped to the requester's department.
    
    READ-ONLY operation. Does NOT modify any ticket state.
    Does NOT trigger SLA recalculation.
    Does NOT affect assignment logic.
    
    **Access Control:**
    - ADMIN: Can see all tickets across all departments
    - TECH_LEAD: Can only see tickets assigned to engineers in their department
    - Other roles: Access denied
    
    **Filters:**
    All filters are optional. When provided, they narrow the result set.
    Multiple filters are combined with AND logic.

    `breach_or_escalated=true` applies a server-side OR:
    `(escalated OR sla_response_breached OR sla_resolution_breached)`
    which is then ANDed with any additional filters.
    """
    ticket_service = TicketService(db)

    # Build filters dict from query params
    filters = {}
    if status is not None:
        filters['status'] = status
    if escalated is not None:
        filters['escalated'] = escalated
    if sla_response_breached is not None:
        filters['sla_response_breached'] = sla_response_breached
    if sla_resolution_breached is not None:
        filters['sla_resolution_breached'] = sla_resolution_breached
    if priority is not None:
        filters['priority'] = priority
    if breach_or_escalated is not None:
        filters['breach_or_escalated'] = breach_or_escalated
    
    try:
        tickets = ticket_service.get_department_tickets_filtered(
            actor=current_user,
            filters=filters
        )
        return [DepartmentTicketResponse(**ticket) for ticket in tickets]
    except PermissionError as e:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
