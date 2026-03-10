"""
Authentication Service
Handles user authentication, registration, and session management.
"""

from typing import Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.user import User, UserRole
from app.core.security import verify_password, get_password_hash, create_access_token, TokenResponse
from app.core.logging import log_audit


class AuthService:
    """Service for authentication operations."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def authenticate_user(self, email: str, password: str) -> Optional[User]:
        """
        Authenticate a user by email and password.
        
        Args:
            email: User's email address
            password: Plain text password
            
        Returns:
            User object if authenticated, None otherwise
        """
        user = self.db.query(User).filter(User.email == email).first()
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user
    
    def login(self, email: str, password: str) -> TokenResponse:
        """
        Login a user and return JWT token.
        
        Args:
            email: User's email address
            password: Plain text password
            
        Returns:
            TokenResponse with access token
            
        Raises:
            HTTPException: If credentials are invalid
        """
        user = self.authenticate_user(email, password)
        if not user:
            log_audit(
                action="LOGIN_FAILED",
                actor_type="SYSTEM",
                resource_type="USER",
                details=f"Failed login attempt for email: {email}"
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password"
            )
        
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is disabled"
            )
        
        access_token = create_access_token(user)
        
        log_audit(
            action="LOGIN_SUCCESS",
            actor_type="USER",
            resource_type="USER",
            resource_id=str(user.id),
            actor_id=user.id
        )
        
        from app.core.config import settings
        
        # Get department for engineers
        department_name = None
        if user.role in [UserRole.ENGINEER, UserRole.TECH_LEAD]:
            from app.models.engineer import Engineer
            engineer = self.db.query(Engineer).filter(Engineer.user_id == user.id).first()
            if engineer and engineer.department:
                department_name = engineer.department.name
        
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user={
                "id": user.id,
                "email": user.email,
                "name": user.name,
                "role": user.role.value,
                "is_temp_password": user.is_temp_password,
                "department": department_name
            }
        )
    
    def register_user(self, email: str, name: str, password: str) -> User:
        """
        Register a new end user.
        
        Args:
            email: User's email address
            name: User's full name
            password: Plain text password
            
        Returns:
            Created User object
            
        Raises:
            HTTPException: If email already exists
        """
        existing = self.db.query(User).filter(User.email == email).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        user = User(
            email=email,
            name=name,
            hashed_password=get_password_hash(password),
            role=UserRole.USER,
            is_active=True,
            is_temp_password=False
        )
        
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        
        log_audit(
            action="USER_REGISTERED",
            actor_type="SYSTEM",
            resource_type="USER",
            resource_id=str(user.id)
        )
        
        return user
    
    def change_password(self, user: User, current_password: str, new_password: str) -> bool:
        """
        Change a user's password.
        
        Args:
            user: User object
            current_password: Current plain text password
            new_password: New plain text password
            
        Returns:
            True if password changed successfully
            
        Raises:
            HTTPException: If current password is incorrect
        """
        if not verify_password(current_password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect"
            )
        
        user.hashed_password = get_password_hash(new_password)
        user.is_temp_password = False
        self.db.commit()
        
        log_audit(
            action="PASSWORD_CHANGED",
            actor_type="USER",
            resource_type="USER",
            resource_id=str(user.id),
            actor_id=user.id
        )
        
        return True
    
    def get_user_by_id(self, user_id: int) -> Optional[User]:
        """Get user by ID."""
        return self.db.query(User).filter(User.id == user_id).first()
    
    def get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email."""
        return self.db.query(User).filter(User.email == email).first()
