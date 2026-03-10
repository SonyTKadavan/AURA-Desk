"""
Comments API
Ticket comments, replies, and file attachment endpoints.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime
import os

from app.db.session import get_db
from app.services.ticket_service import TicketService
from app.services.comment_service import CommentService, UPLOAD_DIR
from app.core.security import get_current_user
from app.models import User, UserRole, Engineer

router = APIRouter(prefix="/tickets", tags=["Comments"])


# Schemas
class AddCommentRequest(BaseModel):
    """Add comment request body."""
    content: str
    is_internal: bool = False


class CommentResponse(BaseModel):
    """Comment response schema."""
    id: int
    ticket_id: str
    user_id: int
    user_name: str
    user_role: str
    content: str
    attachment_filename: Optional[str] = None
    attachment_path: Optional[str] = None
    is_internal: bool
    created_at: Optional[str] = None


class AttachmentUploadResponse(BaseModel):
    """Attachment upload response."""
    filename: str
    saved_as: str
    message: str


def _validate_ticket_access(ticket_id: str, user: User, db: Session):
    """Validate user has access to the ticket. Returns the ticket."""
    ticket_service = TicketService(db)
    ticket = ticket_service.get_ticket_by_id(ticket_id)

    if not ticket:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found",
        )

    # Users can only access their own tickets
    if user.role == UserRole.USER and ticket.created_by != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    # Engineers can only access their assigned tickets
    if user.role == UserRole.ENGINEER:
        engineer = db.query(Engineer).filter(Engineer.user_id == user.id).first()
        if not engineer or ticket.assigned_engineer_id != engineer.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied",
            )

    return ticket


@router.get("/{ticket_id}/comments", response_model=List[CommentResponse])
def get_comments(
    ticket_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get all comments for a ticket."""
    ticket = _validate_ticket_access(ticket_id, current_user, db)
    comment_service = CommentService(db)
    comments = comment_service.get_comments(ticket, current_user)
    return comments


@router.post("/{ticket_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
def add_comment(
    ticket_id: str,
    request: AddCommentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add a text comment to a ticket."""
    ticket = _validate_ticket_access(ticket_id, current_user, db)
    comment_service = CommentService(db)
    comment = comment_service.add_comment(
        ticket=ticket,
        user=current_user,
        content=request.content,
        is_internal=request.is_internal,
    )
    return comment


@router.post("/{ticket_id}/comments/with-attachment", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
def add_comment_with_attachment(
    ticket_id: str,
    content: str = Form(...),
    is_internal: bool = Form(False),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add a comment with a file attachment."""
    ticket = _validate_ticket_access(ticket_id, current_user, db)
    comment_service = CommentService(db)

    # Save file
    file_info = comment_service.save_attachment(file, ticket_id)

    # Create comment with attachment
    comment = comment_service.add_comment(
        ticket=ticket,
        user=current_user,
        content=content,
        is_internal=is_internal,
        attachment_filename=file_info["filename"],
        attachment_path=file_info["saved_as"],
    )
    return comment


@router.post("/{ticket_id}/attachments", response_model=AttachmentUploadResponse, status_code=status.HTTP_201_CREATED)
def upload_attachment(
    ticket_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a file attachment for a ticket (standalone, without comment)."""
    ticket = _validate_ticket_access(ticket_id, current_user, db)
    comment_service = CommentService(db)
    file_info = comment_service.save_attachment(file, ticket_id)

    # Also update ticket's attachment_path if it's the first attachment
    if not ticket.attachment_path:
        ticket.attachment_path = file_info["saved_as"]
        db.commit()

    return AttachmentUploadResponse(
        filename=file_info["filename"],
        saved_as=file_info["saved_as"],
        message="File uploaded successfully",
    )


@router.get("/attachments/{filename}")
def download_attachment(
    filename: str,
    current_user: User = Depends(get_current_user),
):
    """Download an attachment file."""
    file_path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found",
        )
    return FileResponse(file_path, filename=filename)
