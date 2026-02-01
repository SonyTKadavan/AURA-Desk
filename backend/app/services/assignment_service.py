"""
Assignment Service
Orchestrates the ticket assignment workflow.
"""

from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models import Ticket, Assignment, Engineer, TicketStatus
from app.assignment.matcher import EngineerMatcher, MatchResult
from app.assignment.rules import AssignmentRules
from app.ml.classifier import get_classifier, ClassificationResult
from app.core.logging import log_audit, logger


class AssignmentService:
    """
    Service for ticket assignment operations.
    Orchestrates ML classification and rule-based assignment.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.matcher = EngineerMatcher(db)
        self.rules = AssignmentRules(db)
        self.classifier = get_classifier()  # Use singleton with loaded models
    
    def classify_ticket(self, ticket: Ticket) -> ClassificationResult:
        """
        Classify a ticket using ML.
        
        Args:
            ticket: Ticket to classify
            
        Returns:
            ClassificationResult with category, priority, confidence
        """
        # Combine title and description for classification
        text = f"{ticket.title} {ticket.description}"
        
        threshold = self.rules.get_confidence_threshold()
        result = self.classifier.classify(text, threshold)
        
        logger.info(
            f"Ticket {ticket.ticket_id} classified: "
            f"Category={result.category}, Priority={result.priority}, "
            f"Confidence={result.final_confidence:.2f}"
        )
        
        return result
    
    def assign_ticket(self, ticket: Ticket) -> Optional[Assignment]:
        """
        Assign a ticket to an engineer based on rules.
        
        Prerequisite: Ticket must be classified first.
        
        Args:
            ticket: Classified ticket
            
        Returns:
            Assignment object or None if no match
        """
        if not ticket.is_ml_classified:
            raise ValueError("Ticket must be classified before assignment")
        
        if ticket.requires_admin_review and not ticket.admin_reviewed:
            logger.warning(
                f"Ticket {ticket.ticket_id} requires admin review before assignment"
            )
            return None
        
        # Find matching engineer
        text = f"{ticket.title} {ticket.description}"
        match_result = self.matcher.find_matching_engineer(
            category=ticket.ml_category,
            ticket_text=text,
            priority=ticket.ml_priority.value if ticket.ml_priority else None
        )
        
        if not match_result:
            log_audit(
                action="ASSIGNMENT_FAILED",
                actor_type="ASSIGNMENT_ENGINE",
                resource_type="TICKET",
                resource_id=ticket.ticket_id,
                details="No eligible engineer found. Manual assignment required."
            )
            return None
        
        # Create assignment
        assignment = self.matcher.create_assignment(ticket, match_result)
        
        # Update ticket status
        ticket.status = TicketStatus.IN_PROGRESS
        self.db.commit()
        
        return assignment
    
    def classify_and_assign(self, ticket: Ticket) -> Dict[str, Any]:
        """
        Full workflow: classify and attempt assignment.
        
        Args:
            ticket: Ticket to process
            
        Returns:
            Dictionary with classification and assignment results
        """
        # Step 1: Classify
        classification = self.classify_ticket(ticket)
        
        # Update ticket with classification
        from app.services.ticket_service import TicketService
        ticket_service = TicketService(self.db)
        ticket_service.update_ml_classification(
            ticket=ticket,
            category=classification.category,
            priority=classification.priority,
            category_confidence=classification.category_confidence,
            priority_confidence=classification.priority_confidence,
            final_confidence=classification.final_confidence,
            passes_threshold=classification.passes_threshold
        )
        
        result = {
            "ticket_id": ticket.ticket_id,
            "classification": classification.to_dict(),
            "assignment": None,
            "requires_admin_review": not classification.passes_threshold
        }
        
        # Step 2: Attempt assignment if confidence passes threshold
        if classification.passes_threshold:
            assignment = self.assign_ticket(ticket)
            if assignment:
                result["assignment"] = {
                    "engineer_id": assignment.engineer_id,
                    "engineer_name": assignment.engineer.user.name,
                    "department": assignment.assigned_department,
                    "method": assignment.assignment_method,
                    "reason": assignment.assignment_reason
                }
        else:
            logger.info(
                f"Ticket {ticket.ticket_id} requires admin review "
                f"(confidence {classification.final_confidence:.2f} < threshold)"
            )
        
        return result
    
    def manual_assign(
        self,
        ticket: Ticket,
        engineer_id: int,
        reason: str,
        admin_id: int
    ) -> Assignment:
        """
        Manually assign ticket to an engineer (admin override).
        
        Args:
            ticket: Ticket to assign
            engineer_id: Target engineer ID
            reason: Reason for manual assignment
            admin_id: Admin performing the assignment
            
        Returns:
            Assignment object
        """
        engineer = self.db.query(Engineer).filter(
            Engineer.id == engineer_id
        ).first()
        
        if not engineer:
            raise ValueError(f"Engineer not found: {engineer_id}")
        
        # Create manual assignment
        assignment = Assignment(
            ticket_id=ticket.id,
            engineer_id=engineer_id,
            assigned_category=ticket.ml_category or "Manual",
            assigned_department=engineer.department.name,
            assignment_method="manual",
            assignment_reason=reason,
            is_manual_override=True,
            override_by=admin_id,
            override_reason=reason
        )
        
        ticket.assigned_engineer_id = engineer_id
        ticket.status = TicketStatus.IN_PROGRESS
        
        engineer.current_ticket_count += 1
        
        self.db.add(assignment)
        self.db.commit()
        self.db.refresh(assignment)
        
        log_audit(
            action="MANUAL_ASSIGNMENT",
            actor_type="USER",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Manually assigned to engineer {engineer_id}: {reason}",
            actor_id=admin_id
        )
        
        return assignment
    
    def get_assignment_for_ticket(self, ticket: Ticket) -> Optional[Assignment]:
        """Get assignment for a ticket."""
        return self.db.query(Assignment).filter(
            Assignment.ticket_id == ticket.id
        ).first()
