#!/usr/bin/env python3
"""
Phase 2 Step 2 - Department-Scoped Read APIs Tests
Tests all Phase 2 Step 2 features implemented:

1. Tech Lead sees only their department tickets
2. Tech Lead cannot see other department tickets
3. Admin sees all tickets across departments
4. Status filter works correctly
5. Escalated filter works correctly
6. SLA breach filters work correctly
7. Priority filter works correctly
8. Combined filters work correctly
9. Unauthorized role (USER) denied access
10. Engineer role denied access
"""

import os
import sys
from datetime import datetime, timedelta
import io
import logging

# Set JWT secret before importing settings
os.environ["AURA_JWT_SECRET"] = "test-secret-key-for-phase2-tests-minimum-32-chars"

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


def setup_multi_department_data(db):
    """Create test data with multiple departments for read API testing."""
    from app.models import (
        User, UserRole, Engineer, Department, Skill, 
        SLAPolicy, TicketPriority, CategoryDepartmentMapping, AssignmentPointer,
        Ticket, TicketStatus
    )
    
    # Create two departments
    dept_it = Department(name="IT Support", description="IT Department")
    dept_hr = Department(name="HR Support", description="HR Department")
    db.add(dept_it)
    db.add(dept_hr)
    db.commit()
    
    # Create category-department mappings
    mapping_it = CategoryDepartmentMapping(category="IT Support", department_id=dept_it.id)
    mapping_hr = CategoryDepartmentMapping(category="HR Support", department_id=dept_hr.id)
    db.add(mapping_it)
    db.add(mapping_hr)
    db.commit()
    
    # Create skills
    skill_network = Skill(name="network", description="Networking skills")
    skill_hr = Skill(name="hr_policies", description="HR policies")
    db.add(skill_network)
    db.add(skill_hr)
    db.commit()
    
    # Create SLA policies
    sla_critical = SLAPolicy(
        priority=TicketPriority.CRITICAL,
        response_time_minutes=30,
        resolution_time_minutes=240
    )
    sla_medium = SLAPolicy(
        priority=TicketPriority.MEDIUM,
        response_time_minutes=120,
        resolution_time_minutes=480
    )
    sla_low = SLAPolicy(
        priority=TicketPriority.LOW,
        response_time_minutes=480,
        resolution_time_minutes=1440
    )
    db.add_all([sla_critical, sla_medium, sla_low])
    db.commit()
    
    # Create Admin user (no engineer record needed)
    admin_user = User(
        name="Admin User",
        email="admin@test.com",
        hashed_password="test",
        role=UserRole.ADMIN
    )
    db.add(admin_user)
    db.commit()
    
    # Create regular USER (should be denied access)
    regular_user = User(
        name="Regular User",
        email="user@test.com",
        hashed_password="test",
        role=UserRole.USER
    )
    db.add(regular_user)
    db.commit()
    
    # Create Tech Lead in IT department
    tech_lead_it_user = User(
        name="IT Tech Lead",
        email="techlead_it@test.com",
        hashed_password="test",
        role=UserRole.TECH_LEAD
    )
    db.add(tech_lead_it_user)
    db.commit()
    
    tech_lead_it_engineer = Engineer(
        user_id=tech_lead_it_user.id,
        department_id=dept_it.id,
        is_available=True,
        max_tickets=10
    )
    tech_lead_it_engineer.skills.append(skill_network)
    db.add(tech_lead_it_engineer)
    db.commit()
    
    # Create Tech Lead in HR department
    tech_lead_hr_user = User(
        name="HR Tech Lead",
        email="techlead_hr@test.com",
        hashed_password="test",
        role=UserRole.TECH_LEAD
    )
    db.add(tech_lead_hr_user)
    db.commit()
    
    tech_lead_hr_engineer = Engineer(
        user_id=tech_lead_hr_user.id,
        department_id=dept_hr.id,
        is_available=True,
        max_tickets=10
    )
    tech_lead_hr_engineer.skills.append(skill_hr)
    db.add(tech_lead_hr_engineer)
    db.commit()
    
    # Create Engineer in IT department
    eng_it_user = User(
        name="Engineer IT",
        email="eng_it@test.com",
        hashed_password="test",
        role=UserRole.ENGINEER
    )
    db.add(eng_it_user)
    db.commit()
    
    eng_it = Engineer(
        user_id=eng_it_user.id,
        department_id=dept_it.id,
        is_available=True,
        max_tickets=10
    )
    eng_it.skills.append(skill_network)
    db.add(eng_it)
    db.commit()
    
    # Create Engineer in HR department
    eng_hr_user = User(
        name="Engineer HR",
        email="eng_hr@test.com",
        hashed_password="test",
        role=UserRole.ENGINEER
    )
    db.add(eng_hr_user)
    db.commit()
    
    eng_hr = Engineer(
        user_id=eng_hr_user.id,
        department_id=dept_hr.id,
        is_available=True,
        max_tickets=10
    )
    eng_hr.skills.append(skill_hr)
    db.add(eng_hr)
    db.commit()
    
    # Create AssignmentPointers for each department
    pointer_it = AssignmentPointer(department_id=dept_it.id, last_assigned_engineer_id=None)
    pointer_hr = AssignmentPointer(department_id=dept_hr.id, last_assigned_engineer_id=None)
    db.add(pointer_it)
    db.add(pointer_hr)
    db.commit()
    
    # Create tickets in IT department
    now = datetime.utcnow()
    
    # IT Ticket 1: Open, Critical priority, not escalated
    ticket_it_1 = Ticket(
        ticket_id="IT-001",
        title="Network issue",
        description="Cannot connect to VPN",
        status=TicketStatus.OPEN,
        ml_category="IT Support",
        ml_priority=TicketPriority.CRITICAL,
        assigned_engineer_id=eng_it.id,
        escalated=False,
        sla_response_breached=False,
        sla_resolution_breached=False,
        sla_response_due_at=now + timedelta(minutes=30),
        sla_resolution_due_at=now + timedelta(minutes=240),
        created_at=now,
        updated_at=now,
        created_by=regular_user.id
    )
    db.add(ticket_it_1)
    
    # IT Ticket 2: In Progress, Medium priority, escalated, SLA response breached
    ticket_it_2 = Ticket(
        ticket_id="IT-002",
        title="Software installation",
        description="Need to install software",
        status=TicketStatus.IN_PROGRESS,
        ml_category="IT Support",
        ml_priority=TicketPriority.MEDIUM,
        assigned_engineer_id=eng_it.id,
        escalated=True,
        sla_response_breached=True,
        sla_resolution_breached=False,
        sla_response_due_at=now - timedelta(minutes=60),  # Already past
        sla_resolution_due_at=now + timedelta(minutes=480),
        created_at=now - timedelta(hours=3),
        updated_at=now,
        created_by=regular_user.id
    )
    db.add(ticket_it_2)
    
    # IT Ticket 3: Resolved, Low priority
    ticket_it_3 = Ticket(
        ticket_id="IT-003",
        title="Password reset",
        description="Reset my password",
        status=TicketStatus.RESOLVED,
        ml_category="IT Support",
        ml_priority=TicketPriority.LOW,
        assigned_engineer_id=eng_it.id,
        escalated=False,
        sla_response_breached=False,
        sla_resolution_breached=False,
        sla_response_due_at=now + timedelta(minutes=480),
        sla_resolution_due_at=now + timedelta(minutes=1440),
        created_at=now - timedelta(hours=2),
        updated_at=now,
        created_by=regular_user.id
    )
    db.add(ticket_it_3)
    
    # HR Ticket 1: Open, Critical priority, not escalated
    ticket_hr_1 = Ticket(
        ticket_id="HR-001",
        title="Leave request",
        description="Requesting annual leave",
        status=TicketStatus.OPEN,
        ml_category="HR Support",
        ml_priority=TicketPriority.CRITICAL,
        assigned_engineer_id=eng_hr.id,
        escalated=False,
        sla_response_breached=False,
        sla_resolution_breached=False,
        sla_response_due_at=now + timedelta(minutes=30),
        sla_resolution_due_at=now + timedelta(minutes=240),
        created_at=now,
        updated_at=now,
        created_by=regular_user.id
    )
    db.add(ticket_hr_1)
    
    # HR Ticket 2: In Progress, Medium priority, SLA resolution breached
    ticket_hr_2 = Ticket(
        ticket_id="HR-002",
        title="Benefits inquiry",
        description="Questions about benefits",
        status=TicketStatus.IN_PROGRESS,
        ml_category="HR Support",
        ml_priority=TicketPriority.MEDIUM,
        assigned_engineer_id=eng_hr.id,
        escalated=False,
        sla_response_breached=False,
        sla_resolution_breached=True,
        sla_response_due_at=now + timedelta(minutes=120),
        sla_resolution_due_at=now - timedelta(minutes=60),  # Already past
        created_at=now - timedelta(hours=10),
        updated_at=now,
        created_by=regular_user.id
    )
    db.add(ticket_hr_2)
    
    db.commit()
    
    # Note: Assignment records not needed for read API tests
    # The get_department_tickets_filtered method only queries Tickets
    # joined with Engineers via assigned_engineer_id
    
    return {
        "dept_it": dept_it,
        "dept_hr": dept_hr,
        "admin_user": admin_user,
        "regular_user": regular_user,
        "tech_lead_it_user": tech_lead_it_user,
        "tech_lead_hr_user": tech_lead_hr_user,
        "eng_it_user": eng_it_user,
        "eng_hr_user": eng_hr_user,
        "eng_it": eng_it,
        "eng_hr": eng_hr,
        "ticket_it_1": ticket_it_1,
        "ticket_it_2": ticket_it_2,
        "ticket_it_3": ticket_it_3,
        "ticket_hr_1": ticket_hr_1,
        "ticket_hr_2": ticket_hr_2
    }


def test_tech_lead_sees_only_department_tickets():
    """Test 1: Tech Lead sees only their department tickets."""
    from app.services.ticket_service import TicketService
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        # IT Tech Lead should only see IT tickets
        tickets = service.get_department_tickets_filtered(
            actor=data["tech_lead_it_user"],
            filters={}
        )
        
        ticket_ids = [t["ticket_id"] for t in tickets]
        
        # Should see IT-001, IT-002, IT-003
        assert len(tickets) == 3, f"Expected 3 IT tickets, got {len(tickets)}"
        assert "IT-001" in ticket_ids, "Should see IT-001"
        assert "IT-002" in ticket_ids, "Should see IT-002"
        assert "IT-003" in ticket_ids, "Should see IT-003"
        
        # Should NOT see HR tickets
        assert "HR-001" not in ticket_ids, "Should NOT see HR-001"
        assert "HR-002" not in ticket_ids, "Should NOT see HR-002"
        
        print_result(
            "Tech Lead sees only their department tickets",
            True,
            f"IT Tech Lead sees {len(tickets)} IT tickets, 0 HR tickets"
        )
        return True
        
    except Exception as e:
        print_result("Tech Lead sees only their department tickets", False, str(e))
        return False
    finally:
        db.close()


def test_tech_lead_cannot_see_other_department_tickets():
    """Test 2: Tech Lead in different department sees different tickets."""
    from app.services.ticket_service import TicketService
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        # HR Tech Lead should only see HR tickets
        tickets = service.get_department_tickets_filtered(
            actor=data["tech_lead_hr_user"],
            filters={}
        )
        
        ticket_ids = [t["ticket_id"] for t in tickets]
        
        # Should see HR-001, HR-002
        assert len(tickets) == 2, f"Expected 2 HR tickets, got {len(tickets)}"
        assert "HR-001" in ticket_ids, "Should see HR-001"
        assert "HR-002" in ticket_ids, "Should see HR-002"
        
        # Should NOT see IT tickets
        assert "IT-001" not in ticket_ids, "Should NOT see IT-001"
        assert "IT-002" not in ticket_ids, "Should NOT see IT-002"
        assert "IT-003" not in ticket_ids, "Should NOT see IT-003"
        
        print_result(
            "Tech Lead cannot see other department tickets",
            True,
            f"HR Tech Lead sees {len(tickets)} HR tickets, 0 IT tickets"
        )
        return True
        
    except Exception as e:
        print_result("Tech Lead cannot see other department tickets", False, str(e))
        return False
    finally:
        db.close()


def test_admin_sees_all_tickets():
    """Test 3: Admin sees all tickets across departments."""
    from app.services.ticket_service import TicketService
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        # Admin should see all tickets
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={}
        )
        
        ticket_ids = [t["ticket_id"] for t in tickets]
        
        # Should see all 5 tickets
        assert len(tickets) == 5, f"Expected 5 total tickets, got {len(tickets)}"
        assert "IT-001" in ticket_ids, "Should see IT-001"
        assert "IT-002" in ticket_ids, "Should see IT-002"
        assert "IT-003" in ticket_ids, "Should see IT-003"
        assert "HR-001" in ticket_ids, "Should see HR-001"
        assert "HR-002" in ticket_ids, "Should see HR-002"
        
        print_result(
            "Admin sees all tickets across departments",
            True,
            f"Admin sees all {len(tickets)} tickets (3 IT + 2 HR)"
        )
        return True
        
    except Exception as e:
        print_result("Admin sees all tickets across departments", False, str(e))
        return False
    finally:
        db.close()


def test_status_filter():
    """Test 4: Status filter works correctly."""
    from app.services.ticket_service import TicketService
    from app.models import TicketStatus
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        # Admin filters by OPEN status
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"status": TicketStatus.OPEN}
        )
        
        assert len(tickets) == 2, f"Expected 2 OPEN tickets, got {len(tickets)}"
        for ticket in tickets:
            assert ticket["status"] == "OPEN", f"Expected status=OPEN, got {ticket['status']}"
        
        # Filter by IN_PROGRESS
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"status": TicketStatus.IN_PROGRESS}
        )
        
        assert len(tickets) == 2, f"Expected 2 IN_PROGRESS tickets, got {len(tickets)}"
        for ticket in tickets:
            assert ticket["status"] == "IN_PROGRESS", f"Expected status=IN_PROGRESS, got {ticket['status']}"
        
        # Filter by RESOLVED
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"status": TicketStatus.RESOLVED}
        )
        
        assert len(tickets) == 1, f"Expected 1 RESOLVED ticket, got {len(tickets)}"
        assert tickets[0]["ticket_id"] == "IT-003", "Expected IT-003"
        
        print_result(
            "Status filter works correctly",
            True,
            "OPEN=2, IN_PROGRESS=2, RESOLVED=1"
        )
        return True
        
    except Exception as e:
        print_result("Status filter works correctly", False, str(e))
        return False
    finally:
        db.close()


def test_escalated_filter():
    """Test 5: Escalated filter works correctly."""
    from app.services.ticket_service import TicketService
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        # Filter by escalated=True
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"escalated": True}
        )
        
        assert len(tickets) == 1, f"Expected 1 escalated ticket, got {len(tickets)}"
        assert tickets[0]["ticket_id"] == "IT-002", "Expected IT-002"
        assert tickets[0]["escalated"] == True, "Expected escalated=True"
        
        # Filter by escalated=False
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"escalated": False}
        )
        
        assert len(tickets) == 4, f"Expected 4 non-escalated tickets, got {len(tickets)}"
        for ticket in tickets:
            assert ticket["escalated"] == False, f"Expected escalated=False, got {ticket['escalated']}"
        
        print_result(
            "Escalated filter works correctly",
            True,
            "escalated=True: 1 ticket (IT-002), escalated=False: 4 tickets"
        )
        return True
        
    except Exception as e:
        print_result("Escalated filter works correctly", False, str(e))
        return False
    finally:
        db.close()


def test_sla_breach_filters():
    """Test 6: SLA breach filters work correctly."""
    from app.services.ticket_service import TicketService
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        # Filter by sla_response_breached=True
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"sla_response_breached": True}
        )
        
        assert len(tickets) == 1, f"Expected 1 response-breached ticket, got {len(tickets)}"
        assert tickets[0]["ticket_id"] == "IT-002", "Expected IT-002"
        assert tickets[0]["sla_response_breached"] == True, "Expected sla_response_breached=True"
        
        # Filter by sla_resolution_breached=True
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"sla_resolution_breached": True}
        )
        
        assert len(tickets) == 1, f"Expected 1 resolution-breached ticket, got {len(tickets)}"
        assert tickets[0]["ticket_id"] == "HR-002", "Expected HR-002"
        assert tickets[0]["sla_resolution_breached"] == True, "Expected sla_resolution_breached=True"
        
        print_result(
            "SLA breach filters work correctly",
            True,
            "response_breached=True: 1 (IT-002), resolution_breached=True: 1 (HR-002)"
        )
        return True
        
    except Exception as e:
        print_result("SLA breach filters work correctly", False, str(e))
        return False
    finally:
        db.close()


def test_priority_filter():
    """Test 7: Priority filter works correctly."""
    from app.services.ticket_service import TicketService
    from app.models import TicketPriority
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        # Filter by CRITICAL priority
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"priority": TicketPriority.CRITICAL}
        )
        
        assert len(tickets) == 2, f"Expected 2 CRITICAL priority tickets, got {len(tickets)}"
        for ticket in tickets:
            assert ticket["ml_priority"] == "Critical", f"Expected ml_priority=Critical, got {ticket['ml_priority']}"
        
        # Filter by MEDIUM priority
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"priority": TicketPriority.MEDIUM}
        )
        
        assert len(tickets) == 2, f"Expected 2 MEDIUM priority tickets, got {len(tickets)}"
        for ticket in tickets:
            assert ticket["ml_priority"] == "Medium", f"Expected ml_priority=Medium, got {ticket['ml_priority']}"
        
        # Filter by LOW priority
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"priority": TicketPriority.LOW}
        )
        
        assert len(tickets) == 1, f"Expected 1 LOW priority ticket, got {len(tickets)}"
        assert tickets[0]["ticket_id"] == "IT-003", "Expected IT-003"
        
        print_result(
            "Priority filter works correctly",
            True,
            "CRITICAL=2, MEDIUM=2, LOW=1"
        )
        return True
        
    except Exception as e:
        print_result("Priority filter works correctly", False, str(e))
        return False
    finally:
        db.close()


def test_combined_filters():
    """Test 8: Combined filters work correctly (AND logic)."""
    from app.services.ticket_service import TicketService
    from app.models import TicketStatus, TicketPriority
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        # Filter by IN_PROGRESS + escalated=True
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={
                "status": TicketStatus.IN_PROGRESS,
                "escalated": True
            }
        )
        
        assert len(tickets) == 1, f"Expected 1 ticket matching both filters, got {len(tickets)}"
        assert tickets[0]["ticket_id"] == "IT-002", "Expected IT-002"
        
        # Filter by MEDIUM priority + sla_resolution_breached=True
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={
                "priority": TicketPriority.MEDIUM,
                "sla_resolution_breached": True
            }
        )
        
        assert len(tickets) == 1, f"Expected 1 ticket matching both filters, got {len(tickets)}"
        assert tickets[0]["ticket_id"] == "HR-002", "Expected HR-002"
        
        # Filter by CRITICAL priority + escalated (should be 0 - no CRITICAL + escalated)
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={
                "priority": TicketPriority.CRITICAL,
                "escalated": True
            }
        )
        
        assert len(tickets) == 0, f"Expected 0 tickets matching CRITICAL + escalated, got {len(tickets)}"
        
        print_result(
            "Combined filters work correctly (AND logic)",
            True,
            "IN_PROGRESS+escalated=1, MEDIUM+resolution_breached=1, CRITICAL+escalated=0"
        )
        return True
        
    except Exception as e:
        print_result("Combined filters work correctly (AND logic)", False, str(e))
        return False
    finally:
        db.close()


def test_user_role_denied_access():
    """Test 9: Regular USER role denied access."""
    from app.services.ticket_service import TicketService
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        try:
            tickets = service.get_department_tickets_filtered(
                actor=data["regular_user"],  # UserRole.USER
                filters={}
            )
            print_result(
                "Regular USER role denied access",
                False,
                "Should have raised PermissionError"
            )
            return False
            
        except PermissionError as e:
            assert "Access denied" in str(e), f"Expected 'Access denied' in error, got: {e}"
            print_result(
                "Regular USER role denied access",
                True,
                f"PermissionError raised: {e}"
            )
            return True
        
    except Exception as e:
        print_result("Regular USER role denied access", False, str(e))
        return False
    finally:
        db.close()


def test_engineer_role_denied_access():
    """Test 10: ENGINEER role denied access."""
    from app.services.ticket_service import TicketService
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    try:
        service = TicketService(db)
        
        try:
            tickets = service.get_department_tickets_filtered(
                actor=data["eng_it_user"],  # UserRole.ENGINEER
                filters={}
            )
            print_result(
                "ENGINEER role denied access",
                False,
                "Should have raised PermissionError"
            )
            return False
            
        except PermissionError as e:
            assert "Access denied" in str(e), f"Expected 'Access denied' in error, got: {e}"
            print_result(
                "ENGINEER role denied access",
                True,
                f"PermissionError raised: {e}"
            )
            return True
        
    except Exception as e:
        print_result("ENGINEER role denied access", False, str(e))
        return False
    finally:
        db.close()


def test_response_fields():
    """Test 11: Response includes all required fields."""
    from app.services.ticket_service import TicketService
    
    engine, db = create_test_db()
    data = setup_multi_department_data(db)
    
    required_fields = [
        "ticket_id", "title", "status", "ml_priority",
        "assigned_engineer_id", "assigned_engineer_user_id",
        "sla_response_due_at", "sla_resolution_due_at",
        "sla_response_breached", "sla_resolution_breached",
        "escalated", "created_at", "updated_at"
    ]
    
    try:
        service = TicketService(db)
        
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={}
        )
        
        assert len(tickets) > 0, "Expected at least one ticket"
        
        ticket = tickets[0]
        missing_fields = [f for f in required_fields if f not in ticket]
        
        assert len(missing_fields) == 0, f"Missing fields: {missing_fields}"
        
        # Verify assigned_engineer_user_id is resolved
        assert ticket["assigned_engineer_user_id"] is not None, "assigned_engineer_user_id should be resolved"
        
        print_result(
            "Response includes all required fields",
            True,
            f"All {len(required_fields)} required fields present, engineer_user_id resolved"
        )
        return True
        
    except Exception as e:
        print_result("Response includes all required fields", False, str(e))
        return False
    finally:
        db.close()


def test_breach_or_escalated_filter():
    """Test 12: breach_or_escalated=True returns union via server-side OR."""
    from app.services.ticket_service import TicketService

    engine, db = create_test_db()
    data = setup_multi_department_data(db)

    try:
        service = TicketService(db)

        # Test data recap:
        # IT-001: escalated=False, sla_response_breached=False, sla_resolution_breached=False
        # IT-002: escalated=True,  sla_response_breached=True,  sla_resolution_breached=False
        # IT-003: escalated=False, sla_response_breached=False, sla_resolution_breached=False
        # HR-001: escalated=False, sla_response_breached=False, sla_resolution_breached=False
        # HR-002: escalated=False, sla_response_breached=False, sla_resolution_breached=True

        # Admin: expects IT-002 (escalated+response_breached) and HR-002 (resolution_breached)
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"breach_or_escalated": True}
        )
        ticket_ids = {t["ticket_id"] for t in tickets}

        assert len(tickets) == 2, f"Expected 2 breach-or-escalated tickets, got {len(tickets)}"
        assert "IT-002" in ticket_ids, "IT-002 (escalated+response_breached) should be included"
        assert "HR-002" in ticket_ids, "HR-002 (resolution_breached) should be included"
        assert "IT-001" not in ticket_ids, "IT-001 should NOT be included"

        # IT Tech Lead: should only see IT-002 (their dept, and it's escalated)
        tickets = service.get_department_tickets_filtered(
            actor=data["tech_lead_it_user"],
            filters={"breach_or_escalated": True}
        )
        ticket_ids = {t["ticket_id"] for t in tickets}

        assert len(tickets) == 1, f"IT Tech Lead: expected 1, got {len(tickets)}"
        assert "IT-002" in ticket_ids, "IT Tech Lead should see IT-002"

        # Combined: breach_or_escalated=True AND priority=Medium
        # IT-002 is MEDIUM + escalated/response_breached, HR-002 is MEDIUM + resolution_breached
        from app.models import TicketPriority
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"breach_or_escalated": True, "priority": TicketPriority.MEDIUM}
        )
        ticket_ids = {t["ticket_id"] for t in tickets}

        assert len(tickets) == 2, f"Combined filter breached+MEDIUM: expected 2, got {len(tickets)}"
        assert "IT-002" in ticket_ids, "IT-002 is Medium + escalated"
        assert "HR-002" in ticket_ids, "HR-002 is Medium + resolution_breached"

        # Combined: breach_or_escalated=True AND priority=Low — no match
        tickets = service.get_department_tickets_filtered(
            actor=data["admin_user"],
            filters={"breach_or_escalated": True, "priority": TicketPriority.LOW}
        )
        assert len(tickets) == 0, f"No LOW-priority breached tickets expected, got {len(tickets)}"

        print_result(
            "breach_or_escalated server-side OR filter",
            True,
            "Admin: 2 tickets, IT Tech Lead: 1 ticket, combined breached+MEDIUM: 2, breached+LOW: 0"
        )
        return True

    except Exception as e:
        print_result("breach_or_escalated server-side OR filter", False, str(e))
        return False
    finally:
        db.close()


def run_all_tests():
    """Run all Phase 2 Step 2 tests."""
    print_header("Phase 2 Step 2 - Department-Scoped Read APIs Tests")

    tests = [
        ("Test 1",  test_tech_lead_sees_only_department_tickets),
        ("Test 2",  test_tech_lead_cannot_see_other_department_tickets),
        ("Test 3",  test_admin_sees_all_tickets),
        ("Test 4",  test_status_filter),
        ("Test 5",  test_escalated_filter),
        ("Test 6",  test_sla_breach_filters),
        ("Test 7",  test_priority_filter),
        ("Test 8",  test_combined_filters),
        ("Test 9",  test_user_role_denied_access),
        ("Test 10", test_engineer_role_denied_access),
        ("Test 11", test_response_fields),
        ("Test 12", test_breach_or_escalated_filter),
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        if test_func():
            passed += 1
        else:
            failed += 1

    print_header("Test Summary")
    print(f"  Passed: {passed}/{len(tests)}")
    print(f"  Failed: {failed}/{len(tests)}")
    
    if failed == 0:
        print("\n  ✓ ALL PHASE 2 STEP 2 TESTS PASSED!")
    else:
        print(f"\n  ✗ {failed} test(s) failed")
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
