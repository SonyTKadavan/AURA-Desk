"""
Audit Model
Comprehensive audit logging for all system actions.
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from datetime import datetime

from app.db.session import Base


class AuditLog(Base):
    """
    Audit log entity for tracking all system actions.
    Required for explainability and governance.
    """
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    
    # Actor information
    actor_id = Column(Integer, ForeignKey('users.id'), nullable=True)  # Null for system actions
    actor_type = Column(String(50), nullable=False)  # "USER", "SYSTEM", "ML", "ASSIGNMENT_ENGINE"
    
    # Action details
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(50), nullable=False)  # "TICKET", "USER", "ASSIGNMENT", "CONFIG"
    resource_id = Column(String(50), nullable=True)
    
    # Detailed information
    details = Column(Text, nullable=True)  # JSON string with action-specific details
    reason = Column(Text, nullable=True)
    
    # Context
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(String(255), nullable=True)
    
    def __repr__(self) -> str:
        return f"<AuditLog(id={self.id}, action='{self.action}', timestamp={self.timestamp})>"


class CategoryDepartmentMapping(Base):
    """
    Admin-defined mapping between ML categories and departments.
    Used by the rule-based assignment engine.
    """
    __tablename__ = "category_department_mappings"
    
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(100), unique=True, nullable=False)
    department_id = Column(Integer, ForeignKey('departments.id'), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    def __repr__(self) -> str:
        return f"<CategoryDepartmentMapping(category='{self.category}', department_id={self.department_id})>"


class SystemConfig(Base):
    """
    System configuration storage for admin-governed settings.
    """
    __tablename__ = "system_config"
    
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text, nullable=False)
    description = Column(String(255), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    updated_by = Column(Integer, ForeignKey('users.id'), nullable=True)
    
    def __repr__(self) -> str:
        return f"<SystemConfig(key='{self.key}', value='{self.value}')>"
