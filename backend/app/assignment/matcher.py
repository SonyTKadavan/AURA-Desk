"""
Assignment Matcher Module
Rule-based engineer assignment with skill matching and load balancing.
NO ML or LLM involved - purely deterministic.

ARCHITECTURAL NOTES:
- Load is computed dynamically from active tickets (not stored)
- Round robin uses DB-backed pointer for determinism
- Skill matching uses only engineer_skills table (no hardcoded keywords)
- Deterministic ordering: engineer_id ascending when equal scores
"""

from typing import Optional, List, Dict, Any, Set
from dataclasses import dataclass
from sqlalchemy.orm import Session
from sqlalchemy import func
import json
import re

from app.models import Engineer, Department, Skill, Assignment, Ticket, TicketStatus, CategoryDepartmentMapping, AssignmentPointer
from app.assignment.rules import AssignmentRules
from app.core.logging import logger, log_audit


# Active ticket statuses for load calculation
ACTIVE_STATUSES = [TicketStatus.OPEN, TicketStatus.IN_PROGRESS, TicketStatus.WAITING]


@dataclass
class MatchResult:
    """Result of engineer matching."""
    engineer_id: int
    engineer_name: str
    department_name: str
    assignment_method: str
    assignment_reason: str
    matched_skills: List[str]
    skill_match_score: float
    delegation_level: str = "SYSTEM"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "engineer_id": self.engineer_id,
            "engineer_name": self.engineer_name,
            "department_name": self.department_name,
            "assignment_method": self.assignment_method,
            "assignment_reason": self.assignment_reason,
            "matched_skills": self.matched_skills,
            "skill_match_score": self.skill_match_score,
            "delegation_level": self.delegation_level
        }


class EngineerMatcher:
    """
    Rule-based engineer matching for ticket assignment.
    
    Assignment flow:
    1. Get department from category mapping
    2. Find eligible engineers in department (dynamic load check)
    3. Match skills from ticket keywords against engineer_skills
    4. Select based on strategy (load balance / round robin)
    5. Deterministic ordering by engineer.id when scores equal
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.rules = AssignmentRules(db)
    
    def _get_active_ticket_count(self, engineer_id: int) -> int:
        """
        Compute active ticket count dynamically.
        
        Active tickets are those with status IN ('OPEN', 'IN_PROGRESS', 'WAITING').
        This replaces the stored current_ticket_count column.
        """
        count = self.db.query(func.count(Ticket.id)).filter(
            Ticket.assigned_engineer_id == engineer_id,
            Ticket.status.in_(ACTIVE_STATUSES)
        ).scalar()
        return count or 0
    
    def _get_all_skill_keywords(self) -> Set[str]:
        """
        Get all valid skill keywords from the skills table.
        No hardcoded keywords - uses only DB-defined skills.
        """
        skills = self.db.query(Skill.name).all()
        return {skill.name.lower() for skill in skills}
    
    def find_matching_engineer(
        self,
        category: str,
        ticket_text: str,
        priority: str = None
    ) -> Optional[MatchResult]:
        """
        Find the best matching engineer for a ticket.
        
        Args:
            category: ML-classified category
            ticket_text: Combined title and description for keyword extraction
            priority: Ticket priority (for future SLA considerations)
            
        Returns:
            MatchResult or None if no match found
        """
        # Step 1: Get department for category
        department_id = self.rules.get_department_for_category(category)
        if not department_id:
            logger.warning(f"No department mapping for category: {category}")
            return None
        
        department = self.db.query(Department).filter(Department.id == department_id).first()
        if not department:
            logger.error(f"Department not found: {department_id}")
            return None
        
        # Step 2: Get eligible engineers (sorted by id for determinism)
        eligible_engineers = self._get_eligible_engineers(department_id)
        if not eligible_engineers:
            logger.warning(f"No eligible engineers in department: {department.name}")
            return None
        
        # Step 3: Extract keywords and match skills (using DB-defined skills only)
        keywords = self._extract_keywords(ticket_text)
        engineer_scores = []
        
        for eng in eligible_engineers:
            skill_names = {skill.name.lower() for skill in eng.skills}
            matched = keywords.intersection(skill_names)
            score = len(matched) / max(len(skill_names), 1) if skill_names else 0
            active_load = self._get_active_ticket_count(eng.id)
            
            engineer_scores.append({
                "engineer": eng,
                "matched_skills": list(matched),
                "score": score,
                "active_load": active_load
            })
        
        # Step 4: Select engineer based on strategy
        strategy = self.rules.get_assignment_strategy()
        selected = self._select_engineer(engineer_scores, strategy, department_id)
        
        if not selected:
            return None
        
        eng = selected["engineer"]
        method = "skill_match" if selected["score"] > 0 else strategy
        
        reason = self._build_assignment_reason(
            category=category,
            department=department.name,
            method=method,
            matched_skills=selected["matched_skills"],
            current_load=selected["active_load"]
        )
        
        return MatchResult(
            engineer_id=eng.id,
            engineer_name=eng.user.name,
            department_name=department.name,
            assignment_method=method,
            assignment_reason=reason,
            matched_skills=selected["matched_skills"],
            skill_match_score=selected["score"],
            delegation_level="SYSTEM"
        )
    
    def _get_eligible_engineers(self, department_id: int) -> List[Engineer]:
        """
        Get eligible engineers for assignment.
        
        Eligibility criteria (per PRD FR-5.2):
        - Belongs to mapped department
        - Is active/available
        - Has capacity (computed load < max tickets)
        
        Returns engineers sorted by id for deterministic ordering.
        """
        # Get all potentially eligible engineers (sorted by id for determinism)
        candidates = self.db.query(Engineer).filter(
            Engineer.department_id == department_id,
            Engineer.is_available == True
        ).order_by(Engineer.id.asc()).all()
        
        # Filter by capacity using dynamic load calculation
        eligible = []
        for eng in candidates:
            active_load = self._get_active_ticket_count(eng.id)
            if active_load < eng.max_tickets:
                eligible.append(eng)
        
        return eligible
    
    def _extract_keywords(self, text: str) -> Set[str]:
        """
        Extract keywords from ticket text for skill matching.
        
        IMPORTANT: No hardcoded keywords.
        Matches against DB-defined skills only.
        """
        # Get valid skill keywords from database
        valid_skills = self._get_all_skill_keywords()
        
        # Extract words and normalize
        words = set(re.findall(r'\b[a-zA-Z]+\b', text.lower()))
        
        # Return intersection with DB-defined skills
        return words.intersection(valid_skills)
    
    def _select_engineer(
        self,
        scored_engineers: List[Dict],
        strategy: str,
        department_id: int
    ) -> Optional[Dict]:
        """
        Select an engineer based on assignment strategy.
        
        Strategies (per PRD FR-5.4):
        - lowest_load: Choose engineer with fewest active tickets
        - round_robin: True round-robin with DB-backed pointer
        
        DETERMINISM: When scores/loads are equal, order by engineer_id ascending.
        """
        if not scored_engineers:
            return None
        
        if strategy == "lowest_load":
            # Sort by: skill score (desc), then active load (asc), then engineer_id (asc) for determinism
            sorted_engs = sorted(
                scored_engineers,
                key=lambda x: (-x["score"], x["active_load"], x["engineer"].id)
            )
            return sorted_engs[0]
        
        elif strategy == "round_robin":
            return self._select_round_robin(scored_engineers, department_id)
        
        else:
            # Default to lowest load with deterministic ordering
            sorted_engs = sorted(
                scored_engineers,
                key=lambda x: (x["active_load"], x["engineer"].id)
            )
            return sorted_engs[0]
    
    def _select_round_robin(
        self,
        scored_engineers: List[Dict],
        department_id: int
    ) -> Optional[Dict]:
        """
        True round-robin selection with DB-backed pointer.
        
        Algorithm:
        1. Fetch assignment pointer for department
        2. Sort engineers by id (deterministic order)
        3. Find next engineer after last_assigned_engineer_id
        4. If no pointer exists or last engineer not found, start from first
        5. Update pointer after selection
        """
        if not scored_engineers:
            return None
        
        # Sort by engineer_id for consistent rotation order
        sorted_engs = sorted(scored_engineers, key=lambda x: x["engineer"].id)
        
        # Get or create assignment pointer
        pointer = self.db.query(AssignmentPointer).filter(
            AssignmentPointer.department_id == department_id
        ).first()
        
        if not pointer:
            # Initialize pointer - will be set after first assignment
            pointer = AssignmentPointer(
                department_id=department_id,
                last_assigned_engineer_id=None
            )
            self.db.add(pointer)
            self.db.flush()
        
        # Find next engineer in rotation
        selected = None
        if pointer.last_assigned_engineer_id is None:
            # No previous assignment - start with first engineer
            selected = sorted_engs[0]
        else:
            # Find index of last assigned engineer
            last_idx = -1
            for i, entry in enumerate(sorted_engs):
                if entry["engineer"].id == pointer.last_assigned_engineer_id:
                    last_idx = i
                    break
            
            # Select next engineer (wrap around)
            next_idx = (last_idx + 1) % len(sorted_engs)
            selected = sorted_engs[next_idx]
        
        # Update pointer (will be committed with assignment)
        if selected:
            pointer.last_assigned_engineer_id = selected["engineer"].id
            self.db.flush()  # Ensure pointer update persists
        
        return selected
    
    def _build_assignment_reason(
        self,
        category: str,
        department: str,
        method: str,
        matched_skills: List[str],
        current_load: int
    ) -> str:
        """Build human-readable assignment reason for audit."""
        reason_parts = [
            f"Category '{category}' mapped to department '{department}'.",
        ]
        
        if matched_skills:
            reason_parts.append(
                f"Matched skills: {', '.join(matched_skills)}."
            )
        
        if method == "lowest_load":
            reason_parts.append(
                f"Selected based on lowest workload ({current_load} active tickets)."
            )
        elif method == "skill_match":
            reason_parts.append(
                f"Selected based on skill match with lowest workload ({current_load} active tickets)."
            )
        elif method == "round_robin":
            reason_parts.append(
                f"Selected via round-robin rotation ({current_load} active tickets)."
            )
        
        return " ".join(reason_parts)
    
    def create_assignment(
        self,
        ticket: Ticket,
        match_result: MatchResult
    ) -> Assignment:
        """
        Create an assignment record.
        
        Args:
            ticket: Ticket to assign
            match_result: Result from engineer matching
            
        Returns:
            Created Assignment object
        """
        assignment = Assignment(
            ticket_id=ticket.id,
            engineer_id=match_result.engineer_id,
            assigned_category=ticket.ml_category,
            assigned_department=match_result.department_name,
            assignment_method=match_result.assignment_method,
            assignment_reason=match_result.assignment_reason,
            matched_skills=json.dumps(match_result.matched_skills),
            skill_match_score=match_result.skill_match_score,
            delegation_level=match_result.delegation_level,
            is_manual_override=False
        )
        
        # Update ticket
        ticket.assigned_engineer_id = match_result.engineer_id

        # NOTE: No current_ticket_count to update - load is computed dynamically

        self.db.add(assignment)
        self.db.flush()  # Flush — caller owns the commit boundary

        log_audit(
            action="TICKET_ASSIGNED",
            actor_type="ASSIGNMENT_ENGINE",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Assigned to engineer {match_result.engineer_id} (delegation: {match_result.delegation_level}): {match_result.assignment_reason}"
        )

        return assignment


def get_matcher(db: Session) -> EngineerMatcher:
    """Get an EngineerMatcher instance."""
    return EngineerMatcher(db)
