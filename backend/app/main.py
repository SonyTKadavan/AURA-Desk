"""
AURA Desk - Main Application
AI-Assisted Unified Resolution & Assignment Desk

FastAPI application entry point.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging import logger
from app.db.session import init_db
from app.db.init_db import create_tables, seed_initial_data, SessionLocal
from app.api import auth, tickets, kb, assignment, users, admin
from app.ml.classifier import get_classifier
from app.kb.retriever import get_retriever


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan events.
    Runs startup and shutdown logic.
    """
    # Startup
    logger.info("=" * 60)
    logger.info("AURA Desk Starting Up")
    logger.info("=" * 60)
    
    # Initialize database
    logger.info("Initializing database...")
    create_tables()
    
    # Seed initial data if needed
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    
    # Load ML models
    logger.info("Loading ML models...")
    classifier = get_classifier()
    if classifier.load_models():
        logger.info(f"ML models loaded. Categories: {classifier.categories}")
    else:
        logger.warning("ML models not found. Run train_ml_model.py first.")
    
    # Load KB index
    logger.info("Loading KB index...")
    retriever = get_retriever()
    if retriever.load_index():
        logger.info(f"KB index loaded with {retriever.index.ntotal} documents")
    else:
        logger.warning("KB index not found. Run rebuild_kb_embeddings.py first.")
    
    logger.info("=" * 60)
    logger.info("AURA Desk Ready")
    logger.info("=" * 60)
    
    yield
    
    # Shutdown
    logger.info("AURA Desk Shutting Down")


# Create FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    description="""
    AURA Desk - AI-Assisted Unified Resolution & Assignment Desk
    
    An AI-assisted internal helpdesk system that:
    - Uses ML to understand tickets (category + priority classification)
    - Uses rules to assign ownership (deterministic, explainable)
    - Uses semantic search (RAG) for self-service resolution
    - Keeps humans in control at all times
    
    ## Key Features
    
    - **Ticket Management**: Create, track, and resolve support tickets
    - **Self-Service**: KB-powered suggestions with LLM summarization
    - **ML Classification**: Automatic category and priority prediction
    - **Rule-Based Assignment**: Deterministic engineer matching
    - **Admin Governance**: Full control over AI behavior and rules
    - **Audit Trail**: Complete logging of all actions
    """,
    version=settings.APP_VERSION,
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api/v1")
app.include_router(tickets.router, prefix="/api/v1")
app.include_router(kb.router, prefix="/api/v1")
app.include_router(assignment.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")


@app.get("/")
def root():
    """Root endpoint with API information."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": "AI-Assisted Unified Resolution & Assignment Desk",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health")
async def health_check():
    """
    Health check endpoint.
    Returns status of all system components.
    """
    from app.services.kb_service import KBService
    from app.services.ml_service import MLService
    
    ml_service = MLService()
    kb_service = KBService()
    
    ml_ready = ml_service.is_ready()
    kb_ready = kb_service.load_index()
    llm_available = await kb_service.check_llm_health()
    
    overall_status = "healthy" if all([ml_ready, kb_ready]) else "degraded"
    
    return {
        "status": overall_status,
        "components": {
            "database": "connected",
            "ml_models": "loaded" if ml_ready else "not_loaded",
            "kb_index": "loaded" if kb_ready else "not_loaded",
            "llm_ollama": "available" if llm_available else "unavailable"
        },
        "version": settings.APP_VERSION
    }


# Error handlers
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled errors."""
    logger.error(f"Unhandled exception: {exc}")
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )
