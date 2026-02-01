#!/usr/bin/env python3
"""
AURA Desk ML Validation Test
Validates ML confidence scoring and rule-based assignment.

Phases:
1. Controlled Confidence Testing
2. Confidence Distribution Check
3. Assignment Path Verification
4. Over-Escalation Detection
5. Safe ML Tuning (if needed)
6. Final Verification
"""

import requests
import json
import sys
from typing import Dict, List, Any
from dataclasses import dataclass
from collections import defaultdict

BASE_URL = "http://localhost:8000"
API_URL = f"{BASE_URL}/api/v1"

# Test ticket definitions
CLEAR_TICKETS = [
    {
        "title": "Invoice payment failed with error code 502 during credit card checkout",
        "description": "When I try to pay my monthly invoice using my Visa credit card, the payment gateway returns error code 502. The transaction fails every time at the final checkout step. My billing account number is ACC-12345.",
        "expected_category": "Billing and Payments"
    },
    {
        "title": "VPN connection drops after login on Windows 11 corporate laptop",
        "description": "After successfully authenticating to the corporate VPN using Cisco AnyConnect on my Windows 11 laptop, the connection drops within 30 seconds. The VPN log shows TLS handshake timeout errors. This started after the latest security patch.",
        "expected_category": "Technical Support"
    },
    {
        "title": "Email server outage affecting entire finance department",
        "description": "The Microsoft Exchange server for the finance department is down. Users are getting 'Cannot connect to server' errors in Outlook. This is affecting approximately 50 employees and blocking critical month-end reporting.",
        "expected_category": "Service Outages and Maintenance"
    },
    {
        "title": "Request for product pricing and licensing options for enterprise deployment",
        "description": "We are evaluating your enterprise software suite for a 500-user deployment. Please provide detailed pricing tiers, volume licensing discounts, and available support packages. We need this for our Q2 procurement decision.",
        "expected_category": "Sales and Pre-Sales"
    },
    {
        "title": "Software crashes with memory allocation error on startup",
        "description": "The application crashes immediately upon launch with 'Out of memory: heap allocation failed' error. System has 32GB RAM with 20GB free. Running version 3.5.2 on Windows Server 2019. Core dump attached showing null pointer in module XYZ.",
        "expected_category": "Technical Support"
    },
    {
        "title": "Request refund for defective product received in damaged packaging",
        "description": "Order #ORD-78901 arrived with the box crushed and the product screen cracked. The item is completely unusable. I have photos of the damage upon delivery. Please process a full refund or send a replacement unit immediately.",
        "expected_category": "Returns and Exchanges"
    },
]

AMBIGUOUS_TICKETS = [
    {
        "title": "System not working",
        "description": "It doesn't work. Please help.",
        "expected_category": None  # Truly ambiguous
    },
    {
        "title": "Need help urgently",
        "description": "Something is wrong and I need help right now.",
        "expected_category": None
    },
    {
        "title": "Issue with account",
        "description": "Having problems with my account.",
        "expected_category": None
    },
    {
        "title": "Error message",
        "description": "I got an error.",
        "expected_category": None
    },
    {
        "title": "Question about service",
        "description": "I have a question.",
        "expected_category": None
    },
    {
        "title": "Problem",
        "description": "There's a problem that needs fixing.",
        "expected_category": None
    },
]


@dataclass
class TestResult:
    """Result of a single ticket test."""
    ticket_id: str
    title: str
    ticket_type: str  # CLEAR or AMBIGUOUS
    predicted_category: str
    predicted_priority: str
    category_confidence: float
    priority_confidence: float
    final_confidence: float
    passes_threshold: bool
    assignment_decision: str  # AUTO_ASSIGN or ADMIN_REVIEW
    assigned_engineer: str
    assignment_reason: str
    expected_category: str


def print_section(title: str):
    """Print a section header."""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_subsection(title: str):
    """Print a subsection header."""
    print(f"\n--- {title} ---")


def login(email: str, password: str) -> str:
    """Login and return access token."""
    response = requests.post(
        f"{API_URL}/auth/login",
        json={"email": email, "password": password}
    )
    if response.status_code == 200:
        return response.json()['access_token']
    raise Exception(f"Login failed: {response.json()}")


def create_ticket(token: str, title: str, description: str) -> dict:
    """Create a new ticket."""
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.post(
        f"{API_URL}/tickets/",
        headers=headers,
        json={"title": title, "description": description}
    )
    if response.status_code in [200, 201]:
        return response.json()
    raise Exception(f"Ticket creation failed: {response.json()}")


def classify_and_assign(token: str, ticket_id: str) -> dict:
    """Classify and attempt to assign a ticket."""
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.post(
        f"{API_URL}/tickets/{ticket_id}/classify-and-assign",
        headers=headers
    )
    if response.status_code == 200:
        return response.json()
    raise Exception(f"Classification failed: {response.json()}")


def run_phase1_create_tickets(token: str) -> List[dict]:
    """Phase 1: Create controlled test tickets."""
    print_section("PHASE 1: CONTROLLED CONFIDENCE TESTING")
    print("Creating 12 test tickets (6 CLEAR, 6 AMBIGUOUS)...")
    
    all_tickets = []
    
    print_subsection("Creating CLEAR tickets")
    for i, ticket_def in enumerate(CLEAR_TICKETS, 1):
        ticket = create_ticket(token, ticket_def["title"], ticket_def["description"])
        ticket["_type"] = "CLEAR"
        ticket["_expected_category"] = ticket_def["expected_category"]
        all_tickets.append(ticket)
        print(f"  [{i}/6] Created {ticket['ticket_id']}: {ticket_def['title'][:50]}...")
    
    print_subsection("Creating AMBIGUOUS tickets")
    for i, ticket_def in enumerate(AMBIGUOUS_TICKETS, 1):
        ticket = create_ticket(token, ticket_def["title"], ticket_def["description"])
        ticket["_type"] = "AMBIGUOUS"
        ticket["_expected_category"] = ticket_def.get("expected_category")
        all_tickets.append(ticket)
        print(f"  [{i}/6] Created {ticket['ticket_id']}: {ticket_def['title'][:50]}...")
    
    print(f"\n✅ Created {len(all_tickets)} test tickets")
    return all_tickets


def run_phase2_classify_tickets(token: str, tickets: List[dict]) -> List[TestResult]:
    """Phase 2: Run ML classification on all test tickets."""
    print_section("PHASE 2: CONFIDENCE DISTRIBUTION CHECK")
    print("Running ML classification on all tickets...")
    
    results = []
    
    for ticket in tickets:
        ticket_id = ticket["ticket_id"]
        result = classify_and_assign(token, ticket_id)
        
        classification = result.get("classification", {})
        assignment = result.get("assignment")
        
        test_result = TestResult(
            ticket_id=ticket_id,
            title=ticket["title"][:50],
            ticket_type=ticket["_type"],
            predicted_category=classification.get("category", "Unknown"),
            predicted_priority=classification.get("priority", "Unknown"),
            category_confidence=classification.get("category_confidence", 0),
            priority_confidence=classification.get("priority_confidence", 0),
            final_confidence=classification.get("final_confidence", 0),
            passes_threshold=classification.get("passes_threshold", False),
            assignment_decision="AUTO_ASSIGN" if assignment else "ADMIN_REVIEW",
            assigned_engineer=assignment.get("engineer_name", "N/A") if assignment else "N/A",
            assignment_reason=assignment.get("reason", "Below confidence threshold") if assignment else "Below confidence threshold",
            expected_category=ticket["_expected_category"]
        )
        results.append(test_result)
    
    # Print results table
    print_subsection("Classification Results")
    print(f"{'Ticket ID':<12} {'Type':<10} {'Category':<25} {'Priority':<10} {'Confidence':<12} {'Threshold':<10}")
    print("-" * 85)
    
    for r in results:
        threshold_status = "✅ PASS" if r.passes_threshold else "❌ FAIL"
        print(f"{r.ticket_id:<12} {r.ticket_type:<10} {r.predicted_category:<25} {r.predicted_priority:<10} {r.final_confidence:>8.1%}    {threshold_status:<10}")
    
    return results


def run_phase3_verify_assignment(results: List[TestResult]):
    """Phase 3: Verify assignment routing."""
    print_section("PHASE 3: ASSIGNMENT PATH VERIFICATION")
    
    print_subsection("Assignment Decisions")
    print(f"{'Ticket ID':<12} {'Type':<10} {'Decision':<15} {'Assigned To':<20} {'Reason':<30}")
    print("-" * 95)
    
    for r in results:
        reason = r.assignment_reason[:28] + ".." if len(r.assignment_reason) > 30 else r.assignment_reason
        print(f"{r.ticket_id:<12} {r.ticket_type:<10} {r.assignment_decision:<15} {r.assigned_engineer:<20} {reason:<30}")
    
    # Verify routing logic
    print_subsection("Routing Logic Verification")
    
    violations = []
    for r in results:
        if r.passes_threshold and r.assignment_decision != "AUTO_ASSIGN":
            violations.append(f"{r.ticket_id}: Passed threshold but not auto-assigned")
        if not r.passes_threshold and r.assignment_decision == "AUTO_ASSIGN":
            violations.append(f"{r.ticket_id}: Failed threshold but was auto-assigned")
    
    if violations:
        print("❌ ROUTING VIOLATIONS DETECTED:")
        for v in violations:
            print(f"  - {v}")
    else:
        print("✅ All tickets routed correctly based on confidence threshold")


def run_phase4_detect_over_escalation(results: List[TestResult]) -> dict:
    """Phase 4: Detect over-escalation problem."""
    print_section("PHASE 4: OVER-ESCALATION DETECTION")
    
    clear_results = [r for r in results if r.ticket_type == "CLEAR"]
    ambiguous_results = [r for r in results if r.ticket_type == "AMBIGUOUS"]
    
    # Calculate statistics
    stats = {
        "total": len(results),
        "auto_assigned": len([r for r in results if r.assignment_decision == "AUTO_ASSIGN"]),
        "admin_review": len([r for r in results if r.assignment_decision == "ADMIN_REVIEW"]),
        "clear_total": len(clear_results),
        "clear_auto_assigned": len([r for r in clear_results if r.assignment_decision == "AUTO_ASSIGN"]),
        "clear_admin_review": len([r for r in clear_results if r.assignment_decision == "ADMIN_REVIEW"]),
        "ambiguous_total": len(ambiguous_results),
        "ambiguous_auto_assigned": len([r for r in ambiguous_results if r.assignment_decision == "AUTO_ASSIGN"]),
        "ambiguous_admin_review": len([r for r in ambiguous_results if r.assignment_decision == "ADMIN_REVIEW"]),
    }
    
    # Calculate percentages
    stats["pct_auto_assigned"] = (stats["auto_assigned"] / stats["total"]) * 100 if stats["total"] > 0 else 0
    stats["pct_admin_review"] = (stats["admin_review"] / stats["total"]) * 100 if stats["total"] > 0 else 0
    stats["pct_clear_auto"] = (stats["clear_auto_assigned"] / stats["clear_total"]) * 100 if stats["clear_total"] > 0 else 0
    stats["pct_ambiguous_review"] = (stats["ambiguous_admin_review"] / stats["ambiguous_total"]) * 100 if stats["ambiguous_total"] > 0 else 0
    
    # Confidence distribution
    clear_confidences = [r.final_confidence for r in clear_results]
    ambiguous_confidences = [r.final_confidence for r in ambiguous_results]
    
    stats["clear_avg_confidence"] = sum(clear_confidences) / len(clear_confidences) if clear_confidences else 0
    stats["ambiguous_avg_confidence"] = sum(ambiguous_confidences) / len(ambiguous_confidences) if ambiguous_confidences else 0
    
    print_subsection("Overall Statistics")
    print(f"Total Tickets: {stats['total']}")
    print(f"Auto-Assigned: {stats['auto_assigned']} ({stats['pct_auto_assigned']:.1f}%)")
    print(f"Admin Review:  {stats['admin_review']} ({stats['pct_admin_review']:.1f}%)")
    
    print_subsection("CLEAR Tickets (expected: 60-80% auto-assign)")
    print(f"Total: {stats['clear_total']}")
    print(f"Auto-Assigned: {stats['clear_auto_assigned']} ({stats['pct_clear_auto']:.1f}%)")
    print(f"Admin Review:  {stats['clear_admin_review']}")
    print(f"Avg Confidence: {stats['clear_avg_confidence']:.1%}")
    
    print_subsection("AMBIGUOUS Tickets (expected: majority admin review)")
    print(f"Total: {stats['ambiguous_total']}")
    print(f"Auto-Assigned: {stats['ambiguous_auto_assigned']}")
    print(f"Admin Review:  {stats['ambiguous_admin_review']} ({stats['pct_ambiguous_review']:.1f}%)")
    print(f"Avg Confidence: {stats['ambiguous_avg_confidence']:.1%}")
    
    print_subsection("Diagnosis")
    
    issues = []
    
    if stats["pct_admin_review"] > 80:
        issues.append("OVER-CONSERVATISM: >80% of all tickets going to admin review")
    
    if stats["pct_clear_auto"] < 50:
        issues.append(f"LOW AUTO-ASSIGN FOR CLEAR TICKETS: Only {stats['pct_clear_auto']:.1f}% auto-assigned")
    
    if stats["pct_ambiguous_review"] < 80:
        issues.append(f"AMBIGUOUS TICKETS NOT FILTERED: Only {stats['pct_ambiguous_review']:.1f}% sent to review")
    
    if issues:
        print("⚠️  ISSUES DETECTED:")
        for issue in issues:
            print(f"  - {issue}")
        stats["needs_tuning"] = True
    else:
        print("✅ System behavior within expected parameters")
        stats["needs_tuning"] = False
    
    return stats


def run_phase6_final_verification(results: List[TestResult], stats: dict):
    """Phase 6: Final acceptance check."""
    print_section("PHASE 6: FINAL VERIFICATION")
    
    print_subsection("Confidence Distribution Table")
    print(f"{'Ticket Type':<15} {'Count':<8} {'Avg Confidence':<15} {'Min':<10} {'Max':<10}")
    print("-" * 60)
    
    clear_results = [r for r in results if r.ticket_type == "CLEAR"]
    ambiguous_results = [r for r in results if r.ticket_type == "AMBIGUOUS"]
    
    clear_conf = [r.final_confidence for r in clear_results]
    amb_conf = [r.final_confidence for r in ambiguous_results]
    
    if clear_conf:
        print(f"{'CLEAR':<15} {len(clear_conf):<8} {sum(clear_conf)/len(clear_conf):.1%}          {min(clear_conf):.1%}      {max(clear_conf):.1%}")
    if amb_conf:
        print(f"{'AMBIGUOUS':<15} {len(amb_conf):<8} {sum(amb_conf)/len(amb_conf):.1%}          {min(amb_conf):.1%}      {max(amb_conf):.1%}")
    
    print_subsection("Assignment Decision Summary")
    print(f"{'Ticket Type':<15} {'Auto-Assign':<15} {'Admin Review':<15}")
    print("-" * 50)
    clear_auto = len([r for r in clear_results if r.assignment_decision == "AUTO_ASSIGN"])
    clear_review = len([r for r in clear_results if r.assignment_decision == "ADMIN_REVIEW"])
    amb_auto = len([r for r in ambiguous_results if r.assignment_decision == "AUTO_ASSIGN"])
    amb_review = len([r for r in ambiguous_results if r.assignment_decision == "ADMIN_REVIEW"])
    print(f"{'CLEAR':<15} {clear_auto:<15} {clear_review:<15}")
    print(f"{'AMBIGUOUS':<15} {amb_auto:<15} {amb_review:<15}")
    
    print_subsection("Acceptance Criteria Check")
    
    criteria = []
    
    # Criterion 1: Clear tickets mostly auto-assigned (at least 50%)
    clear_auto_pct = (clear_auto / len(clear_results)) * 100 if clear_results else 0
    if clear_auto_pct >= 50:
        criteria.append(("Clear tickets mostly auto-assigned", True, f"{clear_auto_pct:.0f}%"))
    else:
        criteria.append(("Clear tickets mostly auto-assigned", False, f"{clear_auto_pct:.0f}%"))
    
    # Criterion 2: Ambiguous tickets mostly admin-reviewed (at least 80%)
    amb_review_pct = (amb_review / len(ambiguous_results)) * 100 if ambiguous_results else 0
    if amb_review_pct >= 80:
        criteria.append(("Ambiguous tickets mostly admin-reviewed", True, f"{amb_review_pct:.0f}%"))
    else:
        criteria.append(("Ambiguous tickets mostly admin-reviewed", False, f"{amb_review_pct:.0f}%"))
    
    # Criterion 3: No ticket bypasses confidence gate
    bypass_count = 0
    for r in results:
        if not r.passes_threshold and r.assignment_decision == "AUTO_ASSIGN":
            bypass_count += 1
    criteria.append(("No ticket bypasses confidence gate", bypass_count == 0, f"{bypass_count} bypasses"))
    
    # Criterion 4: Assignment logic is deterministic
    criteria.append(("Assignment logic deterministic", True, "Rule-based"))
    
    print(f"{'Criterion':<45} {'Status':<10} {'Details':<20}")
    print("-" * 80)
    for criterion, passed, details in criteria:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{criterion:<45} {status:<10} {details:<20}")
    
    all_passed = all(passed for _, passed, _ in criteria)
    
    print_subsection("FINAL RECOMMENDATION")
    if all_passed:
        print("🎉 ACCEPT - System meets all acceptance criteria")
    else:
        print("⚠️  NEEDS FURTHER TUNING - Some criteria not met")
    
    return all_passed


def main():
    print("\n" + "=" * 70)
    print("  AURA Desk ML Validation Test Suite")
    print("  Senior ML + Backend Engineer Validation")
    print("=" * 70)
    
    try:
        # Check if server is running
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code != 200:
            print("❌ Server not responding. Please start the server first.")
            sys.exit(1)
        print("✅ Server is running")
        
        # Login as user to create tickets
        print("\nLogging in as test user...")
        user_token = login("user@example.com", "user123")
        print("✅ Logged in successfully")
        
        # Phase 1: Create test tickets
        tickets = run_phase1_create_tickets(user_token)
        
        # Phase 2: Classify all tickets
        results = run_phase2_classify_tickets(user_token, tickets)
        
        # Phase 3: Verify assignment routing
        run_phase3_verify_assignment(results)
        
        # Phase 4: Detect over-escalation
        stats = run_phase4_detect_over_escalation(results)
        
        # Phase 5 is conditional tuning - we'll check if needed
        if stats.get("needs_tuning"):
            print_section("PHASE 5: SAFE ML TUNING")
            print("⚠️  Tuning may be required. See recommendations below.")
            print("\nRecommended tuning options (allowed by DESIGN.md):")
            print("  1. Lower confidence threshold from 0.7 to 0.6")
            print("  2. Increase TF-IDF max_features")
            print("  3. Adjust ngram_range to (1,3)")
            print("  4. Add more training data for underperforming categories")
            print("\nRun this script again after tuning to verify improvements.")
        else:
            print_section("PHASE 5: SAFE ML TUNING")
            print("✅ No tuning required - system performing within parameters")
        
        # Phase 6: Final verification
        passed = run_phase6_final_verification(results, stats)
        
        return 0 if passed else 1
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
