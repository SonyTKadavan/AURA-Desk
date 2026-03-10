"""
Public Config API
Exposes non-sensitive system configuration values to any authenticated user.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.db.session import get_db
from app.core.security import get_current_user
from app.models import User, SystemConfig

router = APIRouter(prefix="/config", tags=["Config"])


class PublicConfigResponse(BaseModel):
    """Public (non-sensitive) system configuration values."""
    ml_confidence_threshold: float


@router.get("/public", response_model=PublicConfigResponse)
def get_public_config(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Return public system configuration values required by the UI.

    No role restriction — any authenticated user may call this.
    Raises 500 if a required config entry is missing or malformed,
    consistent with rules.py behaviour.
    """
    config = db.query(SystemConfig).filter(
        SystemConfig.key == "ml_confidence_threshold"
    ).first()

    if not config:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="ml_confidence_threshold is not configured in the system."
        )

    try:
        threshold = float(config.value)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Invalid ml_confidence_threshold value in configuration: '{config.value}'"
        )

    return PublicConfigResponse(ml_confidence_threshold=threshold)
