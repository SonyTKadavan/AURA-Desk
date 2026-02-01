"""
Users API
User management endpoints.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from datetime import datetime

from app.db.session import get_db
from app.core.security import get_current_user, require_roles, get_password_hash
from app.models import User, UserRole, Engineer, Department, Skill
from app.core.logging import log_audit

router = APIRouter(prefix="/users", tags=["Users"])


class CreateEngineerRequest(BaseModel):
    """Create engineer request."""
    email: EmailStr
    name: str
    password: str
    department_id: int
    skill_ids: List[int] = []
    max_tickets: int = 10


class UserResponse(BaseModel):
    """User response schema."""
    id: int
    email: str
    name: str
    role: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class EngineerDetailResponse(BaseModel):
    """Engineer detail response."""
    id: int
    user_id: int
    email: str
    name: str
    department_id: int
    department_name: str
    skills: List[str]
    current_ticket_count: int
    max_tickets: int
    is_available: bool
    created_at: datetime


class DepartmentResponse(BaseModel):
    """Department response."""
    id: int
    name: str
    description: Optional[str]
    engineer_count: int


class SkillResponse(BaseModel):
    """Skill response."""
    id: int
    name: str
    description: Optional[str]


@router.get("", response_model=List[UserResponse])
def get_users(
    role: Optional[str] = None,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get all users. Admin only."""
    query = db.query(User)
    
    if role:
        try:
            role_filter = UserRole(role)
            query = query.filter(User.role == role_filter)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid role. Valid values: {[r.value for r in UserRole]}"
            )
    
    users = query.order_by(User.created_at.desc()).all()
    
    return [
        UserResponse(
            id=u.id,
            email=u.email,
            name=u.name,
            role=u.role.value,
            is_active=u.is_active,
            created_at=u.created_at
        )
        for u in users
    ]


@router.get("/engineers", response_model=List[EngineerDetailResponse])
def get_engineers(
    department_id: Optional[int] = None,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.TECH_LEAD])),
    db: Session = Depends(get_db)
):
    """Get all engineers with details."""
    query = db.query(Engineer)
    
    if department_id:
        query = query.filter(Engineer.department_id == department_id)
    
    engineers = query.all()
    
    return [
        EngineerDetailResponse(
            id=eng.id,
            user_id=eng.user_id,
            email=eng.user.email,
            name=eng.user.name,
            department_id=eng.department_id,
            department_name=eng.department.name,
            skills=[s.name for s in eng.skills],
            current_ticket_count=eng.current_ticket_count,
            max_tickets=eng.max_tickets,
            is_available=eng.is_available,
            created_at=eng.created_at
        )
        for eng in engineers
    ]


@router.post("/engineers", response_model=EngineerDetailResponse, status_code=status.HTTP_201_CREATED)
def create_engineer(
    request: CreateEngineerRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Create a new engineer. Admin only."""
    # Check if email exists
    existing = db.query(User).filter(User.email == request.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Check department exists
    department = db.query(Department).filter(Department.id == request.department_id).first()
    if not department:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Department not found"
        )
    
    # Create user
    user = User(
        email=request.email,
        name=request.name,
        hashed_password=get_password_hash(request.password),
        role=UserRole.ENGINEER,
        is_active=True,
        is_temp_password=True
    )
    db.add(user)
    db.flush()
    
    # Create engineer profile
    engineer = Engineer(
        user_id=user.id,
        department_id=request.department_id,
        is_available=True,
        max_tickets=request.max_tickets,
        current_ticket_count=0
    )
    db.add(engineer)
    db.flush()
    
    # Add skills
    if request.skill_ids:
        skills = db.query(Skill).filter(Skill.id.in_(request.skill_ids)).all()
        engineer.skills = skills
    
    db.commit()
    db.refresh(engineer)
    
    log_audit(
        action="ENGINEER_CREATED",
        actor_type="USER",
        resource_type="ENGINEER",
        resource_id=str(engineer.id),
        actor_id=current_user.id
    )
    
    return EngineerDetailResponse(
        id=engineer.id,
        user_id=engineer.user_id,
        email=user.email,
        name=user.name,
        department_id=engineer.department_id,
        department_name=department.name,
        skills=[s.name for s in engineer.skills],
        current_ticket_count=engineer.current_ticket_count,
        max_tickets=engineer.max_tickets,
        is_available=engineer.is_available,
        created_at=engineer.created_at
    )


@router.get("/departments", response_model=List[DepartmentResponse])
def get_departments(
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.TECH_LEAD])),
    db: Session = Depends(get_db)
):
    """Get all departments."""
    departments = db.query(Department).all()
    
    return [
        DepartmentResponse(
            id=d.id,
            name=d.name,
            description=d.description,
            engineer_count=len(d.engineers)
        )
        for d in departments
    ]


@router.get("/skills", response_model=List[SkillResponse])
def get_skills(
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Get all available skills."""
    skills = db.query(Skill).all()
    
    return [
        SkillResponse(
            id=s.id,
            name=s.name,
            description=s.description
        )
        for s in skills
    ]


@router.patch("/engineers/{engineer_id}/availability")
def update_engineer_availability(
    engineer_id: int,
    is_available: bool,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db)
):
    """Update engineer availability."""
    engineer = db.query(Engineer).filter(Engineer.id == engineer_id).first()
    
    if not engineer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Engineer not found"
        )
    
    engineer.is_available = is_available
    db.commit()
    
    log_audit(
        action="ENGINEER_AVAILABILITY_UPDATED",
        actor_type="USER",
        resource_type="ENGINEER",
        resource_id=str(engineer_id),
        details=f"Availability set to: {is_available}",
        actor_id=current_user.id
    )
    
    return {"message": f"Engineer availability updated to {is_available}"}
