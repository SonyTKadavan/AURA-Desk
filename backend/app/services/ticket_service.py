"""
Ticket Service
Business logic for ticket lifecycle management.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
import uuid

from app.models import Ticket, TicketStatus, TicketPriority, User, UserRole, Engineer
from app.core.logging import log_audit, logger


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
        """Get ticket by ticket_id string."""
        return self.db.query(Ticket).filter(Ticket.ticket_id == ticket_id).first()
    
    def get_ticket_by_pk(self, pk: int) -> Optional[Ticket]:
        """Get ticket by primary key."""
        return self.db.query(Ticket).filter(Ticket.id == pk).first()
    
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
            
            # Decrease engineer workload
            if ticket.assigned_engineer:
                ticket.assigned_engineer.current_ticket_count = max(
                    0, ticket.assigned_engineer.current_ticket_count - 1
                )
        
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
        
        self.db.commit()
        self.db.refresh(ticket)
        
        log_audit(
            action="TICKET_CLASSIFIED",
            actor_type="ML",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Category: {category} ({category_confidence:.2f}), Priority: {priority} ({priority_confidence:.2f}), Confidence: {final_confidence:.2f}"
        )
        
        return ticket
    
    def mark_self_service_attempted(
        self,
        ticket: Ticket,
        resolved: bool = False
    ) -> Ticket:
        """Mark that self-service was attempted."""
        ticket.self_service_attempted = True
        ticket.self_service_resolved = resolved
        
        if resolved:
            ticket.status = TicketStatus.CLOSED
        
        self.db.commit()
        self.db.refresh(ticket)
        
        log_audit(
            action="SELF_SERVICE_ATTEMPTED",
            actor_type="USER",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Resolved by self-service: {resolved}"
        )
        
        return ticket
    
    def get_tickets_for_admin_review(self) -> List[Ticket]:
        """Get tickets requiring admin review (low confidence)."""
        return self.db.query(Ticket).filter(
            Ticket.requires_admin_review == True,
            Ticket.admin_reviewed == False
        ).order_by(Ticket.created_at.desc()).all()
    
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
            ticket.ml_priority = TicketPriority(approved_priority)
        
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
