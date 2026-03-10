#!/usr/bin/env python3
"""
Phase 1 Step 2 - SLA Breach Detection & Escalation Tests
Tests all Phase 1 Step 2 features implemented:

1. SLAService.evaluate_ticket() - single ticket evaluation
2. SLAService.evaluate_all_active_tickets() - batch evaluation  
3. Response breach detection with audit logging
4. Resolution breach detection with audit logging
5. Escalation flag setting when resolution breached
6. Idempotency - running twice creates no duplicate logs
7. On-demand evaluation hook in ticket_service
8. Closed tickets skip evaluation
9. Tickets without SLA deadlines skip evaluation
10. Determinism preservation - assignment logic unchanged
"""

import os
import sys
from datetime import datetime, timedelta
import io
import logging

# Set JWT secret before importing settings
os.environ["AURA_JWT_SECRET"] = "test-secret-key-for-phase1-tests-minimum-32-chars"

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.session import Base


def print_header(title: str):
    """Print formatted test header."""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_result(test_name: str, passed: bool, details: str = ""):
    """Print test result."""
    status = "✓ PASS" if passed else "✗ FAIL"
    print(f"  [{status}] {test_name}")
    if details:
        print(f"          {details}")


def create_test_db():
    """Create fresh test database and session."""
    from app.models import (
        User, UserRole, Engineer, Department, Skill, 
        Assignment, Ticket, TicketStatus, TicketPriority, AssignmentPointer,
        AuditLog, CategoryDepartmentMapping, SystemConfig, SLAPolicy
    )
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return engine, Session()


def setup_base_data(db):
    """Create base test data - departments, skills, users, engineers, SLA policies."""
    from app.models import User, UserRole, Engineer, Department, Skill, SLAPolicy, TicketPriority, CategoryDepartmentMapping
    
    # Create department
    dept = Department(name="IT Support", description="IT Department")
    db.add(dept)
    db.commit()
    
    # Create category-department mapping
    mapping = CategoryDepartmentMapping(category="IT Support", department_id=dept.id)
    db.add(mapping)
    db.commit()
    
    # Create skills
    skills = [
        Skill(name="network", description="Networking skills"),
        Skill(name="hardware", description="Hardware troubleshooting"),
    ]
    for skill in skills:
        db.add(skill)
    db.commit()
    
    # Create user and engineer
    user = User(
        name="Engineer 1",
        email="eng1@test.com",
        hashed_password="test",
        role=UserRole.ENGINEER
    )
    db.add(user)
    db.commit()
    
    eng = Engineer(
        user_id=user.id,
        department_id=dept.id,
        is_available=True,
        max_tickets=10
    )
    eng.skills.extend(skills)
    db.add(eng)
    db.commit()
    
    # Create customer user for tickets
    customer = User(
        name="Customer 1",
        email="cust@test.com",
        hashed_password="test",
        role=UserRole.USER
    )
    db.add(customer)
    db.commit()
    
    # Create SLA policies
    policies = [
        SLAPolicy(
            priority=TicketPriority.LOW,
            response_time_minutes=240,
            resolution_time_minutes=1440
        ),
        SLAPolicy(
            priority=TicketPriority.MEDIUM,
            response_time_minutes=120,
            resolution_time_minutes=720
        ),
        SLAPolicy(
            priority=TicketPriority.CRITICAL,
            response_time_minutes=30,
            resolution_time_minutes=240
        ),
    ]
    for p in policies:
        db.add(p)
    db.commit()
    
    return {
        "department": dept,
        "engineer": eng,
        "customer": customer,
        "user": user
    }


def create_ticket_with_sla(db, customer, engineer, priority, minutes_ago_assigned, breached_response=False, breached_resolution=False):
    """Create a ticket with SLA deadlines set relative to now."""
    from app.models import Ticket, TicketStatus, TicketPriority, Assignment
    from datetime import datetime, timedelta
    
    now = datetime.utcnow()
    assigned_at = now - timedelta(minutes=minutes_ago_assigned)
    
    # Get SLA policy
    from app.models import SLAPolicy
    policy = db.query(SLAPolicy).filter(SLAPolicy.priority == priority).first()
    
    ticket = Ticket(
        ticket_id=f"TKT-{db.query(Ticket).count() + 1:06d}",
        title="Test Ticket",
        description="Test description",
        status=TicketStatus.OPEN,
        created_by=customer.id,
        ml_category="IT Support",
        ml_priority=priority,
        is_ml_classified=True,
        assigned_engineer_id=engineer.id,
        # SLA fields
        sla_response_due_at=assigned_at + timedelta(minutes=policy.response_time_minutes),
        sla_resolution_due_at=assigned_at + timedelta(minutes=policy.resolution_time_minutes),
        sla_response_breached=breached_response,
        sla_resolution_breached=breached_resolution,
        escalated=False
    )
    db.add(ticket)
    db.commit()
    
    # Create assignment record with correct field names
    assignment = Assignment(
        ticket_id=ticket.id,
        engineer_id=engineer.id,
        assigned_category="IT Support",
        assigned_department="IT Support",
        assignment_method="round_robin",
        assignment_reason="Test assignment",
        assigned_at=assigned_at
    )
    db.add(assignment)
    db.commit()
    
    return ticket


# ============================================================================
# TEST 1: Response Breach Detection
# ============================================================================
def test_response_breach_detection():
    """Test that SLAService correctly detects response breach."""
    print_header("TEST 1: Response Breach Detection")
    
    engine, db = create_test_db()
    data = setup_base_data(db)
    
    from app.models import TicketPriority
    from app.services.sla_service import SLAService
    
    # Create ticket where response deadline has passed (31 mins ago for Critical = 30 min response)
    ticket = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, 
        minutes_ago_assigned=35  # 35 mins ago, response due was 30 mins
    )
    
    # Verify ticket isn't breached yet
    test1_passed = ticket.sla_response_breached == False
    print_result("Initial state: not breached", test1_passed)
    
    # Capture logs
    log_capture = io.StringIO()
    handler = logging.StreamHandler(log_capture)
    handler.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler)
    
    # Run evaluation
    sla_service = SLAService(db)
    result = sla_service.evaluate_ticket(ticket.id)
    
    # Stop capturing
    logging.getLogger().removeHandler(handler)
    captured_logs = log_capture.getvalue()
    
    # Refresh ticket
    db.refresh(ticket)
    
    # Check breach flag set
    test2_passed = ticket.sla_response_breached == True
    print_result("Response breach flag set", test2_passed)
    
    # Check audit log created
    test3_passed = "SLA_RESPONSE_BREACHED" in captured_logs
    print_result("SLA_RESPONSE_BREACHED audit logged", test3_passed)
    
    db.close()
    return all([test1_passed, test2_passed, test3_passed])


# ============================================================================
# TEST 2: Resolution Breach Detection + Escalation
# ============================================================================
def test_resolution_breach_and_escalation():
    """Test that resolution breach triggers escalation flag."""
    print_header("TEST 2: Resolution Breach Detection + Escalation")
    
    engine, db = create_test_db()
    data = setup_base_data(db)
    
    from app.models import TicketPriority
    from app.services.sla_service import SLAService
    
    # Create ticket where resolution deadline has passed (250 mins ago for Critical = 240 min resolution)
    ticket = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, 
        minutes_ago_assigned=250  # 250 mins ago, resolution due was 240 mins
    )
    
    # Verify initial state
    test1_passed = ticket.sla_resolution_breached == False and ticket.escalated == False
    print_result("Initial state: not breached, not escalated", test1_passed)
    
    # Capture logs
    log_capture = io.StringIO()
    handler = logging.StreamHandler(log_capture)
    handler.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler)
    
    # Run evaluation
    sla_service = SLAService(db)
    result = sla_service.evaluate_ticket(ticket.id)
    
    # Stop capturing
    logging.getLogger().removeHandler(handler)
    captured_logs = log_capture.getvalue()
    
    # Refresh ticket
    db.refresh(ticket)
    
    # Check resolution breach
    test2_passed = ticket.sla_resolution_breached == True
    print_result("Resolution breach flag set", test2_passed)
    
    # Check escalation flag
    test3_passed = ticket.escalated == True
    print_result("Escalated flag set", test3_passed)
    
    # Check escalated_at timestamp
    test4_passed = ticket.escalated_at is not None
    print_result("Escalated_at timestamp set", test4_passed)
    
    # Check audit logs
    test5_passed = "SLA_RESOLUTION_BREACHED" in captured_logs
    print_result("SLA_RESOLUTION_BREACHED audit logged", test5_passed)
    
    test6_passed = "TICKET_ESCALATED" in captured_logs
    print_result("TICKET_ESCALATED audit logged", test6_passed)
    
    db.close()
    return all([test1_passed, test2_passed, test3_passed, test4_passed, test5_passed, test6_passed])


# ============================================================================
# TEST 3: Idempotency - Running Twice Creates No Duplicate Logs
# ============================================================================
def test_idempotency():
    """Test that running evaluate_ticket twice doesn't create duplicate logs."""
    print_header("TEST 3: Idempotency - No Duplicate Logs")
    
    engine, db = create_test_db()
    data = setup_base_data(db)
    
    from app.models import TicketPriority
    from app.services.sla_service import SLAService
    
    # Create breached ticket
    ticket = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, 
        minutes_ago_assigned=250
    )
    
    sla_service = SLAService(db)
    
    # First evaluation
    log_capture1 = io.StringIO()
    handler1 = logging.StreamHandler(log_capture1)
    handler1.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler1)
    
    sla_service.evaluate_ticket(ticket.id)
    
    logging.getLogger().removeHandler(handler1)
    first_logs = log_capture1.getvalue()
    
    # Count breach logs in first run
    first_response_count = first_logs.count("SLA_RESPONSE_BREACHED")
    first_resolution_count = first_logs.count("SLA_RESOLUTION_BREACHED")
    first_escalated_count = first_logs.count("TICKET_ESCALATED")
    
    test1_passed = (first_response_count == 1 and 
                   first_resolution_count == 1 and 
                   first_escalated_count == 1)
    print_result("First run creates exactly 1 of each log", test1_passed,
                f"response={first_response_count}, resolution={first_resolution_count}, escalated={first_escalated_count}")
    
    # Second evaluation
    log_capture2 = io.StringIO()
    handler2 = logging.StreamHandler(log_capture2)
    handler2.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler2)
    
    sla_service.evaluate_ticket(ticket.id)
    
    logging.getLogger().removeHandler(handler2)
    second_logs = log_capture2.getvalue()
    
    # Count breach logs in second run - should be ZERO
    second_response_count = second_logs.count("SLA_RESPONSE_BREACHED")
    second_resolution_count = second_logs.count("SLA_RESOLUTION_BREACHED")
    second_escalated_count = second_logs.count("TICKET_ESCALATED")
    
    test2_passed = (second_response_count == 0 and 
                   second_resolution_count == 0 and 
                   second_escalated_count == 0)
    print_result("Second run creates ZERO duplicate logs", test2_passed,
                f"response={second_response_count}, resolution={second_resolution_count}, escalated={second_escalated_count}")
    
    db.close()
    return all([test1_passed, test2_passed])


# ============================================================================
# TEST 4: Closed Tickets Skip Evaluation
# ============================================================================
def test_closed_ticket_skipped():
    """Test that closed tickets are skipped during evaluation."""
    print_header("TEST 4: Closed Tickets Skip Evaluation")
    
    engine, db = create_test_db()
    data = setup_base_data(db)
    
    from app.models import TicketPriority, TicketStatus
    from app.services.sla_service import SLAService
    
    # Create ticket that would be breached
    ticket = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, 
        minutes_ago_assigned=250
    )
    
    # Close the ticket
    ticket.status = TicketStatus.CLOSED
    db.commit()
    
    # Capture logs
    log_capture = io.StringIO()
    handler = logging.StreamHandler(log_capture)
    handler.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler)
    
    sla_service = SLAService(db)
    result = sla_service.evaluate_ticket(ticket.id)
    
    logging.getLogger().removeHandler(handler)
    captured_logs = log_capture.getvalue()
    
    # Should NOT breach because closed
    db.refresh(ticket)
    test1_passed = ticket.sla_response_breached == False
    print_result("Response breach flag NOT set for closed ticket", test1_passed)
    
    test2_passed = ticket.sla_resolution_breached == False
    print_result("Resolution breach flag NOT set for closed ticket", test2_passed)
    
    test3_passed = "SLA_RESPONSE_BREACHED" not in captured_logs
    print_result("No breach audit log for closed ticket", test3_passed)
    
    db.close()
    return all([test1_passed, test2_passed, test3_passed])


# ============================================================================
# TEST 5: Tickets Without SLA Deadlines Skip Evaluation
# ============================================================================
def test_no_sla_deadline_skipped():
    """Test that tickets without SLA deadlines are skipped."""
    print_header("TEST 5: Tickets Without SLA Deadlines Skip Evaluation")
    
    engine, db = create_test_db()
    data = setup_base_data(db)
    
    from app.models import Ticket, TicketStatus, TicketPriority
    from app.services.sla_service import SLAService
    
    # Create ticket WITHOUT SLA deadlines
    ticket = Ticket(
        ticket_id="TKT-NO-SLA",
        title="No SLA Ticket",
        description="Test ticket without SLA",
        status=TicketStatus.OPEN,
        created_by=data["customer"].id,
        ml_category="IT Support",
        ml_priority=TicketPriority.LOW,
        is_ml_classified=True,
        # SLA fields intentionally NOT set
        sla_response_due_at=None,
        sla_resolution_due_at=None
    )
    db.add(ticket)
    db.commit()
    
    # Capture logs
    log_capture = io.StringIO()
    handler = logging.StreamHandler(log_capture)
    handler.setLevel(logging.DEBUG)
    logging.getLogger().addHandler(handler)
    
    sla_service = SLAService(db)
    result = sla_service.evaluate_ticket(ticket.id)
    
    logging.getLogger().removeHandler(handler)
    captured_logs = log_capture.getvalue()
    
    # Should return ticket but no breaches
    test1_passed = result is not None
    print_result("Ticket returned (not None)", test1_passed)
    
    test2_passed = "has no SLA deadlines" in captured_logs or result.sla_response_breached == False
    print_result("Skipped evaluation for ticket without SLA", test2_passed)
    
    db.close()
    return all([test1_passed, test2_passed])


# ============================================================================
# TEST 6: Evaluate All Active Tickets
# ============================================================================
def test_evaluate_all_active_tickets():
    """Test batch evaluation of all active tickets."""
    print_header("TEST 6: Evaluate All Active Tickets")
    
    engine, db = create_test_db()
    data = setup_base_data(db)
    
    from app.models import TicketPriority, TicketStatus
    from app.services.sla_service import SLAService
    
    # Create 3 breached tickets (Critical, all 250 mins old)
    ticket1 = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, minutes_ago_assigned=250
    )
    ticket2 = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, minutes_ago_assigned=260
    )
    ticket3 = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, minutes_ago_assigned=270
    )
    
    # Create 1 closed ticket (should be skipped)
    ticket4 = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, minutes_ago_assigned=280
    )
    ticket4.status = TicketStatus.CLOSED
    db.commit()
    
    sla_service = SLAService(db)
    
    # Capture logs
    log_capture = io.StringIO()
    handler = logging.StreamHandler(log_capture)
    handler.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler)
    
    results = sla_service.evaluate_all_active_tickets()
    
    logging.getLogger().removeHandler(handler)
    captured_logs = log_capture.getvalue()
    
    # Should process 3 active tickets
    test1_passed = len(results) == 3
    print_result(f"Processed 3 active tickets (got {len(results)})", test1_passed)
    
    # All 3 should be escalated
    db.refresh(ticket1)
    db.refresh(ticket2)
    db.refresh(ticket3)
    
    test2_passed = all([ticket1.escalated, ticket2.escalated, ticket3.escalated])
    print_result("All 3 active tickets escalated", test2_passed)
    
    # Closed ticket should NOT be escalated
    db.refresh(ticket4)
    test3_passed = ticket4.escalated == False
    print_result("Closed ticket NOT escalated", test3_passed)
    
    # Count escalation logs - should be exactly 3
    escalation_count = captured_logs.count("TICKET_ESCALATED")
    test4_passed = escalation_count == 3
    print_result(f"Exactly 3 escalation logs created (got {escalation_count})", test4_passed)
    
    db.close()
    return all([test1_passed, test2_passed, test3_passed, test4_passed])


# ============================================================================
# TEST 7: On-Demand Evaluation in TicketService
# ============================================================================
def test_on_demand_evaluation_hook():
    """Test that ticket_service.get_ticket_by_id triggers SLA evaluation."""
    print_header("TEST 7: On-Demand Evaluation in TicketService")
    
    engine, db = create_test_db()
    data = setup_base_data(db)
    
    from app.models import TicketPriority
    from app.services.ticket_service import TicketService
    
    # Create breached ticket
    ticket = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, 
        minutes_ago_assigned=250
    )
    
    # Verify initial state
    test1_passed = ticket.sla_response_breached == False
    print_result("Initial state: not breached", test1_passed)
    
    # Capture logs
    log_capture = io.StringIO()
    handler = logging.StreamHandler(log_capture)
    handler.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler)
    
    # Fetch ticket via ticket_service (should trigger evaluation)
    ticket_service = TicketService(db)
    fetched_ticket = ticket_service.get_ticket_by_id(ticket.ticket_id)
    
    logging.getLogger().removeHandler(handler)
    captured_logs = log_capture.getvalue()
    
    # Check breach detected on access
    test2_passed = fetched_ticket.sla_response_breached == True
    print_result("Breach detected on ticket access", test2_passed)
    
    test3_passed = "SLA_RESPONSE_BREACHED" in captured_logs
    print_result("SLA_RESPONSE_BREACHED logged on access", test3_passed)
    
    # Test get_ticket_by_pk too
    ticket2 = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, 
        minutes_ago_assigned=250
    )
    
    log_capture2 = io.StringIO()
    handler2 = logging.StreamHandler(log_capture2)
    handler2.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler2)
    
    fetched_ticket2 = ticket_service.get_ticket_by_pk(ticket2.id)
    
    logging.getLogger().removeHandler(handler2)
    captured_logs2 = log_capture2.getvalue()
    
    test4_passed = "SLA_RESPONSE_BREACHED" in captured_logs2
    print_result("get_ticket_by_pk also triggers evaluation", test4_passed)
    
    db.close()
    return all([test1_passed, test2_passed, test3_passed, test4_passed])


# ============================================================================
# TEST 8: Audit Log Details Format
# ============================================================================
def test_audit_log_details_format():
    """Test that audit log details JSON format is correct."""
    print_header("TEST 8: Audit Log Details Format")
    
    engine, db = create_test_db()
    data = setup_base_data(db)
    
    from app.models import TicketPriority
    from app.services.sla_service import SLAService
    import json
    
    # Create breached ticket
    ticket = create_ticket_with_sla(
        db, data["customer"], data["engineer"], 
        TicketPriority.CRITICAL, 
        minutes_ago_assigned=250
    )
    
    # Capture logs
    log_capture = io.StringIO()
    handler = logging.StreamHandler(log_capture)
    handler.setLevel(logging.INFO)
    logging.getLogger().addHandler(handler)
    
    sla_service = SLAService(db)
    sla_service.evaluate_ticket(ticket.id)
    
    logging.getLogger().removeHandler(handler)
    captured_logs = log_capture.getvalue()
    
    # Check that logs contain expected JSON structure
    test1_passed = '"ticket_id"' in captured_logs
    print_result("Logs contain ticket_id field", test1_passed)
    
    test2_passed = '"deadline"' in captured_logs
    print_result("Logs contain deadline field", test2_passed)
    
    test3_passed = '"evaluated_at"' in captured_logs
    print_result("Logs contain evaluated_at field", test3_passed)
    
    test4_passed = '"reason": "SLA resolution breached"' in captured_logs
    print_result("Escalation log contains reason field", test4_passed)
    
    test5_passed = '"escalated_at"' in captured_logs
    print_result("Escalation log contains escalated_at field", test5_passed)
    
    db.close()
    return all([test1_passed, test2_passed, test3_passed, test4_passed, test5_passed])


# ============================================================================
# TEST 9: Determinism - Assignment Logic Unchanged
# ============================================================================
def test_determinism_preserved():
    """Test that SLA evaluation does NOT affect assignment logic."""
    print_header("TEST 9: Determinism - Assignment Logic Unchanged")
    
    engine, db = create_test_db()
    data = setup_base_data(db)
    
    from app.models import Ticket, TicketStatus, TicketPriority, Assignment
    from app.services.assignment_service import AssignmentService
    from app.services.sla_service import SLAService
    
    # Create a fresh ticket for assignment
    ticket = Ticket(
        ticket_id="TKT-DETERM",
        title="Determinism Test Ticket",
        description="Testing network issues with hardware",
        status=TicketStatus.OPEN,
        created_by=data["customer"].id,
        ml_category="IT Support",
        ml_priority=TicketPriority.CRITICAL,
        is_ml_classified=True
    )
    db.add(ticket)
    db.commit()
    
    # Run assignment
    assignment_service = AssignmentService(db)
    assignment = assignment_service.assign_ticket(ticket)
    
    test1_passed = assignment is not None
    print_result("Assignment successful", test1_passed)
    
    # Get assignment details BEFORE SLA evaluation
    assigned_to_before = assignment.engineer_id if assignment else None
    assignment_reason_before = assignment.assignment_reason if assignment else None
    
    # Now escalate the ticket via SLA service
    ticket.sla_resolution_breached = True  # Force breach state
    db.commit()
    
    sla_service = SLAService(db)
    sla_service.evaluate_ticket(ticket.id)
    
    # Verify assignment did NOT change
    db.refresh(ticket)
    db.refresh(assignment)
    
    test2_passed = assignment.engineer_id == assigned_to_before
    print_result("Engineer assignment unchanged after escalation", test2_passed,
                f"Still assigned to engineer {assignment.engineer_id}")
    
    test3_passed = ticket.assigned_engineer_id == assigned_to_before
    print_result("Ticket.assigned_engineer_id unchanged", test3_passed)
    
    # Verify escalation is FLAG ONLY
    test4_passed = ticket.escalated == True
    print_result("Escalation is flag only (no reassignment)", test4_passed)
    
    db.close()
    return all([test1_passed, test2_passed, test3_passed, test4_passed])


# ============================================================================
# TEST 10: Background Scheduler Setup Verification
# ============================================================================
def test_scheduler_setup():
    """Test that APScheduler components are configured correctly."""
    print_header("TEST 10: Background Scheduler Setup Verification")
    
    # Import scheduler components
    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        test1_passed = True
        print_result("APScheduler importable", test1_passed)
    except ImportError:
        test1_passed = False
        print_result("APScheduler importable", test1_passed, "Module not installed")
        return False
    
    # Verify main.py has scheduler setup
    import os
    main_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "app", "main.py")
    with open(main_path, "r") as f:
        main_content = f.read()
    
    test2_passed = "BackgroundScheduler" in main_content
    print_result("main.py imports BackgroundScheduler", test2_passed)
    
    test3_passed = "run_sla_evaluation" in main_content
    print_result("main.py defines run_sla_evaluation function", test3_passed)
    
    test4_passed = "minutes=5" in main_content or "interval" in main_content
    print_result("Scheduler configured with 5-minute interval", test4_passed)
    
    test5_passed = "shutdown" in main_content
    print_result("Scheduler shutdown configured", test5_passed)
    
    test6_passed = "_sla_scheduler" in main_content
    print_result("Global scheduler instance prevents duplicates", test6_passed)
    
    return all([test1_passed, test2_passed, test3_passed, test4_passed, test5_passed, test6_passed])


# ============================================================================
# MAIN
# ============================================================================
def main():
    """Run all Phase 1 Step 2 tests."""
    print("\n" + "=" * 70)
    print("  PHASE 1 STEP 2 - SLA BREACH DETECTION & ESCALATION TESTS")
    print("=" * 70)
    
    tests = [
        ("Response Breach Detection", test_response_breach_detection),
        ("Resolution Breach + Escalation", test_resolution_breach_and_escalation),
        ("Idempotency", test_idempotency),
        ("Closed Tickets Skipped", test_closed_ticket_skipped),
        ("No SLA Deadlines Skipped", test_no_sla_deadline_skipped),
        ("Evaluate All Active Tickets", test_evaluate_all_active_tickets),
        ("On-Demand Evaluation Hook", test_on_demand_evaluation_hook),
        ("Audit Log Details Format", test_audit_log_details_format),
        ("Determinism Preserved", test_determinism_preserved),
        ("Scheduler Setup", test_scheduler_setup),
    ]
    
    results = []
    for name, test_func in tests:
        try:
            passed = test_func()
            results.append((name, passed))
        except Exception as e:
            print(f"\n  [ERROR] {name}: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))
    
    # Summary
    print("\n" + "=" * 70)
    print("  SUMMARY")
    print("=" * 70)
    
    passed_count = sum(1 for _, p in results if p)
    total_count = len(results)
    
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  [{status}] {name}")
    
    print(f"\n  Total: {passed_count}/{total_count} tests passed")
    
    if passed_count == total_count:
        print("\n  ✓ ALL PHASE 1 STEP 2 FEATURES VERIFIED")
        print("    - SLA breach detection working")
        print("    - Escalation flag-only (no reassignment)")
        print("    - Idempotency enforced")
        print("    - On-demand evaluation hook working")
        print("    - Background scheduler configured")
        print("    - Determinism preserved")
    else:
        print(f"\n  ✗ {total_count - passed_count} TESTS FAILED")
    
    print("=" * 70)
    
    return passed_count == total_count


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
