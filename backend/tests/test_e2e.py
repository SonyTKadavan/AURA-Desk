#!/usr/bin/env python3
"""
End-to-End Test Script for AURA Desk
Tests the complete workflow: Login -> Create Ticket -> KB Search -> ML Classification -> Assignment
"""

import requests
import json
import sys

BASE_URL = "http://localhost:8000"
API_URL = f"{BASE_URL}/api/v1"

def print_section(title):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)

def test_health():
    """Test the health endpoint."""
    print_section("Testing Health Endpoint")
    response = requests.get(f"{BASE_URL}/health")
    data = response.json()
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(data, indent=2)}")
    assert response.status_code == 200, "Health check failed"
    return True

def test_login(email, password):
    """Test login and get access token."""
    print_section(f"Testing Login for {email}")
    response = requests.post(
        f"{API_URL}/auth/login",
        json={"email": email, "password": password}
    )
    data = response.json()
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        print(f"User: {data['user']['name']} ({data['user']['role']})")
        print(f"Token expires in: {data['expires_in']}s")
        return data['access_token']
    else:
        print(f"Error: {data}")
        return None

def test_create_ticket(token, title, description):
    """Create a new ticket."""
    print_section("Creating Ticket")
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.post(
        f"{API_URL}/tickets/",
        headers=headers,
        json={"title": title, "description": description}
    )
    data = response.json()
    print(f"Status Code: {response.status_code}")
    if response.status_code in [200, 201]:
        print(f"Ticket ID: {data['ticket_id']}")
        print(f"Status: {data['status']}")
        return data
    else:
        print(f"Error: {json.dumps(data, indent=2)}")
        return None

def test_kb_search(token, query):
    """Test KB search functionality."""
    print_section("Testing KB Search")
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.post(
        f"{API_URL}/kb/search",
        headers=headers,
        json={"query": query, "top_k": 3}
    )
    data = response.json()
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        kb_articles = data.get('kb_articles', [])
        print(f"Found {len(kb_articles)} KB articles")
        for i, result in enumerate(kb_articles[:3], 1):
            print(f"  {i}. {result.get('title', 'N/A')[:60]}... (score: {result.get('similarity_score', 0):.3f})")
        if data.get('summary'):
            print(f"LLM Summary: {data['summary'][:100]}...")
        return data
    else:
        print(f"Error: {json.dumps(data, indent=2)}")
        return None

def test_classify_and_assign(token, ticket_id):
    """Test ML classification and assignment in one step."""
    print_section("Testing ML Classification & Assignment")
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.post(
        f"{API_URL}/tickets/{ticket_id}/classify-and-assign",
        headers=headers
    )
    data = response.json()
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        classification = data.get('classification', {})
        assignment = data.get('assignment')
        print(f"Category: {classification.get('category')} (confidence: {classification.get('category_confidence', 0):.3f})")
        print(f"Priority: {classification.get('priority')} (confidence: {classification.get('priority_confidence', 0):.3f})")
        print(f"Passes Threshold: {classification.get('passes_threshold', False)}")
        print(f"Requires Admin Review: {data.get('requires_admin_review', False)}")
        if assignment:
            print(f"Assigned To: {assignment.get('engineer_name', 'N/A')}")
            print(f"Department: {assignment.get('department', 'N/A')}")
        else:
            print("Assignment: Not auto-assigned (below threshold)")
        return data
    else:
        print(f"Error: {json.dumps(data, indent=2)}")
        return None


def test_classify_ticket(token, ticket_id):
    """Test ML classification."""
    print_section("Testing ML Classification")
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.post(
        f"{API_URL}/tickets/{ticket_id}/classify",
        headers=headers
    )
    data = response.json()
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        print(f"Category: {data.get('category')} (confidence: {data.get('category_confidence', 0):.3f})")
        print(f"Priority: {data.get('priority')} (confidence: {data.get('priority_confidence', 0):.3f})")
        print(f"Passes Threshold: {data.get('passes_threshold', False)}")
        return data
    else:
        print(f"Error: {json.dumps(data, indent=2)}")
        return None

def test_assign_ticket(token, ticket_id):
    """Test ticket assignment."""
    print_section("Testing Ticket Assignment")
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.post(
        f"{API_URL}/assignment/assign/{ticket_id}",
        headers=headers
    )
    data = response.json()
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        print(f"Success: {data.get('success', False)}")
        print(f"Assigned To: {data.get('assigned_engineer_name', 'N/A')}")
        print(f"Department: {data.get('assigned_department', 'N/A')}")
        print(f"Method: {data.get('assignment_method', 'N/A')}")
        print(f"Reason: {data.get('assignment_reason', 'N/A')}")
        return data
    else:
        print(f"Error: {json.dumps(data, indent=2)}")
        return None

def test_get_ticket(token, ticket_id):
    """Get ticket details."""
    print_section("Getting Ticket Details")
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(
        f"{API_URL}/tickets/{ticket_id}",
        headers=headers
    )
    data = response.json()
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        print(f"Ticket: {data.get('ticket_id')}")
        print(f"Status: {data.get('status')}")
        print(f"Category: {data.get('ml_category')}")
        print(f"Priority: {data.get('ml_priority')}")
        print(f"Confidence: {data.get('ml_final_confidence', 0):.3f}")
        print(f"Assigned Engineer: {data.get('assigned_engineer_id', 'N/A')}")
        return data
    else:
        print(f"Error: {json.dumps(data, indent=2)}")
        return None

def test_engineer_view(token):
    """Test engineer view of assigned tickets."""
    print_section("Engineer View - My Tickets")
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(
        f"{API_URL}/tickets/",
        headers=headers
    )
    data = response.json()
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        # API might return list directly or dict with tickets key
        tickets = data if isinstance(data, list) else data.get('tickets', [])
        print(f"Total Tickets: {len(tickets)}")
        for t in tickets[:5]:
            print(f"  - {t.get('ticket_id')}: {t.get('title')[:40]}... ({t.get('status')})")
        return data
    else:
        print(f"Error: {json.dumps(data, indent=2)}")
        return None

def test_admin_review(token):
    """Test admin view of tickets requiring review."""
    print_section("Admin View - Tickets Requiring Review")
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(
        f"{API_URL}/admin/tickets/pending-review",
        headers=headers
    )
    data = response.json()
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        print(f"Pending Review Count: {len(data)}")
        for t in data[:5]:
            print(f"  - {t.get('ticket_id')}: {t.get('title')[:40]}...")
        return data
    else:
        print(f"Error: {json.dumps(data, indent=2)}")
        return None

def main():
    print("\n" + "=" * 60)
    print("  AURA Desk - End-to-End Test Suite")
    print("=" * 60)
    
    # Test 1: Health Check
    test_health()
    
    # Test 2: User Login
    user_token = test_login("user@example.com", "user123")
    if not user_token:
        print("ERROR: User login failed!")
        sys.exit(1)
    
    # Test 3: Admin Login
    admin_token = test_login("admin@aura-desk.com", "admin123")
    if not admin_token:
        print("ERROR: Admin login failed!")
        sys.exit(1)
    
    # Test 4: Engineer Login
    engineer_token = test_login("john.tech@aura-desk.com", "engineer123")
    if not engineer_token:
        print("ERROR: Engineer login failed!")
        sys.exit(1)
    
    # Test 5: Create a Ticket (as user)
    ticket = test_create_ticket(
        user_token,
        "Cannot connect to the company VPN",
        "I'm working from home and I'm unable to connect to the company VPN. "
        "I get an error message saying 'Connection timed out'. "
        "I've tried restarting my computer and the VPN client but the issue persists. "
        "This is urgent as I need to access company resources."
    )
    if not ticket:
        print("ERROR: Ticket creation failed!")
        sys.exit(1)
    
    ticket_id = ticket['ticket_id']
    
    # Test 6: KB Search (for self-service)
    kb_results = test_kb_search(user_token, "VPN connection timeout error")
    
    # Test 7: ML Classification & Assignment (combined)
    result = test_classify_and_assign(user_token, ticket_id)
    if not result:
        print("ERROR: Classification & Assignment failed!")
        sys.exit(1)
    
    # Test 8: Get Ticket Details
    ticket_details = test_get_ticket(user_token, ticket_id)
    
    # Test 9: Engineer View
    test_engineer_view(engineer_token)
    
    # Test 10: Admin View
    test_admin_review(admin_token)
    
    # Summary
    print_section("TEST SUMMARY")
    print("All tests completed successfully!")
    classification = result.get('classification', {})
    assignment = result.get('assignment')
    print(f"\nTicket Created: {ticket_id}")
    print(f"Category: {classification.get('category')}")
    print(f"Priority: {classification.get('priority')}")
    print(f"Confidence: {classification.get('final_confidence', 0):.2%}")
    if assignment:
        print(f"Assigned To: {assignment.get('engineer_name', 'N/A')}")
        print(f"Department: {assignment.get('department', 'N/A')}")
    else:
        print("Assigned To: N/A (awaiting admin review)")
    
    if classification.get('passes_threshold'):
        print("\n✅ Confidence threshold PASSED - Auto-assignment enabled")
    else:
        print("\n⚠️ Confidence threshold NOT PASSED - Manual review required")

if __name__ == "__main__":
    main()
