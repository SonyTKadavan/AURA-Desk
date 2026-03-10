"""
KB Article Model
Tracks Knowledge Base articles approved by admin from resolved tickets.
"""

from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Enum as SQLEnum
from datetime import datetime
import enum

from app.db.session import Base


class KBArticleStatus(str, enum.Enum):
    """KB article lifecycle states."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class KBArticle(Base):
    """
    KB Article entity.
    Created when admin approves a resolved ticket's resolution for the Knowledge Base.
    """
    __tablename__ = "kb_articles"

    id = Column(Integer, primary_key=True, index=True)
    kb_id = Column(String(20), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    problem = Column(Text, nullable=False)
    resolution = Column(Text, nullable=False)
    category = Column(String(100), nullable=True)
    tags = Column(String(500), nullable=True)  # comma-separated

    # Source ticket link
    source_ticket_id = Column(String(20), nullable=True)

    # Approval tracking
    status = Column(SQLEnum(KBArticleStatus), default=KBArticleStatus.PENDING, nullable=False)
    approved_by = Column(Integer, ForeignKey('users.id'), nullable=True)
    approved_at = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<KBArticle(id={self.id}, kb_id='{self.kb_id}', status={self.status})>"
