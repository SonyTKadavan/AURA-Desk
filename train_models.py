"""
Quick script to train ML models with calibration and enriched data.
"""
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.ml.classifier import TicketClassifier

def main():
    classifier = TicketClassifier()
    
    # Use enriched training data if available
    train_path = 'data/ml_training/tickets_train_enriched.csv'
    test_path = 'data/ml_training/tickets_test_enriched.csv'
    
    # Fallback to original if enriched doesn't exist
    if not os.path.exists(train_path):
        train_path = 'data/ml_training/tickets_train.csv'
        test_path = 'data/ml_training/tickets_test.csv'
        print('Using original training data (enriched not found)')
    else:
        print('Using ENRICHED training data with keyword tags')
    
    print('Training ML models with Platt calibration...')
    
    if os.path.exists(test_path):
        metrics = classifier.train(train_path, test_path)
    else:
        metrics = classifier.train(train_path)
    
    print(f"Category accuracy: {metrics['category']['accuracy']:.4f}")
    print(f"Priority accuracy: {metrics['priority']['accuracy']:.4f}")
    print(f"Categories: {metrics['category']['classes']}")
    print(f"Priorities: {metrics['priority']['classes']}")
    print('ML models trained with calibration and saved!')

if __name__ == "__main__":
    main()
