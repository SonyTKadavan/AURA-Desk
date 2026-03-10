"""
Ticket Service
Business logic for ticket lifecycle management.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload
from fastapi import HTTPException, status
import uuid

from app.models import Ticket, TicketStatus, TicketPriority, User, UserRole, Engineer
from app.core.logging import log_audit, logger
from app.services.sla_service import SLAService


class TicketService:
    """Service for ticket operations."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def _generate_ticket_id(self) -> str:
        """Generate a unique ticket ID."""
        count = self.db.query(Ticket).count()
        return f"TKT-{count + 1:06d}"
    
    def create_ticket(
        self,
        user: User,
        title: str,
        description: str,
        attachment_path: str = None
    ) -> Ticket:
        """
        Create a new ticket.
        
        Args:
            user: User creating the ticket
            title: Ticket title
            description: Ticket description
            attachment_path: Optional attachment file path
            
        Returns:
            Created Ticket object
        """
        ticket = Ticket(
            ticket_id=self._generate_ticket_id(),
            title=title,
            description=description,
            attachment_path=attachment_path,
            status=TicketStatus.OPEN,
            created_by=user.id
        )
        
        self.db.add(ticket)
        self.db.commit()
        self.db.refresh(ticket)
        
        log_audit(
            action="TICKET_CREATED",
            actor_type="USER",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            actor_id=user.id
        )
        
        return ticket
    
    def get_ticket_by_id(self, ticket_id: str) -> Optional[Ticket]:
        """Get ticket by ticket_id string, evaluating SLA status on access."""
        ticket = self.db.query(Ticket).filter(Ticket.ticket_id == ticket_id).first()
        if ticket:
            # On-demand SLA evaluation when ticket is viewed
            # This ensures breach flags are current without recursion
            sla_service = SLAService(self.db)
            sla_service.evaluate_ticket(ticket.id)
        return ticket
    
    def get_ticket_by_pk(self, pk: int) -> Optional[Ticket]:
        """Get ticket by primary key, evaluating SLA status on access."""
        ticket = self.db.query(Ticket).filter(Ticket.id == pk).first()
        if ticket:
            # On-demand SLA evaluation when ticket is viewed
            # This ensures breach flags are current without recursion
            sla_service = SLAService(self.db)
            sla_service.evaluate_ticket(ticket.id)
        return ticket
    
    def get_user_tickets(self, user: User) -> List[Ticket]:
        """Get all tickets created by a user."""
        return self.db.query(Ticket).filter(
            Ticket.created_by == user.id
        ).order_by(Ticket.created_at.desc()).all()
    
    def get_engineer_tickets(self, engineer: Engineer) -> List[Ticket]:
        """Get all tickets assigned to an engineer."""
        return self.db.query(Ticket).filter(
            Ticket.assigned_engineer_id == engineer.id
        ).order_by(Ticket.created_at.desc()).all()
    
    def get_department_tickets(self, department_id: int) -> List[Ticket]:
        """Get all tickets for a department."""
        return self.db.query(Ticket).join(
            Engineer, Ticket.assigned_engineer_id == Engineer.id
        ).filter(
            Engineer.department_id == department_id
        ).order_by(Ticket.created_at.desc()).all()
    
    def get_all_tickets(
        self,
        status: TicketStatus = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Ticket]:
        """Get all tickets with optional filtering."""
        query = self.db.query(Ticket)
        
        if status:
            query = query.filter(Ticket.status == status)
        
        return query.order_by(
            Ticket.created_at.desc()
        ).offset(offset).limit(limit).all()
    
    def update_ticket_status(
        self,
        ticket: Ticket,
        new_status: TicketStatus,
        user: User,
        resolution_summary: str = None
    ) -> Ticket:
        """
        Update ticket status.
        
        Args:
            ticket: Ticket to update
            new_status: New status
            user: User making the update
            resolution_summary: Required if status is RESOLVED
        """
        # Terminal status guard — prevent reopening closed or resolved tickets.
        if ticket.status in (TicketStatus.CLOSED, TicketStatus.RESOLVED):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot modify a closed or resolved ticket"
            )

        # Idempotency guard — no-op if already at target status.
        if ticket.status == new_status:
            return ticket

        old_status = ticket.status
        ticket.status = new_status
        
        if new_status == TicketStatus.RESOLVED:
            if not resolution_summary:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Resolution summary required when resolving ticket"
                )
            ticket.resolution_summary = resolution_summary
            ticket.resolved_at = datetime.utcnow()
            
            # NOTE: No current_ticket_count to update - load is computed dynamically
            # Active ticket count is calculated on-demand from tickets with active statuses
        
        self.db.commit()
        self.db.refresh(ticket)
        
        log_audit(
            action="TICKET_STATUS_CHANGED",
            actor_type="USER",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Status changed from {old_status.value} to {new_status.value}",
            actor_id=user.id
        )
        
        return ticket
    
    def update_ml_classification(
        self,
        ticket: Ticket,
        category: str,
        priority: str,
        category_confidence: float,
        priority_confidence: float,
        final_confidence: float,
        passes_threshold: bool
    ) -> Ticket:
        """
        Update ticket with ML classification results.
        """
        ticket.ml_category = category
        ticket.ml_priority = TicketPriority(priority)
        ticket.ml_category_confidence = category_confidence
        ticket.ml_priority_confidence = priority_confidence
        ticket.ml_final_confidence = final_confidence
        ticket.is_ml_classified = True
        ticket.requires_admin_review = not passes_threshold

        # Audit log before flush so it is visible in the same transaction.
        # Caller is responsible for the final db.commit().
        log_audit(
            action="TICKET_CLASSIFIED",
            actor_type="ML",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Category: {category} ({category_confidence:.2f}), Priority: {priority} ({priority_confidence:.2f}), Confidence: {final_confidence:.2f}"
        )

        self.db.flush()

        return ticket
    
    def mark_self_service_attempted(
        self,
        ticket: Ticket,
        resolved: bool = False,
        flush_only: bool = False
    ) -> Ticket:
        """
        Mark that self-service was attempted.

        Args:
            ticket: Ticket to update.
            resolved: True when the user resolved via KB, False when escalating.
            flush_only: When True, only flush (no commit). Used inside the
                        classify-and-assign atomic block where the caller owns
                        the single transaction boundary.
        """
        ticket.self_service_attempted = True
        ticket.self_service_resolved = resolved

        if resolved:
            ticket.status = TicketStatus.CLOSED

        log_audit(
            action="SELF_SERVICE_ATTEMPTED",
            actor_type="USER",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Resolved by self-service: {resolved}"
        )

        if flush_only:
            self.db.flush()
        else:
            self.db.commit()
            self.db.refresh(ticket)

        return ticket
    
    def get_tickets_for_admin_review(self) -> List[Ticket]:
        """Get tickets requiring admin review (low confidence)."""
        return (
            self.db.query(Ticket)
            .options(joinedload(Ticket.assigned_engineer))
            .filter(
                Ticket.requires_admin_review == True,
                Ticket.admin_reviewed == False,
            )
            .order_by(Ticket.created_at.desc())
            .all()
        )
    
    def admin_review_ticket(
        self,
        ticket: Ticket,
        admin: User,
        approved_category: str = None,
        approved_priority: str = None
    ) -> Ticket:
        """Admin reviews and optionally overrides classification."""
        ticket.admin_reviewed = True
        ticket.admin_reviewer_id = admin.id
        
        if approved_category:
            ticket.ml_category = approved_category
        if approved_priority:
            try:
                ticket.ml_priority = TicketPriority(approved_priority)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid priority. Valid values: {[p.value for p in TicketPriority]}"
                )

        # After admin review, ticket can proceed to assignment
        ticket.requires_admin_review = False
        
        self.db.commit()
        self.db.refresh(ticket)
        
        log_audit(
            action="ADMIN_REVIEWED",
            actor_type="USER",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Admin approved classification",
            actor_id=admin.id
        )
        
        return ticket
    
    def get_department_tickets_filtered(
        self,
        actor: User,
        filters: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        """
        Get department-scoped tickets with optional filters.
        
        Read-only operation. Does NOT modify any state.
        Does NOT trigger SLA recalculation.
        Does NOT affect assignment logic.
        
        Args:
            actor: User making the request (determines scope)
            filters: Optional dict with filter criteria:
                - status: TicketStatus value
                - escalated: bool
                - sla_response_breached: bool
                - sla_resolution_breached: bool
                - priority: TicketPriority value
                - breach_or_escalated: bool  — shortcut OR filter
                
        Returns:
            List of ticket dicts with safe fields only
            
        Raises:
            PermissionError: If actor lacks required role
        """
        filters = filters or {}
        
        # Permission check: Only ADMIN and TECH_LEAD allowed
        if actor.role == UserRole.ADMIN:
            # Admin can see all tickets
            query = self.db.query(Ticket)
        elif actor.role == UserRole.TECH_LEAD:
            # Tech Lead can only see their department's tickets
            actor_engineer = self.db.query(Engineer).filter(
                Engineer.user_id == actor.id
            ).first()
            
            if not actor_engineer:
                raise PermissionError("Tech Lead has no associated engineer record")
            
            actor_department_id = actor_engineer.department_id
            
            # Join with Engineer to filter by department
            query = self.db.query(Ticket).join(
                Engineer, Ticket.assigned_engineer_id == Engineer.id
            ).filter(
                Engineer.department_id == actor_department_id
            )
        else:
            raise PermissionError(
                f"Access denied. Role {actor.role.value} cannot access department tickets."
            )
        
        # Apply optional filters using dynamic query building
        if 'status' in filters and filters['status'] is not None:
            query = query.filter(Ticket.status == filters['status'])
        
        if 'escalated' in filters and filters['escalated'] is not None:
            query = query.filter(Ticket.escalated == filters['escalated'])
        
        if 'sla_response_breached' in filters and filters['sla_response_breached'] is not None:
            query = query.filter(Ticket.sla_response_breached == filters['sla_response_breached'])
        
        if 'sla_resolution_breached' in filters and filters['sla_resolution_breached'] is not None:
            query = query.filter(Ticket.sla_resolution_breached == filters['sla_resolution_breached'])
        
        if 'priority' in filters and filters['priority'] is not None:
            query = query.filter(Ticket.ml_priority == filters['priority'])
        
        # breach_or_escalated: server-side OR across three boolean columns
        # Combined with AND if other filters are also present
        if filters.get('breach_or_escalated'):
            query = query.filter(
                or_(
                    Ticket.escalated == True,
                    Ticket.sla_response_breached == True,
                    Ticket.sla_resolution_breached == True,
                )
            )
        
        # Execute query
        tickets = query.order_by(Ticket.created_at.desc()).all()
        
        # Transform to safe response format (no sensitive internal fields)
        result = []
        for ticket in tickets:
            # Get engineer's user_id if assigned
            assigned_engineer_user_id = None
            if ticket.assigned_engineer_id:
                engineer = self.db.query(Engineer).filter(
                    Engineer.id == ticket.assigned_engineer_id
                ).first()
                if engineer:
                    assigned_engineer_user_id = engineer.user_id
            
            result.append({
                "ticket_id": ticket.ticket_id,
                "title": ticket.title,
                "status": ticket.status.value if ticket.status else None,
                "ml_priority": ticket.ml_priority.value if ticket.ml_priority else None,
                "assigned_engineer_id": ticket.assigned_engineer_id,
                "assigned_engineer_user_id": assigned_engineer_user_id,
                "sla_response_due_at": ticket.sla_response_due_at.isoformat() if ticket.sla_response_due_at else None,
                "sla_resolution_due_at": ticket.sla_resolution_due_at.isoformat() if ticket.sla_resolution_due_at else None,
                "sla_response_breached": ticket.sla_response_breached,
                "sla_resolution_breached": ticket.sla_resolution_breached,
                "escalated": ticket.escalated,
                "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
                "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None
            })
        
        return result
