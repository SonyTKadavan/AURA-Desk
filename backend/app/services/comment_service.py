"""
Comment Service
Business logic for ticket comments and file attachments.
"""

import os
import uuid
import shutil
from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import UploadFile, HTTPException, status

from app.models import Ticket, User, UserRole, Engineer, Comment
from app.core.logging import log_audit, logger

# Upload directory for attachments
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads")


class CommentService:
    """Service for comment and attachment operations."""

    def __init__(self, db: Session):
        self.db = db

    def get_comments(self, ticket: Ticket, user: User) -> List[dict]:
        """
        Get all comments for a ticket.
        Users see only non-internal comments; Engineers/Admin see all.
        """
        query = self.db.query(Comment).filter(Comment.ticket_id == ticket.id)

        if user.role == UserRole.USER:
            query = query.filter(Comment.is_internal == False)

        comments = query.order_by(Comment.created_at.asc()).all()

        result = []
        for c in comments:
            commenter = self.db.query(User).filter(User.id == c.user_id).first()
            result.append({
                "id": c.id,
                "ticket_id": ticket.ticket_id,
                "user_id": c.user_id,
                "user_name": commenter.name if commenter else "Unknown",
                "user_role": commenter.role.value if commenter else "USER",
                "content": c.content,
                "attachment_filename": c.attachment_filename,
                "attachment_path": c.attachment_path,
                "is_internal": c.is_internal,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            })

        return result

    def add_comment(
        self,
        ticket: Ticket,
        user: User,
        content: str,
        is_internal: bool = False,
        attachment_filename: str = None,
        attachment_path: str = None,
    ) -> dict:
        """
        Add a comment to a ticket.
        """
        if not content.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Comment content cannot be empty",
            )

        # Only engineers/admins can post internal notes
        if is_internal and user.role == UserRole.USER:
            is_internal = False

        comment = Comment(
            ticket_id=ticket.id,
            user_id=user.id,
            content=content.strip(),
            attachment_filename=attachment_filename,
            attachment_path=attachment_path,
            is_internal=is_internal,
        )

        self.db.add(comment)
        self.db.commit()
        self.db.refresh(comment)

        log_audit(
            action="COMMENT_ADDED",
            actor_type="USER",
            resource_type="TICKET",
            resource_id=ticket.ticket_id,
            details=f"Comment added (internal={is_internal})",
            actor_id=user.id,
        )

        return {
            "id": comment.id,
            "ticket_id": ticket.ticket_id,
            "user_id": user.id,
            "user_name": user.name,
            "user_role": user.role.value,
            "content": comment.content,
            "attachment_filename": comment.attachment_filename,
            "attachment_path": comment.attachment_path,
            "is_internal": comment.is_internal,
            "created_at": comment.created_at.isoformat() if comment.created_at else None,
        }

    def save_attachment(self, file: UploadFile, ticket_id: str) -> dict:
        """
        Save an uploaded file to disk and return file info.
        """
        os.makedirs(UPLOAD_DIR, exist_ok=True)

        # Generate unique filename to avoid collisions
        ext = os.path.splitext(file.filename)[1] if file.filename else ""
        unique_name = f"{ticket_id}_{uuid.uuid4().hex[:8]}{ext}"
        file_path = os.path.join(UPLOAD_DIR, unique_name)

        try:
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
        except Exception as e:
            logger.error(f"Failed to save attachment: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to save attachment",
            )

        logger.info(f"Attachment saved: {unique_name} for ticket {ticket_id}")

        return {
            "filename": file.filename,
            "saved_as": unique_name,
            "path": file_path,
        }
