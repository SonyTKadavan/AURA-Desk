"""
Authentication API
Login, registration, and password management endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr

from app.db.session import get_db
from app.services.auth_service import AuthService
from app.core.security import get_current_user, TokenResponse
from app.models import User

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    """Login request schema."""
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    """User registration request schema."""
    email: EmailStr
    name: str
    password: str


class ChangePasswordRequest(BaseModel):
    """Change password request schema."""
    current_password: str
    new_password: str


class UserResponse(BaseModel):
    """User response schema."""
    id: int
    email: str
    name: str
    role: str
    is_active: bool
    is_temp_password: bool
    department: str | None = None
    
    class Config:
        from_attributes = True


@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)):
    """
    Authenticate user and return JWT token.
    
    - **email**: User's email address
    - **password**: User's password
    """
    auth_service = AuthService(db)
    return auth_service.login(request.email, request.password)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    """
    Register a new end user account.
    
    - **email**: Unique email address
    - **name**: Full name
    - **password**: Password (min 6 characters)
    """
    if len(request.password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password must be at least 6 characters"
        )
    
    auth_service = AuthService(db)
    user = auth_service.register_user(
        email=request.email,
        name=request.name,
        password=request.password
    )
    
    return UserResponse(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role.value,
        is_active=user.is_active,
        is_temp_password=user.is_temp_password
    )


@router.get("/me", response_model=UserResponse)
def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get current authenticated user's information."""
    from app.models.user import UserRole
    department_name = None
    if current_user.role in [UserRole.ENGINEER, UserRole.TECH_LEAD]:
        from app.models.engineer import Engineer
        engineer = db.query(Engineer).filter(Engineer.user_id == current_user.id).first()
        if engineer and engineer.department:
            department_name = engineer.department.name
    
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        name=current_user.name,
        role=current_user.role.value,
        is_active=current_user.is_active,
        is_temp_password=current_user.is_temp_password,
        department=department_name
    )


@router.post("/change-password")
def change_password(
    request: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Change current user's password.
    
    - **current_password**: Current password
    - **new_password**: New password (min 6 characters)
    """
    if len(request.new_password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be at least 6 characters"
        )
    
    auth_service = AuthService(db)
    auth_service.change_password(
        user=current_user,
        current_password=request.current_password,
        new_password=request.new_password
    )
    
    return {"message": "Password changed successfully"}
