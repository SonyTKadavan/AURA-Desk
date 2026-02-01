"""
ML Service
Wrapper service for ML classification operations.
"""

from typing import Dict, Any
from sqlalchemy.orm import Session

from app.ml.classifier import TicketClassifier, ClassificationResult
from app.models import Ticket
from app.core.logging import log_audit, logger
from app.core.config import settings


class MLService:
    """
    Service for ML operations.
    Wraps the ML classifier for use in the application.
    """
    
    def __init__(self, db: Session = None):
        self.db = db
        self.classifier = TicketClassifier()
    
    def classify_ticket(
        self,
        ticket: Ticket,
        threshold: float = None
    ) -> ClassificationResult:
        """
        Classify a ticket.
        
        Args:
            ticket: Ticket to classify
            threshold: Custom confidence threshold
            
        Returns:
            ClassificationResult
        """
        text = f"{ticket.title} {ticket.description}"
        return self.classifier.classify(text, threshold)
    
    def classify_text(
        self,
        text: str,
        threshold: float = None
    ) -> ClassificationResult:
        """
        Classify arbitrary text.
        
        Args:
            text: Text to classify
            threshold: Custom confidence threshold
            
        Returns:
            ClassificationResult
        """
        return self.classifier.classify(text, threshold)
    
    def get_all_probabilities(self, text: str) -> Dict[str, Dict[str, float]]:
        """Get all class probabilities for debugging."""
        return self.classifier.get_all_probabilities(text)
    
    def train_models(
        self,
        train_path: str,
        test_path: str = None
    ) -> Dict[str, Any]:
        """
        Train ML models.
        
        Args:
            train_path: Path to training data CSV
            test_path: Path to test data CSV
            
        Returns:
            Training metrics
        """
        return self.classifier.train(train_path, test_path)
    
    def load_models(self) -> bool:
        """Load trained models."""
        return self.classifier.load_models()
    
    def is_ready(self) -> bool:
        """Check if models are loaded and ready."""
        return self.classifier.is_loaded
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about loaded models."""
        return {
            "is_loaded": self.classifier.is_loaded,
            "categories": self.classifier.categories,
            "priorities": self.classifier.priorities,
            "default_threshold": settings.ML_CONFIDENCE_THRESHOLD
        }
