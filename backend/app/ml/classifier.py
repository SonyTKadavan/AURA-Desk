"""
ML Classifier Module
TF-IDF + Logistic Regression for ticket classification.
Classifies: Category and Priority with confidence scores.
CALIBRATED: Uses Platt Scaling for better probability estimates.
"""

import os
import numpy as np
from typing import Tuple, Optional, Dict, Any
from dataclasses import dataclass
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from sklearn.calibration import CalibratedClassifierCV
import pandas as pd

from app.core.config import settings
from app.core.logging import logger, log_audit

@dataclass
class ClassificationResult:
    """Result of ML classification."""
    category: str
    priority: str
    category_confidence: float
    priority_confidence: float
    final_confidence: float
    passes_threshold: bool
    threshold: float
    is_uncertain: bool = False  # True if high entropy (model is guessing)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "priority": self.priority,
            "category_confidence": round(self.category_confidence, 4),
            "priority_confidence": round(self.priority_confidence, 4),
            "final_confidence": round(self.final_confidence, 4),
            "passes_threshold": self.passes_threshold,
            "threshold": self.threshold,
            "is_uncertain": self.is_uncertain
        }


class TicketClassifier:
    """
    ML classifier for ticket categorization and prioritization.
    Uses TF-IDF vectorization with Logistic Regression.
    """
    
    def __init__(self):
        self.category_model: Optional[Pipeline] = None
        self.priority_model: Optional[Pipeline] = None
        self.is_loaded = False
        self.categories = []
        self.priorities = []
    
    def load_models(self) -> bool:
        """
        Load trained models from disk.
        
        Returns:
            True if models loaded successfully, False otherwise
        """
        try:
            model_dir = os.path.dirname(settings.ML_MODEL_PATH)
            category_path = os.path.join(model_dir, "category_classifier.joblib")
            priority_path = os.path.join(model_dir, "priority_classifier.joblib")
            
            if os.path.exists(category_path) and os.path.exists(priority_path):
                self.category_model = joblib.load(category_path)
                self.priority_model = joblib.load(priority_path)
                self.categories = list(self.category_model.classes_)
                self.priorities = list(self.priority_model.classes_)
                self.is_loaded = True
                logger.info("ML models loaded successfully")
                return True
            else:
                logger.warning("ML models not found. Please train models first.")
                return False
        except Exception as e:
            logger.error(f"Error loading ML models: {e}")
            return False
    
    def train(self, train_data_path: str, test_data_path: str = None) -> Dict[str, Any]:
        """
        Train classification models on provided data.
        
        Args:
            train_data_path: Path to training CSV file
            test_data_path: Optional path to test CSV file
            
        Returns:
            Training metrics dictionary
        """
        logger.info(f"Training ML models from: {train_data_path}")
        
        # Load training data
        df = pd.read_csv(train_data_path)
        
        # Validate required columns
        required_cols = ['text', 'category', 'priority']
        for col in required_cols:
            if col not in df.columns:
                raise ValueError(f"Missing required column: {col}")
        
        X = df['text'].values
        y_category = df['category'].values
        y_priority = df['priority'].values
        
        # Split if no test data provided
        if test_data_path and os.path.exists(test_data_path):
            df_test = pd.read_csv(test_data_path)
            X_test = df_test['text'].values
            y_cat_test = df_test['category'].values
            y_pri_test = df_test['priority'].values
            X_train, y_cat_train, y_pri_train = X, y_category, y_priority
        else:
            X_train, X_test, y_cat_train, y_cat_test = train_test_split(
                X, y_category, test_size=0.2, random_state=42
            )
            _, _, y_pri_train, y_pri_test = train_test_split(
                X, y_priority, test_size=0.2, random_state=42
            )
        
        # =====================================================================
        # PHASE 1: Train base TF-IDF + Logistic Regression models
        # =====================================================================
        
        # Category classifier - base model
        base_category_model = Pipeline([
            ('tfidf', TfidfVectorizer(
                max_features=10000,
                ngram_range=(1, 3),
                stop_words='english',
                min_df=1,
                sublinear_tf=True
            )),
            ('clf', LogisticRegression(
                max_iter=1000,
                solver='lbfgs',
                class_weight='balanced',
                C=1.0
            ))
        ])
        base_category_model.fit(X_train, y_cat_train)
        
        # Priority classifier - base model
        base_priority_model = Pipeline([
            ('tfidf', TfidfVectorizer(
                max_features=10000,
                ngram_range=(1, 3),
                stop_words='english',
                min_df=1,
                sublinear_tf=True
            )),
            ('clf', LogisticRegression(
                max_iter=1000,
                solver='lbfgs',
                class_weight='balanced',
                C=1.0
            ))
        ])
        base_priority_model.fit(X_train, y_pri_train)
        
        # =====================================================================
        # PHASE 2: Apply Platt Scaling calibration for better probability estimates
        # This improves confidence scores to be more realistic
        # =====================================================================
        
        logger.info("Applying probability calibration (Platt Scaling)...")
        
        # Calibrate category model using sigmoid (Platt scaling)
        self.category_model = CalibratedClassifierCV(
            estimator=base_category_model,
            method='sigmoid',  # Platt scaling
            cv=3  # 3-fold cross-validation for calibration
        )
        self.category_model.fit(X_train, y_cat_train)
        
        # Calibrate priority model using sigmoid (Platt scaling)
        self.priority_model = CalibratedClassifierCV(
            estimator=base_priority_model,
            method='sigmoid',
            cv=3
        )
        self.priority_model.fit(X_train, y_pri_train)
        
        # Store classes
        self.categories = list(self.category_model.classes_)
        self.priorities = list(self.priority_model.classes_)
        
        # Evaluate
        cat_pred = self.category_model.predict(X_test)
        pri_pred = self.priority_model.predict(X_test)
        
        cat_report = classification_report(y_cat_test, cat_pred, output_dict=True)
        pri_report = classification_report(y_pri_test, pri_pred, output_dict=True)
        
        # Save models
        model_dir = os.path.dirname(settings.ML_MODEL_PATH)
        os.makedirs(model_dir, exist_ok=True)
        
        joblib.dump(self.category_model, os.path.join(model_dir, "category_classifier.joblib"))
        joblib.dump(self.priority_model, os.path.join(model_dir, "priority_classifier.joblib"))
        
        self.is_loaded = True
        
        metrics = {
            "category": {
                "accuracy": cat_report.get("accuracy", 0),
                "classes": self.categories
            },
            "priority": {
                "accuracy": pri_report.get("accuracy", 0),
                "classes": self.priorities
            },
            "training_samples": len(X_train),
            "test_samples": len(X_test)
        }
        
        logger.info(f"ML models trained. Category accuracy: {metrics['category']['accuracy']:.4f}, Priority accuracy: {metrics['priority']['accuracy']:.4f}")
        
        log_audit(
            action="ML_MODEL_TRAINED",
            actor_type="SYSTEM",
            resource_type="ML",
            details=f"Category acc: {metrics['category']['accuracy']:.4f}, Priority acc: {metrics['priority']['accuracy']:.4f}"
        )
        
        return metrics
    
    def classify(self, text: str, threshold: float = None) -> ClassificationResult:
        """
        Classify a ticket based on its text.
        
        Args:
            text: Combined ticket title and description
            threshold: Confidence threshold (uses default if not provided)
            
        Returns:
            ClassificationResult with category, priority, and confidence
        """
        if not self.is_loaded:
            if not self.load_models():
                raise RuntimeError("ML models not available. Please train models first.")
        
        threshold = threshold or settings.ML_CONFIDENCE_THRESHOLD
        
        # Get category prediction with probabilities
        cat_probs = self.category_model.predict_proba([text])[0]
        cat_idx = np.argmax(cat_probs)
        category = self.categories[cat_idx]
        category_confidence = float(cat_probs[cat_idx])
        
        # Get priority prediction with probabilities
        pri_probs = self.priority_model.predict_proba([text])[0]
        pri_idx = np.argmax(pri_probs)
        priority = self.priorities[pri_idx]
        priority_confidence = float(pri_probs[pri_idx])
        
        # Calculate entropy to detect uncertainty (model is guessing)
        # High entropy means probabilities are spread across many classes
        entropy = -np.sum(cat_probs * np.log(cat_probs + 1e-10))
        max_entropy = np.log(len(self.categories))  # Maximum possible entropy
        normalized_entropy = entropy / max_entropy
        
        # Check if top prediction is clearly dominant
        # Sort probabilities descending
        sorted_probs = np.sort(cat_probs)[::-1]
        top_prob = sorted_probs[0]
        second_prob = sorted_probs[1]
        gap = top_prob - second_prob
        
        # Model is uncertain if:
        # 1. Top confidence is below threshold (38%), OR
        # 2. Top is < 55% AND gap to second is < 25% (not clearly dominant)
        # A clear classification should have high confidence AND large gap to alternatives
        is_uncertain = bool((top_prob < threshold) or (top_prob < 0.55 and gap < 0.25))
        
        # Final confidence is the minimum of both (per PRD FR-3.4)
        final_confidence = min(category_confidence, priority_confidence)
        
        # Ticket fails threshold if confidence is low OR model is uncertain
        passes_threshold = bool((final_confidence >= threshold) and not is_uncertain)
        
        result = ClassificationResult(
            category=category,
            priority=priority,
            category_confidence=category_confidence,
            priority_confidence=priority_confidence,
            final_confidence=final_confidence,
            passes_threshold=passes_threshold,
            threshold=threshold,
            is_uncertain=is_uncertain
        )
        
        logger.debug(f"Classification result: {result.to_dict()}")
        
        return result
    
    def get_all_probabilities(self, text: str) -> Dict[str, Dict[str, float]]:
        """
        Get all class probabilities for a given text.
        Useful for debugging and explainability.
        
        Args:
            text: Combined ticket title and description
            
        Returns:
            Dictionary with probabilities for all categories and priorities
        """
        if not self.is_loaded:
            if not self.load_models():
                raise RuntimeError("ML models not available")
        
        cat_probs = self.category_model.predict_proba([text])[0]
        pri_probs = self.priority_model.predict_proba([text])[0]
        
        return {
            "categories": {cat: float(prob) for cat, prob in zip(self.categories, cat_probs)},
            "priorities": {pri: float(prob) for pri, prob in zip(self.priorities, pri_probs)}
        }


# Singleton instance
classifier = TicketClassifier()


def get_classifier() -> TicketClassifier:
    """Get the singleton classifier instance."""
    return classifier
