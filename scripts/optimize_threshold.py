#!/usr/bin/env python3
"""
Threshold Optimization Script
Tests different confidence thresholds to find optimal value for ≥80% CLEAR auto-assignment.
"""

import os
import sys
import requests
import numpy as np
from typing import Dict, List, Any

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

BASE_URL = "http://localhost:8000"
API_URL = f"{BASE_URL}/api/v1"

# Test tickets - subset for quick testing
TEST_TICKETS = [
    # CLEAR - Billing (5)
    {"title": "Invoice payment failed with error code 502", "description": "Payment gateway timeout error during credit card transaction for monthly subscription billing invoice.", "type": "CLEAR"},
    {"title": "Refund not processed for cancelled subscription", "description": "I cancelled my subscription 2 weeks ago but the refund of $49.99 has not been credited to my account.", "type": "CLEAR"},
    {"title": "Double charged for same order", "description": "My credit card was charged twice for order #12345. Please refund the duplicate payment.", "type": "CLEAR"},
    {"title": "Payment declined despite valid card", "description": "My valid Visa card is being declined when processing the monthly payment. Bank says no blocks.", "type": "CLEAR"},
    {"title": "Request for billing statement PDF", "description": "I need the billing statement for Q4 2025 as PDF for tax purposes and accounting reconciliation.", "type": "CLEAR"},
    
    # CLEAR - Technical (5)
    {"title": "Application crashes with memory allocation error", "description": "The desktop app crashes every time I open large files (>100MB). Error: OutOfMemoryException.", "type": "CLEAR"},
    {"title": "API returns 500 error on POST requests", "description": "All POST requests to /api/v1/users endpoint return 500 Internal Server Error since yesterday.", "type": "CLEAR"},
    {"title": "Database connection timeout errors", "description": "Production database connections are timing out after 30 seconds. Need immediate troubleshooting.", "type": "CLEAR"},
    {"title": "SSL certificate expired on production server", "description": "Browsers showing 'Your connection is not private' error. SSL cert for api.company.com expired.", "type": "CLEAR"},
    {"title": "Log files filling up disk space rapidly", "description": "Server running out of disk space due to debug logs growing at 10GB/hour. Need log rotation fix.", "type": "CLEAR"},
    
    # CLEAR - IT Support (5)
    {"title": "Cannot access shared network drive", "description": "Getting 'Access Denied' when trying to open \\\\fileserver\\shared. Had access until yesterday.", "type": "CLEAR"},
    {"title": "Email not syncing on Outlook mobile", "description": "Outlook app on iPhone stopped syncing emails 3 days ago. Shows 'Cannot connect to server'.", "type": "CLEAR"},
    {"title": "VPN connection drops after 5 minutes", "description": "VPN disconnects randomly every 5-10 minutes. Using GlobalProtect client on Windows laptop.", "type": "CLEAR"},
    {"title": "Multi-factor authentication locked out", "description": "Cannot complete MFA login - authenticator app not accepting codes. Account is locked.", "type": "CLEAR"},
    {"title": "Password reset for corporate account", "description": "Forgot password for domain account john.doe@company.com. Cannot access any corporate systems.", "type": "CLEAR"},
    
    # CLEAR - Product (5)
    {"title": "Feature not working as documented", "description": "The export to Excel feature described in user manual page 45 is not visible in my account.", "type": "CLEAR"},
    {"title": "Dashboard widgets not loading", "description": "The analytics widgets on main dashboard show 'Loading...' forever without displaying data.", "type": "CLEAR"},
    {"title": "Mobile app sync issues with web version", "description": "Tasks created on mobile are not appearing on web dashboard. Sync seems broken.", "type": "CLEAR"},
    {"title": "Search function returning no results", "description": "Searching for 'invoice' in document library returns empty even though invoices exist.", "type": "CLEAR"},
    {"title": "Export CSV generating corrupted file", "description": "Exported CSV file cannot be opened in Excel - shows 'file format not valid' error.", "type": "CLEAR"},
    
    # AMBIGUOUS (10)
    {"title": "Not working", "description": "It's not working properly.", "type": "AMBIGUOUS"},
    {"title": "Help needed", "description": "Need help urgently.", "type": "AMBIGUOUS"},
    {"title": "Issue", "description": "There's an issue.", "type": "AMBIGUOUS"},
    {"title": "Problem with account", "description": "Having problems.", "type": "AMBIGUOUS"},
    {"title": "Error", "description": "Getting error.", "type": "AMBIGUOUS"},
    {"title": "Please help", "description": "Something is wrong.", "type": "AMBIGUOUS"},
    {"title": "Urgent", "description": "This is urgent.", "type": "AMBIGUOUS"},
    {"title": "Question", "description": "I have a question.", "type": "AMBIGUOUS"},
    {"title": "Broken", "description": "It's broken.", "type": "AMBIGUOUS"},
    {"title": "Fix needed", "description": "Something needs to be fixed.", "type": "AMBIGUOUS"},
]


def login() -> str:
    r = requests.post(f"{API_URL}/auth/login", json={"email": "user@example.com", "password": "user123"})
    return r.json()["access_token"]


def test_threshold(token: str, threshold: float) -> Dict[str, Any]:
    """Test a specific threshold value."""
    headers = {"Authorization": f"Bearer {token}"}
    
    clear_pass = 0
    clear_total = 0
    amb_review = 0
    amb_total = 0
    
    for ticket_def in TEST_TICKETS:
        # Create ticket
        r = requests.post(
            f"{API_URL}/tickets/",
            json={"title": ticket_def["title"], "description": ticket_def["description"]},
            headers=headers
        )
        if r.status_code != 201:
            continue
            
        ticket_id = r.json()["ticket_id"]
        
        # Classify with custom threshold
        r = requests.post(
            f"{API_URL}/tickets/{ticket_id}/classify-and-assign",
            headers=headers
        )
        if r.status_code != 200:
            continue
            
        result = r.json()
        classification = result.get("classification", {})
        final_conf = classification.get("final_confidence", 0)
        
        # Check against threshold (not the system threshold, but our test threshold)
        passes = final_conf >= threshold
        has_assignment = result.get("assignment") is not None
        
        if ticket_def["type"] == "CLEAR":
            clear_total += 1
            if passes:
                clear_pass += 1
        else:
            amb_total += 1
            if not passes:
                amb_review += 1
    
    clear_rate = clear_pass / clear_total if clear_total > 0 else 0
    amb_rate = amb_review / amb_total if amb_total > 0 else 0
    
    return {
        "threshold": threshold,
        "clear_auto": clear_pass,
        "clear_total": clear_total,
        "clear_rate": clear_rate,
        "amb_review": amb_review,
        "amb_total": amb_total,
        "amb_rate": amb_rate
    }


def main():
    print("\n" + "=" * 70)
    print("  Threshold Optimization")
    print("  Finding optimal threshold for ≥80% CLEAR auto-assignment")
    print("=" * 70)
    
    # Check server
    try:
        r = requests.get(f"{BASE_URL}/health")
        if r.status_code != 200:
            print("❌ Server not running")
            return 1
    except:
        print("❌ Cannot connect to server")
        return 1
    
    # Login
    token = login()
    print("✅ Logged in")
    
    # First, collect confidence scores for all tickets
    print("\n📊 Collecting confidence scores...")
    headers = {"Authorization": f"Bearer {token}"}
    
    clear_confidences = []
    amb_confidences = []
    
    for ticket_def in TEST_TICKETS:
        r = requests.post(
            f"{API_URL}/tickets/",
            json={"title": ticket_def["title"], "description": ticket_def["description"]},
            headers=headers
        )
        if r.status_code != 201:
            continue
            
        ticket_id = r.json()["ticket_id"]
        
        r = requests.post(f"{API_URL}/tickets/{ticket_id}/classify-and-assign", headers=headers)
        if r.status_code != 200:
            continue
            
        result = r.json()
        conf = result.get("classification", {}).get("final_confidence", 0)
        
        if ticket_def["type"] == "CLEAR":
            clear_confidences.append(conf)
        else:
            amb_confidences.append(conf)
    
    print(f"\n📗 CLEAR tickets ({len(clear_confidences)}):")
    print(f"   Min: {min(clear_confidences):.1%}, Max: {max(clear_confidences):.1%}, Avg: {np.mean(clear_confidences):.1%}")
    print(f"   Median: {np.median(clear_confidences):.1%}, P20: {np.percentile(clear_confidences, 20):.1%}")
    
    print(f"\n📙 AMBIGUOUS tickets ({len(amb_confidences)}):")
    print(f"   Min: {min(amb_confidences):.1%}, Max: {max(amb_confidences):.1%}, Avg: {np.mean(amb_confidences):.1%}")
    
    # Calculate optimal thresholds
    print("\n" + "=" * 60)
    print("  THRESHOLD ANALYSIS")
    print("=" * 60)
    
    thresholds = [0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50]
    
    print(f"\n{'Threshold':<12} {'CLEAR Auto':<12} {'AMB Review':<12} {'Status':<10}")
    print("-" * 50)
    
    best_threshold = None
    
    for thresh in thresholds:
        clear_pass = sum(1 for c in clear_confidences if c >= thresh)
        amb_review = sum(1 for c in amb_confidences if c < thresh)
        
        clear_rate = clear_pass / len(clear_confidences) if clear_confidences else 0
        amb_rate = amb_review / len(amb_confidences) if amb_confidences else 0
        
        status = "✅ GOOD" if clear_rate >= 0.80 and amb_rate >= 0.70 else "❌"
        
        print(f"{thresh:<12.2f} {clear_rate:<12.1%} {amb_rate:<12.1%} {status}")
        
        if clear_rate >= 0.80 and amb_rate >= 0.70 and best_threshold is None:
            best_threshold = thresh
    
    if best_threshold:
        print(f"\n🎯 RECOMMENDED THRESHOLD: {best_threshold}")
    else:
        # Find threshold that gives highest clear rate with acceptable amb rate
        best = max(thresholds, key=lambda t: sum(1 for c in clear_confidences if c >= t))
        print(f"\n⚠️  Cannot achieve ≥80% CLEAR. Best option: {best}")
        best_threshold = best
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
