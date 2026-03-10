"""
Assignment Model
Tracks ticket assignments with full explainability.
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Float, Boolean
from sqlalchemy.orm import relationship
from datetime import datetime

from app.db.session import Base


class Assignment(Base):
    """
    Assignment entity tracking engineer-ticket assignments.
    Stores assignment reasoning for explainability.
    """
    __tablename__ = "assignments"
    
    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(Integer, ForeignKey('tickets.id'), unique=True, nullable=False)
    engineer_id = Column(Integer, ForeignKey('engineers.id'), nullable=False)
    
    # Assignment reasoning (for explainability)
    assigned_category = Column(String(100), nullable=False)
    assigned_department = Column(String(100), nullable=False)
    assignment_method = Column(String(50), nullable=False)  # "skill_match", "load_balance", "round_robin", "manual"
    assignment_reason = Column(Text, nullable=False)
    
    # Delegation level for authority tracking
    # Values: SYSTEM, ADMIN_OVERRIDE, TECH_LEAD_OVERRIDE
    delegation_level = Column(String(50), default="SYSTEM", nullable=False)
    
    # Skill matching details
    matched_skills = Column(String(500), nullable=True)  # JSON array of matched skills
    skill_match_score = Column(Float, nullable=True)
    
    # Timing
    assigned_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Manual override tracking
    is_manual_override = Column(Boolean, default=False, nullable=False)
    override_by = Column(Integer, ForeignKey('users.id'), nullable=True)
    override_reason = Column(Text, nullable=True)
    
    # Relationships
    ticket = relationship("Ticket", back_populates="assignment")
    engineer = relationship("Engineer", back_populates="assignments")
    override_user = relationship("User", foreign_keys=[override_by])
    
    def __repr__(self) -> str:
        return f"<Assignment(id={self.id}, ticket_id={self.ticket_id}, engineer_id={self.engineer_id}, delegation={self.delegation_level})>"
