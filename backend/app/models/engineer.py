"""
Engineer Model
Extends user with engineer-specific attributes for assignment.
"""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Table
from sqlalchemy.orm import relationship
from datetime import datetime

from app.db.session import Base


# Association table for engineer skills (many-to-many)
engineer_skills = Table(
    'engineer_skills',
    Base.metadata,
    Column('engineer_id', Integer, ForeignKey('engineers.id'), primary_key=True),
    Column('skill_id', Integer, ForeignKey('skills.id'), primary_key=True)
)


class Skill(Base):
    """
    Skill entity representing engineer capabilities.
    Used for skill-based ticket matching.
    """
    __tablename__ = "skills"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    engineers = relationship("Engineer", secondary=engineer_skills, back_populates="skills")
    
    def __repr__(self) -> str:
        return f"<Skill(id={self.id}, name='{self.name}')>"


class Department(Base):
    """
    Department entity for organizing engineers.
    Categories are mapped to departments for assignment.
    """
    __tablename__ = "departments"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    engineers = relationship("Engineer", back_populates="department")
    
    def __repr__(self) -> str:
        return f"<Department(id={self.id}, name='{self.name}')>"


class Engineer(Base):
    """
    Engineer entity with department and skill associations.
    Used by the rule-based assignment engine.
    
    NOTE: Load (active ticket count) is computed dynamically, not stored.
    """
    __tablename__ = "engineers"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), unique=True, nullable=False)
    department_id = Column(Integer, ForeignKey('departments.id'), nullable=False)
    is_available = Column(Boolean, default=True, nullable=False)
    max_tickets = Column(Integer, default=10, nullable=False)
    # REMOVED: current_ticket_count - now computed dynamically
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    user = relationship("User", backref="engineer_profile")
    department = relationship("Department", back_populates="engineers")
    skills = relationship("Skill", secondary=engineer_skills, back_populates="engineers")
    assignments = relationship("Assignment", back_populates="engineer")
    
    def __repr__(self) -> str:
        return f"<Engineer(id={self.id}, user_id={self.user_id}, department_id={self.department_id})>"


class AssignmentPointer(Base):
    """
    Tracks last assigned engineer per department for true round-robin.
    DB-backed deterministic pointer for fair assignment rotation.
    """
    __tablename__ = "assignment_pointers"
    
    id = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey('departments.id'), unique=True, nullable=False)
    last_assigned_engineer_id = Column(Integer, ForeignKey('engineers.id'), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    department = relationship("Department")
    last_assigned_engineer = relationship("Engineer")
    
    def __repr__(self) -> str:
        return f"<AssignmentPointer(department_id={self.department_id}, last_engineer_id={self.last_assigned_engineer_id})>"
