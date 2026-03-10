"""
SLA Service
SLA breach detection and escalation management.

Phase 1 Step 2 - Breach Detection

Key behaviors:
- Idempotent: running twice creates no duplicate logs
- Does NOT modify assignment logic
- Does NOT auto-reassign tickets
- Does NOT notify external systems
- Escalation is flag-only, human-governed
"""

from datetime import datetime
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
import json

from app.models import Ticket, TicketStatus
from app.core.logging import log_audit, logger


# Active ticket statuses for SLA evaluation
ACTIVE_STATUSES = [TicketStatus.OPEN, TicketStatus.IN_PROGRESS, TicketStatus.WAITING]


class SLAService:
    """
    Service for SLA breach detection and escalation flag management.
    
    Escalation is flag-only. No automatic reassignment.
    Tech Lead delegation will be implemented in a later phase.
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def evaluate_ticket(self, ticket_id: int) -> Optional[Ticket]:
        """
        Evaluate a single ticket for SLA breaches.
        
        This method is idempotent:
        - If breach is already marked, no action taken
        - If escalation already True, no duplicate log created
        
        Args:
            ticket_id: Primary key of the ticket to evaluate
            
        Returns:
            Updated ticket or None if ticket not found/not applicable
        """
        # Fetch ticket by primary key
        ticket = self.db.query(Ticket).filter(Ticket.id == ticket_id).first()
        
        if not ticket:
            logger.debug(f"SLA evaluation: Ticket ID {ticket_id} not found")
            return None
        
        # If ticket has no SLA deadlines set, nothing to evaluate
        if not ticket.sla_response_due_at or not ticket.sla_resolution_due_at:
            logger.debug(f"SLA evaluation: Ticket {ticket.ticket_id} has no SLA deadlines")
            return ticket
        
        # If ticket is CLOSED or RESOLVED, no further SLA evaluation needed
        if ticket.status in (TicketStatus.CLOSED, TicketStatus.RESOLVED):
            logger.debug(f"SLA evaluation: Ticket {ticket.ticket_id} is {ticket.status.value}, skipping")
            return ticket
        
        # Get current UTC time for evaluation
        current_time = datetime.utcnow()
        
        # Track if any changes were made
        changes_made = False
        
        # Check response breach
        if current_time > ticket.sla_response_due_at and not ticket.sla_response_breached:
            ticket.sla_response_breached = True
            changes_made = True
            
            log_audit(
                action="SLA_RESPONSE_BREACHED",
                actor_type="SYSTEM",
                resource_type="TICKET",
                resource_id=ticket.ticket_id,
                details=json.dumps({
                    "ticket_id": ticket.ticket_id,
                    "deadline": ticket.sla_response_due_at.isoformat(),
                    "evaluated_at": current_time.isoformat()
                })
            )
            
            logger.info(
                f"SLA RESPONSE BREACHED: Ticket {ticket.ticket_id} "
                f"(deadline was {ticket.sla_response_due_at.isoformat()})"
            )
        
        # Check resolution breach
        if current_time > ticket.sla_resolution_due_at and not ticket.sla_resolution_breached:
            ticket.sla_resolution_breached = True
            changes_made = True
            
            log_audit(
                action="SLA_RESOLUTION_BREACHED",
                actor_type="SYSTEM",
                resource_type="TICKET",
                resource_id=ticket.ticket_id,
                details=json.dumps({
                    "ticket_id": ticket.ticket_id,
                    "deadline": ticket.sla_resolution_due_at.isoformat(),
                    "evaluated_at": current_time.isoformat()
                })
            )
            
            logger.info(
                f"SLA RESOLUTION BREACHED: Ticket {ticket.ticket_id} "
                f"(deadline was {ticket.sla_resolution_due_at.isoformat()})"
            )
        
        # Escalation: triggered when resolution is breached
        # Note: This is FLAG ONLY. No automatic reassignment.
        # Tech Lead delegation will be added in a later phase.
        if ticket.sla_resolution_breached and not ticket.escalated:
            ticket.escalated = True
            ticket.escalated_at = current_time
            changes_made = True
            
            log_audit(
                action="TICKET_ESCALATED",
                actor_type="SYSTEM",
                resource_type="TICKET",
                resource_id=ticket.ticket_id,
                details=json.dumps({
                    "ticket_id": ticket.ticket_id,
                    "escalated_at": current_time.isoformat(),
                    "reason": "SLA resolution breached"
                })
            )
            
            logger.warning(
                f"TICKET ESCALATED: Ticket {ticket.ticket_id} "
                f"escalated due to SLA resolution breach"
            )
        
        # Commit changes if any
        if changes_made:
            self.db.commit()
            self.db.refresh(ticket)
        
        return ticket
    
    def evaluate_all_active_tickets(self) -> List[Ticket]:
        """
        Evaluate all active tickets for SLA breaches.
        
        Active tickets are those with status:
        - OPEN
        - IN_PROGRESS
        - WAITING
        
        Performance optimization: Only evaluate tickets that could still breach.
        Tickets where BOTH sla_response_breached AND sla_resolution_breached are True
        are excluded since they have nothing left to evaluate.
        
        Returns:
            List of evaluated tickets
        """
        # Query active tickets with SLA deadlines that could still breach
        # Exclude tickets where both breaches are already True
        active_tickets = self.db.query(Ticket).filter(
            Ticket.status.in_(ACTIVE_STATUSES),
            Ticket.sla_response_due_at.isnot(None),
            Ticket.sla_resolution_due_at.isnot(None),
            # At least one breach flag must still be False (could still breach)
            or_(
                Ticket.sla_response_breached == False,
                Ticket.sla_resolution_breached == False
            )
        ).all()
        
        logger.info(f"SLA evaluation: Processing {len(active_tickets)} active tickets")
        
        evaluated = []
        for ticket in active_tickets:
            # evaluate_ticket handles the commit per ticket
            result = self.evaluate_ticket(ticket.id)
            if result:
                evaluated.append(result)
        
        logger.info(f"SLA evaluation: Completed evaluation of {len(evaluated)} tickets")
        
        return evaluated
