#!/usr/bin/env python3
"""
Phase 0 - Architectural Stabilization Tests
Tests all Phase 0 features implemented:

1. Removed derived state (current_ticket_count)
2. True DB-backed round robin (AssignmentPointer)
3. Removed hardcoded skill keywords
4. Secure JWT configuration (AURA_JWT_SECRET required)
5. Delegation model column (delegation_level)
"""

import os
import sys
from datetime import datetime

# Set JWT secret before importing settings
os.environ["AURA_JWT_SECRET"] = "test-secret-key-for-phase0-tests-minimum-32-chars"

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
    # Import all models to register them with Base.metadata
    from app.models import (
        User, UserRole, Engineer, Department, Skill, 
        Assignment, Ticket, TicketStatus, AssignmentPointer,
        AuditLog, CategoryDepartmentMapping, SystemConfig
    )
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return engine, Session()


def setup_base_data(db):
    """Create base test data - departments, skills, users, engineers."""
    from app.models import User, UserRole, Engineer, Department, Skill
    
    # Create department
    dept = Department(name="IT Support", description="IT Department")
    db.add(dept)
    db.commit()
    
    # Create skills (DB-defined only)
    skills = [
        Skill(name="network", description="Networking skills"),
        Skill(name="hardware", description="Hardware troubleshooting"),
        Skill(name="software", description="Software support"),
        Skill(name="python", description="Python programming"),
    ]
    for skill in skills:
        db.add(skill)
    db.commit()
    
    # Create users and engineers
    engineers = []
    for i in range(3):
        user = User(
            name=f"Engineer {i+1}",
            email=f"eng{i+1}@test.com",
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
        # Assign skills
        if i == 0:
            eng.skills.append(skills[0])  # network
            eng.skills.append(skills[1])  # hardware
        elif i == 1:
            eng.skills.append(skills[2])  # software
            eng.skills.append(skills[3])  # python
        else:
            eng.skills.append(skills[0])  # network
            eng.skills.append(skills[2])  # software
        
        db.add(eng)
        db.commit()
        engineers.append(eng)
    
    # Create a customer user for tickets
    customer = User(
        name="Test Customer",
        email="customer@test.com",
        hashed_password="test",
        role=UserRole.USER
    )
    db.add(customer)
    db.commit()
    
    return dept, skills, engineers, customer


# =============================================================================
# TEST 1: Engineer Model - No current_ticket_count
# =============================================================================
def test_engineer_no_current_ticket_count() -> tuple:
    """Verify Engineer model no longer has current_ticket_count column."""
    print_header("TEST 1: Engineer Model - Removed current_ticket_count")
    
    engine, db = create_test_db()
    dept, skills, engineers, customer = setup_base_data(db)
    
    try:
        from app.assignment.matcher import EngineerMatcher
        
        # Use SQLAlchemy inspector to check actual table columns
        inspector = inspect(engine)
        columns = [col['name'] for col in inspector.get_columns('engineers')]
        
        has_column = 'current_ticket_count' in columns
        test1_passed = not has_column
        
        print_result(
            "Engineer table lacks current_ticket_count column",
            test1_passed,
            f"Columns: {columns}"
        )
        
        # Also verify dynamically computed load
        matcher = EngineerMatcher(db)
        eng = engineers[0]
        load = matcher._get_active_ticket_count(eng.id)
        
        test2_passed = load == 0
        print_result(
            "Dynamic load calculation works",
            test2_passed,
            f"Load for engineer {eng.id}: {load}"
        )
        
        return test1_passed and test2_passed, "No current_ticket_count column"
    finally:
        db.close()


# =============================================================================
# TEST 2: Dynamic Load Calculation
# =============================================================================
def test_dynamic_load_calculation() -> tuple:
    """Test that load is computed dynamically from tickets."""
    print_header("TEST 2: Dynamic Load Calculation")
    
    engine, db = create_test_db()
    dept, skills, engineers, customer = setup_base_data(db)
    
    try:
        from app.models import Ticket, TicketStatus
        from app.assignment.matcher import EngineerMatcher, ACTIVE_STATUSES
        
        matcher = EngineerMatcher(db)
        eng = engineers[0]
        
        # Initial load should be 0
        initial_load = matcher._get_active_ticket_count(eng.id)
        test1_passed = initial_load == 0
        print_result("Initial load is 0", test1_passed, f"Load: {initial_load}")
        
        # Create some tickets
        statuses = [TicketStatus.OPEN, TicketStatus.IN_PROGRESS, TicketStatus.WAITING, TicketStatus.RESOLVED]
        for i, status in enumerate(statuses):
            ticket = Ticket(
                ticket_id=f"TKT-LOAD-{i+1:03d}",
                title=f"Test Ticket {i+1}",
                description="Test description",
                created_by=customer.id,
                status=status,
                assigned_engineer_id=eng.id
            )
            db.add(ticket)
        db.commit()
        
        # Load should count only active statuses (OPEN, IN_PROGRESS, WAITING)
        new_load = matcher._get_active_ticket_count(eng.id)
        test2_passed = new_load == 3  # OPEN, IN_PROGRESS, WAITING (not RESOLVED)
        print_result(
            "Load counts only active statuses",
            test2_passed,
            f"Expected 3, got {new_load} (OPEN, IN_PROGRESS, WAITING)"
        )
        
        # Verify ACTIVE_STATUSES constant
        expected = {TicketStatus.OPEN, TicketStatus.IN_PROGRESS, TicketStatus.WAITING}
        test3_passed = set(ACTIVE_STATUSES) == expected
        print_result(
            "ACTIVE_STATUSES correctly defined",
            test3_passed,
            f"ACTIVE_STATUSES: {[s.value for s in ACTIVE_STATUSES]}"
        )
        
        return all([test1_passed, test2_passed, test3_passed]), "Dynamic load works"
    finally:
        db.close()


# =============================================================================
# TEST 3: AssignmentPointer Model Exists
# =============================================================================
def test_assignment_pointer_model() -> tuple:
    """Test AssignmentPointer table exists with correct structure."""
    print_header("TEST 3: AssignmentPointer Model")
    
    engine, db = create_test_db()
    dept, skills, engineers, customer = setup_base_data(db)
    
    try:
        from app.models import AssignmentPointer
        
        # Check table exists
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        test1_passed = 'assignment_pointers' in tables
        print_result("assignment_pointers table exists", test1_passed, f"Tables found: {len(tables)}")
        
        if not test1_passed:
            return False, "Table missing"
        
        # Check columns
        columns = {col['name'] for col in inspector.get_columns('assignment_pointers')}
        expected_cols = {'id', 'department_id', 'last_assigned_engineer_id', 'updated_at'}
        test2_passed = expected_cols.issubset(columns)
        print_result(
            "AssignmentPointer has required columns",
            test2_passed,
            f"Columns: {columns}"
        )
        
        # Test creating and querying pointer
        pointer = AssignmentPointer(
            department_id=dept.id,
            last_assigned_engineer_id=engineers[0].id
        )
        db.add(pointer)
        db.commit()
        
        fetched = db.query(AssignmentPointer).filter(
            AssignmentPointer.department_id == dept.id
        ).first()
        
        test3_passed = (
            fetched is not None and 
            fetched.last_assigned_engineer_id == engineers[0].id
        )
        print_result(
            "AssignmentPointer CRUD works",
            test3_passed,
            f"Pointer: dept={dept.id}, last_eng={fetched.last_assigned_engineer_id if fetched else None}"
        )
        
        return all([test1_passed, test2_passed, test3_passed]), "AssignmentPointer works"
    finally:
        db.close()


# =============================================================================
# TEST 4: Round Robin with DB-backed Pointer
# =============================================================================
def test_round_robin_db_backed() -> tuple:
    """Test true round-robin with DB-backed pointer."""
    print_header("TEST 4: True Round Robin with DB Pointer")
    
    engine, db = create_test_db()
    dept, skills, engineers, customer = setup_base_data(db)
    
    try:
        from app.models import AssignmentPointer
        from app.assignment.matcher import EngineerMatcher
        
        matcher = EngineerMatcher(db)
        
        # Clear any existing pointer
        db.query(AssignmentPointer).filter(
            AssignmentPointer.department_id == dept.id
        ).delete()
        db.commit()
        
        # Mock scored engineers (simulating engineers with equal scores)
        scored_engineers = [
            {"engineer": eng, "score": 0.0, "active_load": 0, "matched_skills": []}
            for eng in engineers
        ]
        
        # First selection - should start from first engineer (id order)
        selected1 = matcher._select_round_robin(scored_engineers, dept.id)
        first_eng_id = selected1["engineer"].id
        test1_passed = first_eng_id == min(eng.id for eng in engineers)
        print_result(
            "First RR selection is lowest ID engineer",
            test1_passed,
            f"Selected engineer_id: {first_eng_id}"
        )
        
        # Check pointer was updated
        pointer = db.query(AssignmentPointer).filter(
            AssignmentPointer.department_id == dept.id
        ).first()
        test2_passed = pointer is not None and pointer.last_assigned_engineer_id == first_eng_id
        print_result(
            "Pointer created/updated in DB",
            test2_passed,
            f"Pointer last_assigned_engineer_id: {pointer.last_assigned_engineer_id if pointer else None}"
        )
        
        # Second selection - should be next engineer
        selected2 = matcher._select_round_robin(scored_engineers, dept.id)
        second_eng_id = selected2["engineer"].id
        test3_passed = second_eng_id != first_eng_id
        print_result(
            "RR rotates to next engineer",
            test3_passed,
            f"Previous: {first_eng_id}, Next: {second_eng_id}"
        )
        
        # Verify pointer updated again
        db.refresh(pointer)
        test4_passed = pointer.last_assigned_engineer_id == second_eng_id
        print_result(
            "Pointer persists rotation state",
            test4_passed,
            f"Pointer now: {pointer.last_assigned_engineer_id}"
        )
        
        return all([test1_passed, test2_passed, test3_passed, test4_passed]), "Round robin works"
    finally:
        db.close()


# =============================================================================
# TEST 5: No Hardcoded Skill Keywords
# =============================================================================
def test_no_hardcoded_keywords() -> tuple:
    """Test that skill keywords come only from DB."""
    print_header("TEST 5: DB-Only Skill Keywords")
    
    engine, db = create_test_db()
    dept, skills, engineers, customer = setup_base_data(db)
    
    try:
        from app.assignment.matcher import EngineerMatcher
        
        matcher = EngineerMatcher(db)
        
        # Get keywords from matcher
        db_skills = matcher._get_all_skill_keywords()
        
        # These should be our DB-defined skills
        expected = {"network", "hardware", "software", "python"}
        test1_passed = db_skills == expected
        print_result(
            "Keywords match DB-defined skills",
            test1_passed,
            f"DB skills: {sorted(db_skills)}"
        )
        
        # Test keyword extraction from text
        test_text = "I have a network issue with my python application and hardware problem"
        extracted = matcher._extract_keywords(test_text)
        expected_extracted = {"network", "python", "hardware"}
        test2_passed = extracted == expected_extracted
        print_result(
            "Extracts only DB-defined keywords",
            test2_passed,
            f"Extracted: {sorted(extracted)}"
        )
        
        # Verify hardcoded keywords NOT present (like 'vpn', 'router' which were in old code)
        old_hardcoded = {"vpn", "router", "firewall", "printer", "monitor"}
        test3_passed = len(db_skills.intersection(old_hardcoded)) == 0
        print_result(
            "No old hardcoded keywords present",
            test3_passed,
            f"Old keywords not in DB: {old_hardcoded}"
        )
        
        return all([test1_passed, test2_passed, test3_passed]), "DB-only keywords"
    finally:
        db.close()


# =============================================================================
# TEST 6: JWT Configuration Security
# =============================================================================
def test_jwt_security() -> tuple:
    """Test JWT secret is required from environment."""
    print_header("TEST 6: JWT Configuration Security")
    
    # Test that settings require AURA_JWT_SECRET
    # (We set it at the top of file, so this should work)
    try:
        from app.core.config import Settings, get_settings
        get_settings.cache_clear()
        settings = Settings()
        test1_passed = settings.JWT_SECRET_KEY == os.environ["AURA_JWT_SECRET"]
        print_result(
            "JWT_SECRET_KEY matches AURA_JWT_SECRET env var",
            test1_passed,
            f"Length: {len(settings.JWT_SECRET_KEY)} chars"
        )
    except Exception as e:
        test1_passed = False
        print_result("JWT configuration works", False, str(e))
    
    # Test minimum length validation (should be 32 chars)
    original_secret = os.environ.get("AURA_JWT_SECRET")
    try:
        os.environ["AURA_JWT_SECRET"] = "too-short"
        from pydantic import ValidationError
        from app.core.config import Settings, get_settings
        get_settings.cache_clear()
        try:
            bad_settings = Settings()
            test2_passed = False
            print_result("Rejects short JWT secret", False, "Should have raised error")
        except ValidationError:
            test2_passed = True
            print_result("Rejects short JWT secret (<32 chars)", True)
    finally:
        os.environ["AURA_JWT_SECRET"] = original_secret
        from app.core.config import get_settings
        get_settings.cache_clear()
    
    return all([test1_passed, test2_passed]), "JWT security enforced"


# =============================================================================
# TEST 7: Delegation Level Column
# =============================================================================
def test_delegation_level_column() -> tuple:
    """Test delegation_level column exists in assignments."""
    print_header("TEST 7: Delegation Level Column")
    
    engine, db = create_test_db()
    dept, skills, engineers, customer = setup_base_data(db)
    
    try:
        from app.models import Assignment, Ticket, TicketStatus
        
        # Check column exists
        inspector = inspect(engine)
        columns = {col['name'] for col in inspector.get_columns('assignments')}
        test1_passed = 'delegation_level' in columns
        print_result(
            "delegation_level column exists",
            test1_passed,
            f"Found {len(columns)} columns in assignments table"
        )
        
        # Create test ticket
        ticket = Ticket(
            ticket_id="TKT-DEL-001",
            title="Test Delegation",
            description="Test",
            created_by=customer.id,
            status=TicketStatus.OPEN
        )
        db.add(ticket)
        db.commit()
        
        # Test default value (SYSTEM)
        assignment = Assignment(
            ticket_id=ticket.id,
            engineer_id=engineers[0].id,
            assigned_category="test",
            assigned_department="IT Support",
            assignment_method="test",
            assignment_reason="Test reason"
        )
        db.add(assignment)
        db.commit()
        
        test2_passed = assignment.delegation_level == "SYSTEM"
        print_result(
            "Default delegation_level is 'SYSTEM'",
            test2_passed,
            f"Got: {assignment.delegation_level}"
        )
        
        # Test setting ADMIN_OVERRIDE
        assignment.delegation_level = "ADMIN_OVERRIDE"
        db.commit()
        db.refresh(assignment)
        
        test3_passed = assignment.delegation_level == "ADMIN_OVERRIDE"
        print_result(
            "Can set ADMIN_OVERRIDE",
            test3_passed,
            f"Got: {assignment.delegation_level}"
        )
        
        # Test TECH_LEAD_OVERRIDE
        assignment.delegation_level = "TECH_LEAD_OVERRIDE"
        db.commit()
        db.refresh(assignment)
        
        test4_passed = assignment.delegation_level == "TECH_LEAD_OVERRIDE"
        print_result(
            "Can set TECH_LEAD_OVERRIDE",
            test4_passed,
            f"Got: {assignment.delegation_level}"
        )
        
        return all([test1_passed, test2_passed, test3_passed, test4_passed]), "Delegation level works"
    finally:
        db.close()


# =============================================================================
# TEST 8: Deterministic Ordering
# =============================================================================
def test_deterministic_ordering() -> tuple:
    """Test deterministic engineer ordering when scores are equal."""
    print_header("TEST 8: Deterministic Ordering")
    
    engine, db = create_test_db()
    dept, skills, engineers, customer = setup_base_data(db)
    
    try:
        import random
        from app.assignment.matcher import EngineerMatcher
        
        matcher = EngineerMatcher(db)
        
        # Create scored engineers with equal scores and loads
        scored_engineers = [
            {"engineer": eng, "score": 0.5, "active_load": 2, "matched_skills": ["network"]}
            for eng in engineers
        ]
        
        # Shuffle to simulate non-deterministic input
        random.seed(42)
        random.shuffle(scored_engineers)
        
        # Selection should always be deterministic (lowest engineer_id)
        selected = matcher._select_engineer(scored_engineers, "lowest_load", dept.id)
        expected_id = min(eng.id for eng in engineers)
        
        test1_passed = selected["engineer"].id == expected_id
        print_result(
            "Equal scores -> lowest engineer_id selected",
            test1_passed,
            f"Expected id={expected_id}, got id={selected['engineer'].id}"
        )
        
        # Run multiple times to ensure consistency
        results = []
        for _ in range(5):
            random.shuffle(scored_engineers)
            sel = matcher._select_engineer(scored_engineers, "lowest_load", dept.id)
            results.append(sel["engineer"].id)
        
        test2_passed = len(set(results)) == 1 and results[0] == expected_id
        print_result(
            "Selection is consistent across runs",
            test2_passed,
            f"Results: {results}"
        )
        
        return all([test1_passed, test2_passed]), "Determinism verified"
    finally:
        db.close()


# =============================================================================
# MAIN
# =============================================================================
def run_all_tests():
    """Run all Phase 0 tests."""
    print("\n" + "=" * 70)
    print("  PHASE 0 - ARCHITECTURAL STABILIZATION TEST SUITE")
    print("=" * 70)
    print(f"  Time: {datetime.now().isoformat()}")
    print("=" * 70)
    
    results = []
    
    # Run all tests
    tests = [
        ("1. No current_ticket_count", test_engineer_no_current_ticket_count),
        ("2. Dynamic Load Calculation", test_dynamic_load_calculation),
        ("3. AssignmentPointer Model", test_assignment_pointer_model),
        ("4. Round Robin DB-backed", test_round_robin_db_backed),
        ("5. DB-Only Keywords", test_no_hardcoded_keywords),
        ("6. JWT Security", test_jwt_security),
        ("7. Delegation Level", test_delegation_level_column),
        ("8. Deterministic Ordering", test_deterministic_ordering),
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
        print("  ✓ ALL PHASE 0 FEATURES VERIFIED")
    else:
        print(f"  ✗ {total_count - passed_count} test(s) failed")
    
    print("=" * 70)
    
    return passed_count == total_count


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
