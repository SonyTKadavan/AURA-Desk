#!/usr/bin/env python3
"""
Phase 1 Step 1 - SLA Foundation Tests
Tests all Phase 1 Step 1 features implemented:

1. SLA Policy Model with unique priority constraint
2. Ticket SLA columns (response/resolution due, breached, escalated)
3. SLA deadline calculation in assignment_service
4. Audit logging for SLA_DEADLINES_SET
5. Default SLA policies seeding
6. Determinism preservation (SLA does NOT affect assignment)
"""

import os
import sys
from datetime import datetime, timedelta

# Set JWT secret before importing settings
os.environ["AURA_JWT_SECRET"] = "test-secret-key-for-phase1-tests-minimum-32-chars"

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, inspect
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
        name="Test Customer",
        email="customer@test.com",
        hashed_password="test",
        role=UserRole.USER
    )
    db.add(customer)
    db.commit()
    
    # Create SLA policies
    sla_policies = [
        SLAPolicy(priority=TicketPriority.LOW, response_time_minutes=240, resolution_time_minutes=1440),
        SLAPolicy(priority=TicketPriority.MEDIUM, response_time_minutes=120, resolution_time_minutes=720),
        SLAPolicy(priority=TicketPriority.CRITICAL, response_time_minutes=30, resolution_time_minutes=240),
    ]
    for policy in sla_policies:
        db.add(policy)
    db.commit()
    
    return dept, skills, eng, customer, sla_policies


# =============================================================================
# TEST 1: SLA Policy Model
# =============================================================================
def test_sla_policy_model() -> tuple:
    """Test SLAPolicy table exists with correct structure."""
    print_header("TEST 1: SLA Policy Model")
    
    engine, db = create_test_db()
    
    try:
        from app.models import SLAPolicy, TicketPriority
        
        # Check table exists
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        test1_passed = 'sla_policies' in tables
        print_result("sla_policies table exists", test1_passed)
        
        if not test1_passed:
            return False, "Table missing"
        
        # Check columns
        columns = {col['name'] for col in inspector.get_columns('sla_policies')}
        expected_cols = {'id', 'priority', 'response_time_minutes', 'resolution_time_minutes', 
                         'created_at', 'updated_at', 'updated_by'}
        test2_passed = expected_cols.issubset(columns)
        print_result("SLAPolicy has required columns", test2_passed, f"Columns: {columns}")
        
        # Test uniqueness constraint on priority
        policy1 = SLAPolicy(priority=TicketPriority.LOW, response_time_minutes=100, resolution_time_minutes=500)
        db.add(policy1)
        db.commit()
        
        # Try to add duplicate priority
        policy2 = SLAPolicy(priority=TicketPriority.LOW, response_time_minutes=200, resolution_time_minutes=600)
        db.add(policy2)
        try:
            db.commit()
            test3_passed = False
            print_result("Enforces unique priority constraint", False, "Duplicate allowed")
        except Exception:
            db.rollback()
            test3_passed = True
            print_result("Enforces unique priority constraint", True)
        
        return all([test1_passed, test2_passed, test3_passed]), "SLA Policy model works"
    finally:
        db.close()


# =============================================================================
# TEST 2: Ticket SLA Columns
# =============================================================================
def test_ticket_sla_columns() -> tuple:
    """Test Ticket table has SLA columns."""
    print_header("TEST 2: Ticket SLA Columns")
    
    engine, db = create_test_db()
    
    try:
        # Check columns exist
        inspector = inspect(engine)
        columns = {col['name'] for col in inspector.get_columns('tickets')}
        
        expected_sla_cols = {
            'sla_response_due_at',
            'sla_resolution_due_at',
            'sla_response_breached',
            'sla_resolution_breached',
            'escalated',
            'escalated_at',
        }
        
        missing = expected_sla_cols - columns
        test1_passed = len(missing) == 0
        print_result(
            "All SLA columns exist",
            test1_passed,
            f"Missing: {missing}" if missing else "All found"
        )
        
        # Test default values
        from app.models import Ticket, TicketStatus, User, UserRole
        
        customer = User(name="Test", email="test@test.com", hashed_password="x", role=UserRole.USER)
        db.add(customer)
        db.commit()
        
        ticket = Ticket(
            ticket_id="TKT-SLA-001",
            title="Test SLA",
            description="Test",
            created_by=customer.id,
            status=TicketStatus.OPEN
        )
        db.add(ticket)
        db.commit()
        
        test2_passed = (
            ticket.sla_response_due_at is None and
            ticket.sla_resolution_due_at is None and
            ticket.sla_response_breached == False and
            ticket.sla_resolution_breached == False and
            ticket.escalated == False and
            ticket.escalated_at is None
        )
        print_result(
            "SLA columns have correct defaults",
            test2_passed,
            f"breached={ticket.sla_response_breached}, escalated={ticket.escalated}"
        )
        
        return all([test1_passed, test2_passed]), "Ticket SLA columns work"
    finally:
        db.close()


# =============================================================================
# TEST 3: SLA Deadline Calculation
# =============================================================================
def test_sla_deadline_calculation() -> tuple:
    """Test SLA deadlines are set on assignment."""
    print_header("TEST 3: SLA Deadline Calculation")
    
    engine, db = create_test_db()
    dept, skills, engineer, customer, sla_policies = setup_base_data(db)
    
    try:
        from app.models import Ticket, TicketStatus, TicketPriority
        from app.services.assignment_service import AssignmentService
        
        # Create classified ticket with priority
        ticket = Ticket(
            ticket_id="TKT-SLA-002",
            title="Network issue",
            description="My network is down",
            created_by=customer.id,
            status=TicketStatus.OPEN,
            ml_category="IT Support",
            ml_priority=TicketPriority.CRITICAL,
            ml_category_confidence=0.9,
            ml_priority_confidence=0.9,
            ml_final_confidence=0.9,
            is_ml_classified=True
        )
        db.add(ticket)
        db.commit()
        
        # Verify no SLA deadlines before assignment
        test1_passed = ticket.sla_response_due_at is None and ticket.sla_resolution_due_at is None
        print_result("No SLA before assignment", test1_passed)
        
        # Assign ticket
        before_assign = datetime.utcnow()
        service = AssignmentService(db)
        assignment = service.assign_ticket(ticket)
        after_assign = datetime.utcnow()
        
        test2_passed = assignment is not None
        print_result("Assignment successful", test2_passed)
        
        # Verify SLA deadlines set
        test3_passed = (
            ticket.sla_response_due_at is not None and
            ticket.sla_resolution_due_at is not None
        )
        print_result("SLA deadlines set after assignment", test3_passed)
        
        if test3_passed:
            # Verify deadline values (Critical: 30min response, 240min resolution)
            expected_response = before_assign + timedelta(minutes=30)
            expected_resolution = before_assign + timedelta(minutes=240)
            
            # Allow some tolerance for test execution time
            response_ok = (
                ticket.sla_response_due_at >= expected_response and
                ticket.sla_response_due_at <= after_assign + timedelta(minutes=30)
            )
            resolution_ok = (
                ticket.sla_resolution_due_at >= expected_resolution and
                ticket.sla_resolution_due_at <= after_assign + timedelta(minutes=240)
            )
            
            test4_passed = response_ok and resolution_ok
            print_result(
                "Deadline values correct (Critical: 30min, 240min)",
                test4_passed,
                f"Response: {ticket.sla_response_due_at}, Resolution: {ticket.sla_resolution_due_at}"
            )
        else:
            test4_passed = False
        
        return all([test1_passed, test2_passed, test3_passed, test4_passed]), "SLA deadline calculation works"
    finally:
        db.close()


# =============================================================================
# TEST 4: SLA Audit Logging
# =============================================================================
def test_sla_audit_logging() -> tuple:
    """Test audit log entry created for SLA_DEADLINES_SET."""
    print_header("TEST 4: SLA Audit Logging")
    
    engine, db = create_test_db()
    dept, skills, engineer, customer, sla_policies = setup_base_data(db)
    
    try:
        from app.models import Ticket, TicketStatus, TicketPriority
        from app.services.assignment_service import AssignmentService
        import io
        import sys
        
        # Create and assign ticket
        ticket = Ticket(
            ticket_id="TKT-SLA-003",
            title="Hardware issue",
            description="My hardware is broken",
            created_by=customer.id,
            status=TicketStatus.OPEN,
            ml_category="IT Support",
            ml_priority=TicketPriority.MEDIUM,
            ml_category_confidence=0.9,
            ml_priority_confidence=0.9,
            ml_final_confidence=0.9,
            is_ml_classified=True
        )
        db.add(ticket)
        db.commit()
        
        # Capture log output
        from app.core.logging import logger
        import logging
        
        captured_logs = []
        class LogCapture(logging.Handler):
            def emit(self, record):
                captured_logs.append(record.getMessage())
        
        capture_handler = LogCapture()
        logger.addHandler(capture_handler)
        
        try:
            service = AssignmentService(db)
            service.assign_ticket(ticket)
        finally:
            logger.removeHandler(capture_handler)
        
        # Check for SLA_DEADLINES_SET in captured logs
        sla_log_found = any("SLA_DEADLINES_SET" in log for log in captured_logs)
        test1_passed = sla_log_found
        print_result("SLA_DEADLINES_SET logged", test1_passed)
        
        # Verify log contains required fields
        sla_log = next((log for log in captured_logs if "SLA_DEADLINES_SET" in log), "")
        
        test2_passed = (
            "priority" in sla_log.lower() and
            "response_due_at" in sla_log and
            "resolution_due_at" in sla_log
        )
        print_result(
            "Log contains required fields",
            test2_passed,
            f"Found: priority, response_due_at, resolution_due_at"
        )
        
        test3_passed = "Medium" in sla_log
        print_result("Priority value in log matches ticket", test3_passed)
        
        return all([test1_passed, test2_passed, test3_passed]), "SLA audit logging works"
    finally:
        db.close()


# =============================================================================
# TEST 5: SLA Policy Seeding
# =============================================================================
def test_sla_policy_seeding() -> tuple:
    """Test default SLA policies are seeded correctly."""
    print_header("TEST 5: SLA Policy Seeding")
    
    engine, db = create_test_db()
    
    try:
        from app.models import SLAPolicy, TicketPriority
        from app.db.init_db import seed_sla_policies
        
        # Seed policies
        seed_sla_policies(db)
        db.commit()
        
        # Verify all three priorities have policies
        policies = db.query(SLAPolicy).all()
        test1_passed = len(policies) == 3
        print_result(f"Three policies created", test1_passed, f"Count: {len(policies)}")
        
        # Verify specific values
        low_policy = db.query(SLAPolicy).filter(SLAPolicy.priority == TicketPriority.LOW).first()
        medium_policy = db.query(SLAPolicy).filter(SLAPolicy.priority == TicketPriority.MEDIUM).first()
        critical_policy = db.query(SLAPolicy).filter(SLAPolicy.priority == TicketPriority.CRITICAL).first()
        
        test2_passed = (
            low_policy.response_time_minutes == 240 and
            low_policy.resolution_time_minutes == 1440
        )
        print_result("Low policy: 240min/1440min", test2_passed)
        
        test3_passed = (
            medium_policy.response_time_minutes == 120 and
            medium_policy.resolution_time_minutes == 720
        )
        print_result("Medium policy: 120min/720min", test3_passed)
        
        test4_passed = (
            critical_policy.response_time_minutes == 30 and
            critical_policy.resolution_time_minutes == 240
        )
        print_result("Critical policy: 30min/240min", test4_passed)
        
        # Test upsert-style: running again should not duplicate
        seed_sla_policies(db)
        db.commit()
        
        policies_after = db.query(SLAPolicy).all()
        test5_passed = len(policies_after) == 3
        print_result("Re-seeding does not duplicate", test5_passed)
        
        return all([test1_passed, test2_passed, test3_passed, test4_passed, test5_passed]), "SLA seeding works"
    finally:
        db.close()


# =============================================================================
# TEST 6: Determinism Preservation
# =============================================================================
def test_determinism_preservation() -> tuple:
    """Test that SLA does NOT affect assignment logic."""
    print_header("TEST 6: Determinism Preservation")
    
    engine, db = create_test_db()
    dept, skills, engineer, customer, sla_policies = setup_base_data(db)
    
    try:
        from app.models import Ticket, TicketStatus, TicketPriority, Engineer, User, UserRole
        from app.assignment.matcher import EngineerMatcher
        
        matcher = EngineerMatcher(db)
        
        # Create second engineer
        user2 = User(name="Engineer 2", email="eng2@test.com", hashed_password="test", role=UserRole.ENGINEER)
        db.add(user2)
        db.commit()
        
        eng2 = Engineer(user_id=user2.id, department_id=dept.id, is_available=True, max_tickets=10)
        eng2.skills.extend(skills)
        db.add(eng2)
        db.commit()
        
        # Test 1: Assignment logic doesn't use SLA at all
        # Create tickets with different priorities
        results = []
        for priority in [TicketPriority.LOW, TicketPriority.CRITICAL, TicketPriority.MEDIUM]:
            match = matcher.find_matching_engineer(
                category="IT Support",
                ticket_text="Network hardware issue",
                priority=priority.value
            )
            if match:
                results.append(match.engineer_id)
        
        # All should match same engineer (lowest load or first in order)
        test1_passed = len(set(results)) == 1  # Same engineer selected regardless of priority
        print_result(
            "Priority doesn't affect engineer selection",
            test1_passed,
            f"Results: {results}"
        )
        
        # Test 2: SLA columns don't affect round robin
        # Verify matcher._select_engineer doesn't reference SLA
        import inspect as py_inspect
        select_method_source = py_inspect.getsource(matcher._select_engineer)
        test2_passed = 'sla' not in select_method_source.lower()
        print_result("_select_engineer has no SLA references", test2_passed)
        
        # Test 3: Verify get_eligible_engineers doesn't use SLA
        eligible_source = py_inspect.getsource(matcher._get_eligible_engineers)
        test3_passed = 'sla' not in eligible_source.lower()
        print_result("_get_eligible_engineers has no SLA references", test3_passed)
        
        # Test 4: No background scheduler created
        # Just verify no scheduler imports in matcher
        matcher_file = py_inspect.getfile(EngineerMatcher)
        with open(matcher_file, 'r') as f:
            matcher_content = f.read().lower()
        
        test4_passed = 'scheduler' not in matcher_content and 'cron' not in matcher_content
        print_result("No scheduler in assignment logic", test4_passed)
        
        return all([test1_passed, test2_passed, test3_passed, test4_passed]), "Determinism preserved"
    finally:
        db.close()


# =============================================================================
# TEST 7: SLA Policy Not Found Error
# =============================================================================
def test_sla_policy_not_found() -> tuple:
    """Test clear error when SLA policy missing."""
    print_header("TEST 7: SLA Policy Not Found Handling")
    
    engine, db = create_test_db()
    
    try:
        from app.models import (
            User, UserRole, Engineer, Department, Skill, 
            Ticket, TicketStatus, TicketPriority, CategoryDepartmentMapping
        )
        from app.services.assignment_service import AssignmentService, SLAPolicyNotFoundError
        
        # Setup WITHOUT SLA policies
        dept = Department(name="IT Support", description="IT")
        db.add(dept)
        db.commit()
        
        mapping = CategoryDepartmentMapping(category="IT Support", department_id=dept.id)
        db.add(mapping)
        
        skill = Skill(name="network", description="Network")
        db.add(skill)
        db.commit()
        
        user = User(name="Engineer", email="eng@test.com", hashed_password="x", role=UserRole.ENGINEER)
        db.add(user)
        db.commit()
        
        eng = Engineer(user_id=user.id, department_id=dept.id, is_available=True, max_tickets=10)
        eng.skills.append(skill)
        db.add(eng)
        
        customer = User(name="Customer", email="cust@test.com", hashed_password="x", role=UserRole.USER)
        db.add(customer)
        db.commit()
        
        # Create ticket
        ticket = Ticket(
            ticket_id="TKT-NOSLA-001",
            title="No SLA Test",
            description="Testing missing policy",
            created_by=customer.id,
            status=TicketStatus.OPEN,
            ml_category="IT Support",
            ml_priority=TicketPriority.CRITICAL,
            ml_category_confidence=0.9,
            ml_priority_confidence=0.9,
            ml_final_confidence=0.9,
            is_ml_classified=True
        )
        db.add(ticket)
        db.commit()
        
        # Try to assign - should raise SLAPolicyNotFoundError
        service = AssignmentService(db)
        try:
            service.assign_ticket(ticket)
            test1_passed = False
            print_result("Raises error when SLA policy missing", False, "No error raised")
        except SLAPolicyNotFoundError as e:
            test1_passed = True
            print_result("Raises SLAPolicyNotFoundError", True)
            
            # Verify error message is clear
            test2_passed = "Critical" in str(e)
            print_result("Error mentions priority", test2_passed, str(e)[:80])
        except Exception as e:
            test1_passed = False
            test2_passed = False
            print_result("Raises error when SLA policy missing", False, f"Wrong error: {type(e)}")
        
        return all([test1_passed, test2_passed if 'test2_passed' in dir() else False]), "SLA error handling works"
    finally:
        db.close()


# =============================================================================
# MAIN
# =============================================================================
def run_all_tests():
    """Run all Phase 1 Step 1 tests."""
    print("\n" + "=" * 70)
    print("  PHASE 1 STEP 1 - SLA FOUNDATION TEST SUITE")
    print("=" * 70)
    print(f"  Time: {datetime.now().isoformat()}")
    print("=" * 70)
    
    results = []
    
    # Run all tests
    tests = [
        ("1. SLA Policy Model", test_sla_policy_model),
        ("2. Ticket SLA Columns", test_ticket_sla_columns),
        ("3. SLA Deadline Calculation", test_sla_deadline_calculation),
        ("4. SLA Audit Logging", test_sla_audit_logging),
        ("5. SLA Policy Seeding", test_sla_policy_seeding),
        ("6. Determinism Preservation", test_determinism_preservation),
        ("7. SLA Error Handling", test_sla_policy_not_found),
    ]
    
    for name, test_func in tests:
        try:
            passed, msg = test_func()
            results.append((name, passed, msg))
        except Exception as e:
            import traceback
            results.append((name, False, str(e)))
            print(f"  [✗ ERROR] {name}: {e}")
            traceback.print_exc()
    
    # Summary
    print("\n" + "=" * 70)
    print("  SUMMARY")
    print("=" * 70)
    
    passed_count = sum(1 for _, p, _ in results if p)
    total_count = len(results)
    
    for name, passed, msg in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  [{status}] {name}")
    
    print("\n" + "-" * 70)
    print(f"  Total: {passed_count}/{total_count} tests passed")
    
    if passed_count == total_count:
        print("  ✓ ALL PHASE 1 STEP 1 FEATURES VERIFIED")
    else:
        print(f"  ✗ {total_count - passed_count} test(s) failed")
    
    print("=" * 70)
    
    return passed_count == total_count


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
