"""
Script: Train ML Model
Trains the TF-IDF + Logistic Regression classifier for ticket classification.
"""

import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.ml.classifier import TicketClassifier
from backend.app.core.config import settings


def main():
    """Train ML models using synthetic dataset."""
    print("=" * 60)
    print("AURA Desk - ML Model Training")
    print("=" * 60)
    
    # Paths
    train_path = "data/ml_training/tickets_train.csv"
    test_path = "data/ml_training/tickets_test.csv"
    
    # Check files exist
    if not os.path.exists(train_path):
        print(f"ERROR: Training data not found at {train_path}")
        sys.exit(1)
    
    # Initialize classifier
    classifier = TicketClassifier()
    
    # Train
    print(f"\nTraining from: {train_path}")
    if os.path.exists(test_path):
        print(f"Testing with: {test_path}")
    else:
        print("No test file found, will split training data")
        test_path = None
    
    metrics = classifier.train(train_path, test_path)
    
    # Print results
    print("\n" + "=" * 60)
    print("TRAINING COMPLETE")
    print("=" * 60)
    print(f"\nCategory Classifier:")
    print(f"  - Accuracy: {metrics['category']['accuracy']:.4f}")
    print(f"  - Classes: {metrics['category']['classes']}")
    
    print(f"\nPriority Classifier:")
    print(f"  - Accuracy: {metrics['priority']['accuracy']:.4f}")
    print(f"  - Classes: {metrics['priority']['classes']}")
    
    print(f"\nDataset Size:")
    print(f"  - Training samples: {metrics['training_samples']}")
    print(f"  - Test samples: {metrics['test_samples']}")
    
    print(f"\nModels saved to: backend/models/")
    print("=" * 60)


if __name__ == "__main__":
    main()
