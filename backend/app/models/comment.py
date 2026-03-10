"""
Comment Model
Ticket comments for two-way communication between users and engineers.
"""

from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime

from app.db.session import Base


class Comment(Base):
    """
    Comment entity for ticket conversations.
    Supports text messages and optional file attachments.
    """
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    content = Column(Text, nullable=False)
    attachment_filename = Column(String(500), nullable=True)
    attachment_path = Column(String(500), nullable=True)
    is_internal = Column(Boolean, default=False, nullable=False)  # Internal notes (engineer-only)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    ticket = relationship("Ticket", back_populates="comments")
    user = relationship("User", backref="comments")

    def __repr__(self) -> str:
        return f"<Comment(id={self.id}, ticket_id={self.ticket_id}, user_id={self.user_id})>"
