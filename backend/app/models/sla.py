"""
SLA Policy Model
Defines SLA response and resolution time targets per priority level.
"""

from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
from datetime import datetime

from app.db.session import Base
from app.models.ticket import TicketPriority


class SLAPolicy(Base):
    """
    SLA Policy entity defining time targets per priority.
    
    Exactly one policy per priority level (DB-enforced uniqueness).
    Used to calculate SLA deadlines when tickets are assigned.
    
    NOTE: This is infrastructure only. SLA breach detection and
    escalation are NOT implemented in this phase.
    """
    __tablename__ = "sla_policies"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Priority level - UNIQUE constraint ensures one row per priority
    priority = Column(
        SQLEnum(TicketPriority),
        unique=True,
        nullable=False,
        index=True
    )
    
    # Time targets in minutes
    response_time_minutes = Column(Integer, nullable=False)
    resolution_time_minutes = Column(Integer, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Track who last modified the policy
    updated_by = Column(Integer, ForeignKey('users.id'), nullable=True)
    
    # Relationships
    updated_by_user = relationship("User", foreign_keys=[updated_by])
    
    def __repr__(self) -> str:
        return (
            f"<SLAPolicy(priority={self.priority.value}, "
            f"response={self.response_time_minutes}m, "
            f"resolution={self.resolution_time_minutes}m)>"
        )
