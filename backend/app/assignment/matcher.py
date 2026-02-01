"""
Assignment Matcher Module
Rule-based engineer assignment with skill matching and load balancing.
NO ML or LLM involved - purely deterministic.
"""

from typing import Optional, List, Dict, Any, Set
from dataclasses import dataclass
from sqlalchemy.orm import Session
import json
import re

from app.models import Engineer, Department, Skill, Assignment, Ticket, CategoryDepartmentMapping
from app.assignment.rules import AssignmentRules
from app.core.logging import logger, log_audit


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
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "engineer_id": self.engineer_id,
            "engineer_name": self.engineer_name,
            "department_name": self.department_name,
            "assignment_method": self.assignment_method,
            "assignment_reason": self.assignment_reason,
            "matched_skills": self.matched_skills,
            "skill_match_score": self.skill_match_score
        }


class EngineerMatcher:
    """
    Rule-based engineer matching for ticket assignment.
    
    Assignment flow:
    1. Get department from category mapping
    2. Find eligible engineers in department
    3. Match skills from ticket keywords
    4. Select based on strategy (load balance / round robin)
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.rules = AssignmentRules(db)
    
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
        
        # Step 2: Get eligible engineers
        eligible_engineers = self._get_eligible_engineers(department_id)
        if not eligible_engineers:
            logger.warning(f"No eligible engineers in department: {department.name}")
            return None
        
        # Step 3: Extract keywords and match skills
        keywords = self._extract_keywords(ticket_text)
        engineer_scores = []
        
        for eng in eligible_engineers:
            skill_names = {skill.name.lower() for skill in eng.skills}
            matched = keywords.intersection(skill_names)
            score = len(matched) / max(len(skill_names), 1) if skill_names else 0
            engineer_scores.append({
                "engineer": eng,
                "matched_skills": list(matched),
                "score": score
            })
        
        # Step 4: Select engineer based on strategy
        strategy = self.rules.get_assignment_strategy()
        selected = self._select_engineer(engineer_scores, strategy)
        
        if not selected:
            return None
        
        eng = selected["engineer"]
        method = "skill_match" if selected["score"] > 0 else strategy
        
        reason = self._build_assignment_reason(
            category=category,
            department=department.name,
            method=method,
            matched_skills=selected["matched_skills"],
            current_load=eng.current_ticket_count
        )
        
        return MatchResult(
            engineer_id=eng.id,
            engineer_name=eng.user.name,
            department_name=department.name,
            assignment_method=method,
            assignment_reason=reason,
            matched_skills=selected["matched_skills"],
            skill_match_score=selected["score"]
        )
    
    def _get_eligible_engineers(self, department_id: int) -> List[Engineer]:
        """
        Get eligible engineers for assignment.
        
        Eligibility criteria (per PRD FR-5.2):
        - Belongs to mapped department
        - Is active/available
        - Has capacity (current < max tickets)
        """
        return self.db.query(Engineer).filter(
            Engineer.department_id == department_id,
            Engineer.is_available == True,
            Engineer.current_ticket_count < Engineer.max_tickets
        ).all()
    
    def _extract_keywords(self, text: str) -> Set[str]:
        """
        Extract keywords from ticket text for skill matching.
        Simple deterministic extraction.
        """
        # Common IT-related keywords to look for
        known_keywords = {
            'network', 'database', 'security', 'software', 'hardware',
            'cloud', 'analytics', 'integration', 'billing', 'crm',
            'server', 'login', 'password', 'access', 'performance',
            'error', 'crash', 'update', 'install', 'api', 'data'
        }
        
        # Extract words and normalize
        words = set(re.findall(r'\b[a-zA-Z]+\b', text.lower()))
        
        # Return intersection with known keywords
        return words.intersection(known_keywords)
    
    def _select_engineer(
        self,
        scored_engineers: List[Dict],
        strategy: str
    ) -> Optional[Dict]:
        """
        Select an engineer based on assignment strategy.
        
        Strategies (per PRD FR-5.4):
        - lowest_load: Choose engineer with fewest active tickets
        - round_robin: Rotate through engineers
        """
        if not scored_engineers:
            return None
        
        if strategy == "lowest_load":
            # Sort by: skill score (desc), then current load (asc)
            sorted_engs = sorted(
                scored_engineers,
                key=lambda x: (-x["score"], x["engineer"].current_ticket_count)
            )
            return sorted_engs[0]
        
        elif strategy == "round_robin":
            # For round robin, we'd need to track last assignment
            # For now, just use lowest load as fallback
            sorted_engs = sorted(
                scored_engineers,
                key=lambda x: x["engineer"].current_ticket_count
            )
            return sorted_engs[0]
        
        else:
            # Default to lowest load
            sorted_engs = sorted(
                scored_engineers,
                key=lambda x: x["engineer"].current_ticket_count
            )
            return sorted_engs[0]
    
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
            is_manual_override=False
        )
        
        # Update ticket
        ticket.assigned_engineer_id = match_result.engineer_id
        
        # Update engineer load
        engineer = self.db.query(Engineer).filter(
            Engineer.id == match_result.engineer_id
        ).first()
        if engineer:
            engineer.current_ticket_count += 1
        
        self.db.add(assignment)
        self.db.commit()
        self.db.refresh(assignment)
        
        log_audit(
            action="TICKET_ASSIGNED",
            actor_type="ASSIGNMENT_ENGINE",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Assigned to engineer {match_result.engineer_id}: {match_result.assignment_reason}"
        )
        
        return assignment


def get_matcher(db: Session) -> EngineerMatcher:
    """Get an EngineerMatcher instance."""
    return EngineerMatcher(db)
