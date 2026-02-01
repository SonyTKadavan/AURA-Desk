#!/usr/bin/env python3
"""
Text Enrichment Script
Adds category-related keyword tags to training data for improved classification.
"""

import pandas as pd
import re
import os

# Category keyword mappings for text enrichment
CATEGORY_KEYWORDS = {
    "Billing and Payments": ["invoice", "payment", "billing", "charge", "refund", "subscription", "credit", "fee", "price", "cost"],
    "Technical Support": ["error", "crash", "bug", "api", "server", "database", "code", "debug", "performance", "timeout"],
    "IT Support": ["vpn", "network", "email", "password", "laptop", "software", "install", "access", "login", "computer"],
    "Product Support": ["feature", "documentation", "how to", "configure", "settings", "update", "user guide", "functionality"],
    "Customer Service": ["complaint", "feedback", "experience", "satisfaction", "service", "help", "assistance"],
    "Sales and Pre-Sales": ["pricing", "quote", "demo", "license", "enterprise", "contract", "discount", "purchase"],
    "Human Resources": ["employee", "hr", "leave", "payroll", "benefits", "recruitment", "onboarding"],
    "Returns and Exchanges": ["return", "exchange", "defective", "replacement", "warranty", "damaged"],
    "Service Outages and Maintenance": ["outage", "downtime", "maintenance", "unavailable", "disruption"],
    "General Inquiry": ["question", "information", "inquiry", "general"]
}


def detect_keywords(text: str) -> list:
    """Detect keywords present in text."""
    text_lower = text.lower()
    found_keywords = []
    
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text_lower:
                found_keywords.append(keyword)
    
    return list(set(found_keywords))


def enrich_text(text: str) -> str:
    """Add keyword tags to text for better classification."""
    keywords = detect_keywords(text)
    
    if keywords:
        tag_string = " ".join([f"TAG:{kw.replace(' ', '_')}" for kw in keywords[:5]])
        return f"{text} {tag_string}"
    
    return text


def enrich_dataset(input_path: str, output_path: str):
    """Enrich training dataset with keyword tags."""
    print(f"Loading dataset from {input_path}...")
    df = pd.read_csv(input_path)
    
    print(f"Original dataset: {len(df)} rows")
    print(f"Columns: {df.columns.tolist()}")
    
    # Enrich text
    print("Enriching text with keyword tags...")
    df['text'] = df['text'].apply(enrich_text)
    
    # Save enriched dataset
    df.to_csv(output_path, index=False)
    print(f"Saved enriched dataset to {output_path}")
    
    # Show sample
    print("\nSample enriched text:")
    print(df['text'].iloc[0][:500])
    
    return df


def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data", "ml_training")
    
    # Enrich training data
    train_input = os.path.join(data_dir, "tickets_train.csv")
    train_output = os.path.join(data_dir, "tickets_train_enriched.csv")
    enrich_dataset(train_input, train_output)
    
    # Enrich test data
    test_input = os.path.join(data_dir, "tickets_test.csv")
    test_output = os.path.join(data_dir, "tickets_test_enriched.csv")
    if os.path.exists(test_input):
        enrich_dataset(test_input, test_output)
    
    print("\n✅ Text enrichment complete!")
    print(f"Use enriched files for training:")
    print(f"  - {train_output}")
    print(f"  - {test_output}")


if __name__ == "__main__":
    main()
