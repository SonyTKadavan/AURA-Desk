"""
Knowledge Base API
KB search and self-service resolution endpoints.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.db.session import get_db
from app.services.kb_service import KBService
from app.core.security import get_current_user
from app.models import User

router = APIRouter(prefix="/kb", tags=["Knowledge Base"])


class SearchRequest(BaseModel):
    """KB search request."""
    query: str
    top_k: Optional[int] = 3


class KBArticleResponse(BaseModel):
    """KB article response."""
    kb_id: str
    title: str
    problem: str
    resolution: str
    metadata: dict
    similarity_score: float


class SearchResponse(BaseModel):
    """KB search response with LLM summary."""
    kb_articles: List[dict]
    summary: Optional[str]
    llm_success: bool
    llm_error: Optional[str] = None


class KBStatsResponse(BaseModel):
    """KB statistics response."""
    total_documents: int
    index_loaded: bool
    index_size: int


@router.post("/search", response_model=SearchResponse)
async def search_kb(
    request: SearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Search the Knowledge Base for similar issues.
    
    Returns matching KB articles and an LLM-generated summary.
    
    - **query**: Search text (issue description)
    - **top_k**: Number of results to return (default: 3)
    """
    if not request.query.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query cannot be empty"
        )
    
    kb_service = KBService(db)
    result = await kb_service.get_suggestions(request.query, request.top_k)
    
    return SearchResponse(**result)


@router.get("/search-sync")
def search_kb_sync(
    query: str,
    top_k: int = 3,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Synchronous KB search endpoint.
    
    Use this if async endpoint has issues.
    """
    if not query.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Query cannot be empty"
        )
    
    kb_service = KBService(db)
    result = kb_service.get_suggestions_sync(query, top_k)
    
    return result


@router.get("/stats", response_model=KBStatsResponse)
def get_kb_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get Knowledge Base statistics."""
    kb_service = KBService(db)
    stats = kb_service.get_kb_stats()
    return KBStatsResponse(**stats)


@router.get("/health")
async def check_kb_health(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Check KB and LLM health status.
    
    Returns status of:
    - KB index
    - Ollama LLM
    """
    kb_service = KBService(db)
    
    # Check KB index
    kb_loaded = kb_service.load_index()
    
    # Check LLM
    llm_healthy = await kb_service.check_llm_health()
    
    return {
        "kb_index_loaded": kb_loaded,
        "llm_available": llm_healthy,
        "status": "healthy" if kb_loaded and llm_healthy else "degraded"
    }
