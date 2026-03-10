"""
AURA Desk Configuration Module
Centralized configuration for the application using Pydantic Settings.

SECURITY REQUIREMENTS:
- AURA_JWT_SECRET environment variable MUST be set (min 32 chars)
- No hardcoded secrets in production
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator, Field
from functools import lru_cache
from typing import Optional
import os


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        extra="ignore"
    )
    
    # Application
    APP_NAME: str = "AURA Desk"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # Database
    DATABASE_URL: str = "sqlite:///./aura_desk.db"
    
    # JWT Authentication
    # SECURITY: JWT secret MUST be provided via AURA_JWT_SECRET environment variable
    # No hardcoded fallback - application will fail to start without it
    AURA_JWT_SECRET: str = Field(..., min_length=32)
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    @property
    def JWT_SECRET_KEY(self) -> str:
        """JWT secret key from environment variable."""
        return self.AURA_JWT_SECRET
    
    # ML Configuration
    ML_MODEL_PATH: str = "../models/ml_classifier.joblib"
    ML_VECTORIZER_PATH: str = "../models/tfidf_vectorizer.joblib"
    # OPTIMIZED: 0.38 threshold with Platt-calibrated models
    # Achieves ≥80% CLEAR auto-assign at large scale (70+ tickets)
    ML_CONFIDENCE_THRESHOLD: float = 0.38
    
    # Knowledge Base Configuration
    KB_DOCUMENTS_PATH: str = "../data/knowledge_base/kb_documents.json"
    KB_EMBEDDINGS_PATH: str = "../data/knowledge_base/embeddings"
    KB_INDEX_PATH: str = "../data/knowledge_base/embeddings/kb_index.faiss"
    KB_TOP_K_RESULTS: int = 3
    KB_SIMILARITY_THRESHOLD: float = 0.4  # Minimum similarity score to show KB articles
    
    # Ollama LLM Configuration
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3"
    OLLAMA_TIMEOUT: int = 60
    
    # Assignment Configuration
    ASSIGNMENT_STRATEGY: str = "lowest_load"  # Options: "lowest_load", "round_robin"
    
    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/audit.log"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


settings = get_settings()
