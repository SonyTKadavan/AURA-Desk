"""
Assignment Service
Orchestrates the ticket assignment workflow.
"""

from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
import json

from app.models import Ticket, Assignment, Engineer, TicketStatus, SLAPolicy, User, UserRole
from app.assignment.matcher import EngineerMatcher, MatchResult
from app.assignment.rules import AssignmentRules
from app.ml.classifier import get_classifier, ClassificationResult
from app.core.logging import log_audit, logger


class SLAPolicyNotFoundError(Exception):
    """Raised when SLA policy is not found for a priority."""
    pass


class OverridePermissionError(Exception):
    """Raised when user lacks permission to override assignment."""
    pass


class OverrideValidationError(Exception):
    """Raised when override validation fails (e.g., cross-department)."""
    pass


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
        
        # Create assignment (flush only — caller owns the commit boundary)
        assignment = self.matcher.create_assignment(ticket, match_result)

        # Set SLA deadlines (Phase 1 - Foundation)
        # NOTE: This does NOT affect assignment logic. SLA is computed AFTER assignment.
        self._set_sla_deadlines(ticket, assignment)

        # Update ticket status — flushed here, committed by the API endpoint
        ticket.status = TicketStatus.IN_PROGRESS
        self.db.flush()

        return assignment
    
    def _set_sla_deadlines(self, ticket: Ticket, assignment: Assignment) -> None:
        """
        Set SLA response and resolution deadlines for assigned ticket.
        
        Called AFTER assignment, inside the same transaction.
        Does NOT affect assignment logic - purely informational.
        
        Deadlines are derived from assignment.assigned_at for consistency.
        
        Args:
            ticket: Assigned ticket with ml_priority and assigned_engineer_id
            assignment: The assignment record (provides assigned_at timestamp)
            
        Raises:
            SLAPolicyNotFoundError: If no SLA policy exists for priority
        """
        # Preconditions check
        if not ticket.ml_priority:
            logger.warning(
                f"Ticket {ticket.ticket_id}: No priority set, skipping SLA"
            )
            return
        
        if not ticket.assigned_engineer_id:
            logger.warning(
                f"Ticket {ticket.ticket_id}: Not assigned, skipping SLA"
            )
            return
        
        # Fetch SLA policy for priority
        policy = self.db.query(SLAPolicy).filter(
            SLAPolicy.priority == ticket.ml_priority
        ).first()
        
        if not policy:
            raise SLAPolicyNotFoundError(
                f"No SLA policy defined for priority: {ticket.ml_priority.value}. "
                f"Please configure SLA policies in admin settings."
            )
        
        # Compute deadlines from assignment.assigned_at (not datetime.utcnow())
        # This ensures SLA deadlines are derived from the recorded assignment timestamp
        assigned_time = assignment.assigned_at
        
        ticket.sla_response_due_at = assigned_time + timedelta(
            minutes=policy.response_time_minutes
        )
        ticket.sla_resolution_due_at = assigned_time + timedelta(
            minutes=policy.resolution_time_minutes
        )
        
        # Flush to DB (same transaction as assignment)
        self.db.flush()
        
        # Audit log entry
        log_audit(
            action="SLA_DEADLINES_SET",
            actor_type="ASSIGNMENT_ENGINE",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=json.dumps({
                "priority": ticket.ml_priority.value,
                "response_due_at": ticket.sla_response_due_at.isoformat(),
                "resolution_due_at": ticket.sla_resolution_due_at.isoformat()
            })
        )
        
        logger.info(
            f"Ticket {ticket.ticket_id}: SLA deadlines set - "
            f"Response: {ticket.sla_response_due_at}, "
            f"Resolution: {ticket.sla_resolution_due_at}"
        )
    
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
        
        # Create manual assignment with ADMIN_OVERRIDE delegation
        assignment = Assignment(
            ticket_id=ticket.id,
            engineer_id=engineer_id,
            assigned_category=ticket.ml_category or "Manual",
            assigned_department=engineer.department.name,
            assignment_method="manual",
            assignment_reason=reason,
            delegation_level="ADMIN_OVERRIDE",
            is_manual_override=True,
            override_by=admin_id,
            override_reason=reason
        )
        
        ticket.assigned_engineer_id = engineer_id
        ticket.status = TicketStatus.IN_PROGRESS
        
        # NOTE: No current_ticket_count to update - load is computed dynamically
        
        self.db.add(assignment)
        self.db.flush()
        
        # Set SLA deadlines (Phase 1 - Foundation)
        # NOTE: Manual assignments also get SLA tracking
        self._set_sla_deadlines(ticket, assignment)
        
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
    
    def _validate_override_permissions(
        self,
        actor: User,
        ticket: Ticket
    ) -> None:
        """
        Validate that actor has permission to override ticket assignment.
        
        Rules:
        - ADMIN: Can override any ticket
        - TECH_LEAD: Can only override tickets within their department
        - All others: Not permitted
        
        Args:
            actor: User attempting the override
            ticket: Ticket being reassigned
            
        Raises:
            OverridePermissionError: If permission is denied
        """
        # Admin can override any ticket
        if actor.role == UserRole.ADMIN:
            logger.debug(f"Override permission granted: Admin user {actor.id}")
            return
        
        # Tech Lead can only override within their department
        if actor.role == UserRole.TECH_LEAD:
            # Fetch actor's engineer record
            actor_engineer = self.db.query(Engineer).filter(
                Engineer.user_id == actor.id
            ).first()
            
            if not actor_engineer:
                raise OverridePermissionError(
                    "Tech Lead has no associated engineer record"
                )
            
            actor_department_id = actor_engineer.department_id
            
            # Fetch ticket's current assigned engineer
            if not ticket.assigned_engineer_id:
                raise OverridePermissionError(
                    "Cannot override unassigned ticket"
                )
            
            ticket_engineer = self.db.query(Engineer).filter(
                Engineer.id == ticket.assigned_engineer_id
            ).first()
            
            if not ticket_engineer:
                raise OverridePermissionError(
                    "Ticket's assigned engineer not found"
                )
            
            ticket_department_id = ticket_engineer.department_id
            
            if actor_department_id != ticket_department_id:
                raise OverridePermissionError(
                    f"Tech Lead cannot override outside their department. "
                    f"Tech Lead dept: {actor_department_id}, Ticket dept: {ticket_department_id}"
                )
            
            logger.debug(
                f"Override permission granted: Tech Lead {actor.id} "
                f"within department {actor_department_id}"
            )
            return
        
        # All other roles not permitted
        raise OverridePermissionError(
            f"Override not permitted for role: {actor.role.value}"
        )
    
    def override_assignment(
        self,
        ticket_id: int,
        new_engineer_id: int,
        actor: User,
        reason: str
    ) -> Assignment:
        """
        Override ticket assignment (Tech Lead or Admin).
        
        Creates new assignment record with appropriate delegation level.
        Resets SLA state and recomputes deadlines.
        Does NOT modify AssignmentPointer (round robin unaffected).
        
        Args:
            ticket_id: Ticket to reassign
            new_engineer_id: Target engineer ID
            actor: User performing the override
            reason: Reason for override
            
        Returns:
            New Assignment object
            
        Raises:
            OverridePermissionError: If actor lacks permission
            OverrideValidationError: If new engineer is in different department
            ValueError: If ticket or engineer not found
        """
        # Fetch ticket
        ticket = self.db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            raise ValueError(f"Ticket not found: {ticket_id}")
        
        # Validate override permissions
        self._validate_override_permissions(actor, ticket)
        
        # Store previous assignment info
        previous_engineer_id = ticket.assigned_engineer_id
        previous_engineer_user_id = None
        
        # Fetch previous engineer to get user_id for audit
        if previous_engineer_id:
            previous_engineer = self.db.query(Engineer).filter(
                Engineer.id == previous_engineer_id
            ).first()
            if previous_engineer:
                previous_engineer_user_id = previous_engineer.user_id
        
        # Fetch new engineer
        new_engineer = self.db.query(Engineer).filter(
            Engineer.id == new_engineer_id
        ).first()
        
        if not new_engineer:
            raise ValueError(f"Engineer not found: {new_engineer_id}")
        
        # Validate new engineer belongs to same department as ticket
        # (Get department from current assignment)
        if previous_engineer_id:
            current_engineer = self.db.query(Engineer).filter(
                Engineer.id == previous_engineer_id
            ).first()
            
            if current_engineer and new_engineer.department_id != current_engineer.department_id:
                raise OverrideValidationError(
                    f"New engineer must be in same department as current assignment. "
                    f"Current dept: {current_engineer.department_id}, "
                    f"New engineer dept: {new_engineer.department_id}"
                )
        
        # Determine delegation level based on actor role
        if actor.role == UserRole.ADMIN:
            delegation_level = "ADMIN_OVERRIDE"
        else:
            delegation_level = "TECH_LEAD_OVERRIDE"
        
        # Create new assignment record
        assignment = Assignment(
            ticket_id=ticket.id,
            engineer_id=new_engineer_id,
            assigned_category=ticket.ml_category or "Override",
            assigned_department=new_engineer.department.name,
            assignment_method="MANUAL_OVERRIDE",
            assignment_reason=reason,
            delegation_level=delegation_level,
            is_manual_override=True,
            override_by=actor.id,
            override_reason=reason
        )
        
        # Delete old assignment if exists (unique constraint on ticket_id)
        old_assignment = self.db.query(Assignment).filter(
            Assignment.ticket_id == ticket.id
        ).first()
        if old_assignment:
            self.db.delete(old_assignment)
            self.db.flush()
        
        # Add new assignment
        self.db.add(assignment)
        self.db.flush()
        
        # Update ticket assignment
        ticket.assigned_engineer_id = new_engineer_id
        ticket.status = TicketStatus.IN_PROGRESS
        
        # Reset SLA state
        ticket.sla_response_breached = False
        ticket.sla_resolution_breached = False
        ticket.escalated = False
        ticket.escalated_at = None
        
        # Recompute SLA deadlines using new assignment timestamp
        self._set_sla_deadlines(ticket, assignment)
        
        # NOTE: AssignmentPointer is NOT modified.
        # Round robin remains unaffected by manual overrides.
        
        # Commit transaction
        self.db.commit()
        self.db.refresh(assignment)
        
        # Audit log
        log_audit(
            action="TICKET_REASSIGNED",
            actor_type="USER",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=json.dumps({
                "previous_engineer_id": previous_engineer_id,
                "previous_engineer_user_id": previous_engineer_user_id,
                "new_engineer_id": new_engineer_id,
                "new_engineer_user_id": new_engineer.user_id,
                "delegation_level": delegation_level,
                "actor_role": actor.role.value,
                "reason": reason,
                "department_id": new_engineer.department_id
            }),
            actor_id=actor.id
        )
        
        logger.info(
            f"Ticket {ticket.ticket_id} reassigned: "
            f"Engineer {previous_engineer_id} -> {new_engineer_id} "
            f"by {actor.role.value} (user {actor.id})"
        )
        
        return assignment
