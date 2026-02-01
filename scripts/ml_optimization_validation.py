#!/usr/bin/env python3
"""
AURA Desk ML Optimization & Validation Script
Comprehensive testing for ≥80% CLEAR ticket auto-assignment.

Phases:
1. Baseline metrics collection
2. Calibration testing
3. Threshold optimization
4. Large-scale validation
"""

import os
import sys
import json
import requests
import numpy as np
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass, field
from collections import defaultdict

# Add backend to path for direct model access
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

BASE_URL = "http://localhost:8000"
API_URL = f"{BASE_URL}/api/v1"

# =============================================================================
# TEST TICKET DEFINITIONS
# =============================================================================

# CLEAR tickets - domain-specific language, should auto-assign
CLEAR_TICKETS = [
    # Billing (10 tickets)
    {"title": "Invoice payment failed with error code 502", "description": "Payment gateway timeout error during credit card transaction for monthly subscription billing invoice.", "expected": "Billing and Payments"},
    {"title": "Refund not processed for cancelled subscription", "description": "I cancelled my subscription 2 weeks ago but the refund of $49.99 has not been credited to my account.", "expected": "Billing and Payments"},
    {"title": "Double charged for same order", "description": "My credit card was charged twice for order #12345. Please refund the duplicate payment.", "expected": "Billing and Payments"},
    {"title": "Cannot update payment method in billing portal", "description": "When I try to change my credit card in the billing settings, I get an error 'Invalid card number'.", "expected": "Billing and Payments"},
    {"title": "Invoice discrepancy - incorrect amount", "description": "The invoice for this month shows $199 but my plan is $99/month. Please correct the billing.", "expected": "Billing and Payments"},
    {"title": "Payment declined despite valid card", "description": "My valid Visa card is being declined when processing the monthly payment. Bank says no blocks.", "expected": "Billing and Payments"},
    {"title": "Request for billing statement PDF", "description": "I need the billing statement for Q4 2025 as PDF for tax purposes and accounting reconciliation.", "expected": "Billing and Payments"},
    {"title": "Promo code not applying discount", "description": "Applied promo code SAVE20 at checkout but invoice still shows full price without the 20% discount.", "expected": "Billing and Payments"},
    {"title": "Auto-renewal charged after cancellation", "description": "Account was set to not renew but was charged $299 for annual renewal. Need immediate refund.", "expected": "Billing and Payments"},
    {"title": "Payment receipt not received via email", "description": "Made payment yesterday but haven't received the confirmation receipt email for expense reporting.", "expected": "Billing and Payments"},
    
    # Technical Support (10 tickets)
    {"title": "Application crashes with memory allocation error", "description": "The desktop app crashes every time I open large files (>100MB). Error: OutOfMemoryException.", "expected": "Technical Support"},
    {"title": "API returns 500 error on POST requests", "description": "All POST requests to /api/v1/users endpoint return 500 Internal Server Error since yesterday.", "expected": "Technical Support"},
    {"title": "Database connection timeout errors", "description": "Production database connections are timing out after 30 seconds. Need immediate troubleshooting.", "expected": "Technical Support"},
    {"title": "SSL certificate expired on production server", "description": "Browsers showing 'Your connection is not private' error. SSL cert for api.company.com expired.", "expected": "Technical Support"},
    {"title": "Application performance degraded after update", "description": "After updating to v2.5.1, page load times increased from 2s to 15s. Performance regression.", "expected": "Technical Support"},
    {"title": "Integration webhook failing silently", "description": "Webhook to Slack notifications stopped working. No errors in logs but messages not appearing.", "expected": "Technical Support"},
    {"title": "Cannot connect to VPN from Windows 11", "description": "Cisco AnyConnect VPN disconnects after 30 seconds on Windows 11. TLS handshake timeout in logs.", "expected": "Technical Support"},
    {"title": "Docker containers not starting properly", "description": "Docker compose up fails with 'port already in use' error on port 8080. Need container debugging.", "expected": "Technical Support"},
    {"title": "Log files filling up disk space rapidly", "description": "Server running out of disk space due to debug logs growing at 10GB/hour. Need log rotation fix.", "expected": "Technical Support"},
    {"title": "CI/CD pipeline failing on deployment stage", "description": "GitHub Actions workflow fails at deploy step with 'authentication failed' error to AWS.", "expected": "Technical Support"},
    
    # IT Support (10 tickets)
    {"title": "Cannot access shared network drive", "description": "Getting 'Access Denied' when trying to open \\\\fileserver\\shared. Had access until yesterday.", "expected": "IT Support"},
    {"title": "Email not syncing on Outlook mobile", "description": "Outlook app on iPhone stopped syncing emails 3 days ago. Shows 'Cannot connect to server'.", "expected": "IT Support"},
    {"title": "New laptop setup for joining employee", "description": "New hire starting Monday needs laptop with standard software suite and email configured.", "expected": "IT Support"},
    {"title": "Printer not appearing on network", "description": "HP LaserJet on 3rd floor stopped appearing in available printers list for all users.", "expected": "IT Support"},
    {"title": "VPN connection drops after 5 minutes", "description": "VPN disconnects randomly every 5-10 minutes. Using GlobalProtect client on Windows laptop.", "expected": "IT Support"},
    {"title": "Multi-factor authentication locked out", "description": "Cannot complete MFA login - authenticator app not accepting codes. Account is locked.", "expected": "IT Support"},
    {"title": "Software installation approval request", "description": "Need admin approval to install Visual Studio Code on corporate laptop for development work.", "expected": "IT Support"},
    {"title": "Slow internet connection in office", "description": "Internet speed dropped to 5 Mbps in building B. Other buildings have normal 100 Mbps speed.", "expected": "IT Support"},
    {"title": "Password reset for corporate account", "description": "Forgot password for domain account john.doe@company.com. Cannot access any corporate systems.", "expected": "IT Support"},
    {"title": "Webcam not working in Teams meetings", "description": "Camera shows black screen in Microsoft Teams. Device Manager shows no issues.", "expected": "IT Support"},
    
    # Product Support (10 tickets)
    {"title": "Feature not working as documented", "description": "The export to Excel feature described in user manual page 45 is not visible in my account.", "expected": "Product Support"},
    {"title": "How to configure advanced settings", "description": "Looking for documentation on how to set up SSO integration with our SAML provider.", "expected": "Product Support"},
    {"title": "Bug: Data not saving in form", "description": "When I click Save on the customer form, changes are lost after page refresh.", "expected": "Product Support"},
    {"title": "Request for product roadmap information", "description": "Our team needs to know if multi-language support is planned for Q2 2026 release.", "expected": "Product Support"},
    {"title": "Dashboard widgets not loading", "description": "The analytics widgets on main dashboard show 'Loading...' forever without displaying data.", "expected": "Product Support"},
    {"title": "Mobile app sync issues with web version", "description": "Tasks created on mobile are not appearing on web dashboard. Sync seems broken.", "expected": "Product Support"},
    {"title": "Cannot customize notification preferences", "description": "Settings page for notifications is empty - cannot configure which alerts I receive.", "expected": "Product Support"},
    {"title": "Search function returning no results", "description": "Searching for 'invoice' in document library returns empty even though invoices exist.", "expected": "Product Support"},
    {"title": "Export CSV generating corrupted file", "description": "Exported CSV file cannot be opened in Excel - shows 'file format not valid' error.", "expected": "Product Support"},
    {"title": "User permissions not applying correctly", "description": "Set user as Admin but they still cannot access admin panel. Permission sync issue?", "expected": "Product Support"},
    
    # Sales (5 tickets)
    {"title": "Request for product pricing and licensing", "description": "Interested in enterprise licensing for 500 users. Need quote and volume discount information.", "expected": "Sales and Pre-Sales"},
    {"title": "Demo request for procurement team", "description": "Our procurement team would like a live demo of the platform before purchase decision.", "expected": "Sales and Pre-Sales"},
    {"title": "Questions about contract terms", "description": "Legal team needs clarification on data retention clause in the enterprise agreement.", "expected": "Sales and Pre-Sales"},
    {"title": "Upgrade from basic to professional plan", "description": "Want to upgrade our account from Basic to Professional tier. What's the price difference?", "expected": "Sales and Pre-Sales"},
    {"title": "Request for case studies", "description": "Looking for customer success stories in the healthcare industry for internal presentation.", "expected": "Sales and Pre-Sales"},
]

# AMBIGUOUS tickets - vague, should go to admin review
AMBIGUOUS_TICKETS = [
    {"title": "Not working", "description": "It's not working properly."},
    {"title": "Help needed", "description": "Need help urgently."},
    {"title": "Issue", "description": "There's an issue."},
    {"title": "Problem with account", "description": "Having problems."},
    {"title": "Error", "description": "Getting error."},
    {"title": "Please help", "description": "Something is wrong."},
    {"title": "Urgent", "description": "This is urgent."},
    {"title": "Question", "description": "I have a question."},
    {"title": "Request", "description": "I have a request."},
    {"title": "Not working right", "description": "Things aren't working right."},
    {"title": "Check this", "description": "Can someone check this?"},
    {"title": "Fix needed", "description": "Something needs to be fixed."},
    {"title": "Broken", "description": "It's broken."},
    {"title": "Doesn't work", "description": "It doesn't work anymore."},
    {"title": "Issue with system", "description": "System issue."},
]

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def login(email: str, password: str) -> str:
    """Login and return access token."""
    r = requests.post(f"{API_URL}/auth/login", json={"email": email, "password": password})
    if r.status_code != 200:
        raise Exception(f"Login failed: {r.text}")
    return r.json()["access_token"]


def create_ticket(token: str, title: str, description: str) -> Dict:
    """Create a ticket and return response."""
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.post(
        f"{API_URL}/tickets/",
        json={"title": title, "description": description},
        headers=headers
    )
    if r.status_code != 201:
        raise Exception(f"Failed to create ticket: {r.text}")
    return r.json()


def classify_and_assign(token: str, ticket_id: str) -> Dict:
    """Classify and assign a ticket."""
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.post(
        f"{API_URL}/tickets/{ticket_id}/classify-and-assign",
        headers=headers
    )
    if r.status_code != 200:
        return {"error": r.text}
    return r.json()


@dataclass
class TestResult:
    ticket_id: str
    ticket_type: str  # CLEAR or AMBIGUOUS
    expected_category: str
    predicted_category: str
    predicted_priority: str
    category_confidence: float
    priority_confidence: float
    final_confidence: float
    threshold: float
    passes_threshold: bool
    assignment_decision: str  # AUTO_ASSIGN or ADMIN_REVIEW
    assigned_engineer: str
    is_correct_category: bool


def run_baseline_test(token: str, ticket_defs: List[Dict], ticket_type: str) -> List[TestResult]:
    """Run test on a batch of tickets."""
    results = []
    
    for ticket_def in ticket_defs:
        try:
            # Create ticket
            ticket = create_ticket(token, ticket_def["title"], ticket_def["description"])
            ticket_id = ticket["ticket_id"]
            
            # Classify and assign
            result = classify_and_assign(token, ticket_id)
            
            if "error" in result:
                print(f"  ❌ {ticket_id}: {result['error'][:50]}")
                continue
            
            classification = result.get("classification", {})
            assignment = result.get("assignment")
            
            predicted_cat = classification.get("category", "Unknown")
            expected_cat = ticket_def.get("expected", "Unknown")
            
            test_result = TestResult(
                ticket_id=ticket_id,
                ticket_type=ticket_type,
                expected_category=expected_cat,
                predicted_category=predicted_cat,
                predicted_priority=classification.get("priority", "Unknown"),
                category_confidence=classification.get("category_confidence", 0),
                priority_confidence=classification.get("priority_confidence", 0),
                final_confidence=classification.get("final_confidence", 0),
                threshold=classification.get("threshold", 0),
                passes_threshold=classification.get("passes_threshold", False),
                assignment_decision="AUTO_ASSIGN" if assignment else "ADMIN_REVIEW",
                assigned_engineer=assignment.get("engineer_name", "N/A") if assignment else "N/A",
                is_correct_category=(predicted_cat == expected_cat or expected_cat == "Unknown")
            )
            
            results.append(test_result)
            
            status = "✅" if test_result.passes_threshold else "⏳"
            print(f"  {status} {ticket_id}: {predicted_cat} ({test_result.final_confidence:.1%}) -> {test_result.assignment_decision}")
            
        except Exception as e:
            print(f"  ❌ Error: {e}")
    
    return results


def compute_metrics(results: List[TestResult]) -> Dict[str, Any]:
    """Compute aggregate metrics from test results."""
    if not results:
        return {}
    
    clear_results = [r for r in results if r.ticket_type == "CLEAR"]
    ambiguous_results = [r for r in results if r.ticket_type == "AMBIGUOUS"]
    
    # Overall metrics
    total = len(results)
    auto_assigned = sum(1 for r in results if r.assignment_decision == "AUTO_ASSIGN")
    admin_review = total - auto_assigned
    
    # CLEAR ticket metrics
    clear_total = len(clear_results)
    clear_auto = sum(1 for r in clear_results if r.assignment_decision == "AUTO_ASSIGN")
    clear_correct_cat = sum(1 for r in clear_results if r.is_correct_category)
    clear_confidences = [r.final_confidence for r in clear_results]
    
    # AMBIGUOUS ticket metrics
    amb_total = len(ambiguous_results)
    amb_review = sum(1 for r in ambiguous_results if r.assignment_decision == "ADMIN_REVIEW")
    amb_confidences = [r.final_confidence for r in ambiguous_results]
    
    return {
        "total_tickets": total,
        "auto_assigned": auto_assigned,
        "admin_review": admin_review,
        "auto_assign_rate": auto_assigned / total if total > 0 else 0,
        
        "clear_total": clear_total,
        "clear_auto_assigned": clear_auto,
        "clear_auto_rate": clear_auto / clear_total if clear_total > 0 else 0,
        "clear_correct_category": clear_correct_cat,
        "clear_category_accuracy": clear_correct_cat / clear_total if clear_total > 0 else 0,
        "clear_avg_confidence": np.mean(clear_confidences) if clear_confidences else 0,
        "clear_min_confidence": np.min(clear_confidences) if clear_confidences else 0,
        "clear_max_confidence": np.max(clear_confidences) if clear_confidences else 0,
        
        "ambiguous_total": amb_total,
        "ambiguous_review": amb_review,
        "ambiguous_review_rate": amb_review / amb_total if amb_total > 0 else 0,
        "ambiguous_avg_confidence": np.mean(amb_confidences) if amb_confidences else 0,
    }


def print_metrics(metrics: Dict[str, Any], title: str = "METRICS"):
    """Print formatted metrics."""
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}")
    
    print(f"\n📊 OVERALL:")
    print(f"   Total Tickets: {metrics['total_tickets']}")
    print(f"   Auto-Assigned: {metrics['auto_assigned']} ({metrics['auto_assign_rate']:.1%})")
    print(f"   Admin Review:  {metrics['admin_review']}")
    
    print(f"\n📗 CLEAR TICKETS:")
    print(f"   Total: {metrics['clear_total']}")
    print(f"   Auto-Assigned: {metrics['clear_auto_assigned']} ({metrics['clear_auto_rate']:.1%})")
    print(f"   Category Accuracy: {metrics['clear_category_accuracy']:.1%}")
    print(f"   Confidence: avg={metrics['clear_avg_confidence']:.1%}, min={metrics['clear_min_confidence']:.1%}, max={metrics['clear_max_confidence']:.1%}")
    
    print(f"\n📙 AMBIGUOUS TICKETS:")
    print(f"   Total: {metrics['ambiguous_total']}")
    print(f"   Admin Review: {metrics['ambiguous_review']} ({metrics['ambiguous_review_rate']:.1%})")
    print(f"   Avg Confidence: {metrics['ambiguous_avg_confidence']:.1%}")
    
    # Acceptance criteria
    print(f"\n{'=' * 60}")
    print(f"  ACCEPTANCE CRITERIA")
    print(f"{'=' * 60}")
    
    clear_pass = metrics['clear_auto_rate'] >= 0.80
    amb_pass = metrics['ambiguous_review_rate'] >= 0.80
    
    print(f"   ≥80% CLEAR auto-assigned:    {'✅ PASS' if clear_pass else '❌ FAIL'} ({metrics['clear_auto_rate']:.1%})")
    print(f"   ≥80% AMBIGUOUS to review:    {'✅ PASS' if amb_pass else '❌ FAIL'} ({metrics['ambiguous_review_rate']:.1%})")
    
    return clear_pass and amb_pass


# =============================================================================
# MAIN EXECUTION
# =============================================================================

def main():
    print("\n" + "=" * 70)
    print("  AURA Desk ML Optimization & Validation")
    print("  Target: ≥80% CLEAR ticket auto-assignment")
    print("=" * 70)
    
    # Check server
    try:
        r = requests.get(f"{BASE_URL}/health")
        if r.status_code != 200:
            print("❌ Server not running. Start with: python -m uvicorn app.main:app")
            return 1
        print("✅ Server is running")
    except:
        print("❌ Cannot connect to server")
        return 1
    
    # Login
    print("\nLogging in...")
    try:
        token = login("user@example.com", "user123")
        print("✅ Logged in as user@example.com")
    except Exception as e:
        print(f"❌ Login failed: {e}")
        return 1
    
    # Run baseline tests
    print("\n" + "=" * 60)
    print("  PHASE 1: BASELINE METRICS (50+ tickets)")
    print("=" * 60)
    
    print("\n📗 Testing CLEAR tickets (45)...")
    clear_results = run_baseline_test(token, CLEAR_TICKETS, "CLEAR")
    
    print("\n📙 Testing AMBIGUOUS tickets (15)...")
    ambiguous_results = run_baseline_test(token, AMBIGUOUS_TICKETS, "AMBIGUOUS")
    
    all_results = clear_results + ambiguous_results
    metrics = compute_metrics(all_results)
    
    passed = print_metrics(metrics, "BASELINE METRICS")
    
    if passed:
        print("\n🎉 SYSTEM MEETS ACCEPTANCE CRITERIA")
        return 0
    else:
        print("\n⚠️  SYSTEM NEEDS OPTIMIZATION")
        print("   Recommendation: Apply confidence calibration")
        return 1


if __name__ == "__main__":
    sys.exit(main())
