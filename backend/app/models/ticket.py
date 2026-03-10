"""
Ticket Model
Core ticket entity with classification and status tracking.
"""

from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Float, Enum as SQLEnum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from app.db.session import Base


class TicketStatus(str, enum.Enum):
    """Ticket lifecycle states."""
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    WAITING = "WAITING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class TicketPriority(str, enum.Enum):
    """Ticket priority levels."""
    LOW = "Low"
    MEDIUM = "Medium"
    CRITICAL = "Critical"


class Ticket(Base):
    """
    Ticket entity representing user-submitted issues.
    Contains ML classification results and assignment info.
    """
    __tablename__ = "tickets"
    
    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(String(20), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    attachment_path = Column(String(500), nullable=True)
    
    # Status tracking
    status = Column(SQLEnum(TicketStatus), default=TicketStatus.OPEN, nullable=False)
    
    # ML Classification results (populated after classification)
    ml_category = Column(String(100), nullable=True)
    ml_priority = Column(SQLEnum(TicketPriority), nullable=True)
    ml_category_confidence = Column(Float, nullable=True)
    ml_priority_confidence = Column(Float, nullable=True)
    ml_final_confidence = Column(Float, nullable=True)
    is_ml_classified = Column(Boolean, default=False, nullable=False)
    
    # Self-service tracking
    self_service_attempted = Column(Boolean, default=False, nullable=False)
    self_service_resolved = Column(Boolean, default=False, nullable=False)
    
    # Admin review (for low confidence tickets)
    requires_admin_review = Column(Boolean, default=False, nullable=False)
    admin_reviewed = Column(Boolean, default=False, nullable=False)
    admin_reviewer_id = Column(Integer, ForeignKey('users.id'), nullable=True)
    
    # Resolution
    resolution_summary = Column(Text, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    
    # Ownership
    created_by = Column(Integer, ForeignKey('users.id'), nullable=False)
    assigned_engineer_id = Column(Integer, ForeignKey('engineers.id'), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # SLA Tracking (Phase 1 - Foundation Only)
    # NOTE: These fields are set when ticket is assigned. No auto-breach detection.
    # No triggers. No background jobs. Assignment logic unaffected.
    sla_response_due_at = Column(DateTime, nullable=True)
    sla_resolution_due_at = Column(DateTime, nullable=True)
    sla_response_breached = Column(Boolean, default=False, nullable=False)
    sla_resolution_breached = Column(Boolean, default=False, nullable=False)
    escalated = Column(Boolean, default=False, nullable=False)
    escalated_at = Column(DateTime, nullable=True)
    
    # Relationships
    created_by_user = relationship("User", back_populates="tickets", foreign_keys=[created_by])
    admin_reviewer = relationship("User", foreign_keys=[admin_reviewer_id])
    assigned_engineer = relationship("Engineer", backref="assigned_tickets")
    assignment = relationship("Assignment", back_populates="ticket", uselist=False)
    comments = relationship("Comment", back_populates="ticket", order_by="Comment.created_at")
    
    def __repr__(self) -> str:
        return f"<Ticket(id={self.id}, ticket_id='{self.ticket_id}', status={self.status})>"
