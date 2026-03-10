"""
Database Initialization
Creates all tables and populates initial data.
"""

import secrets
import string
from sqlalchemy.orm import Session
from app.db.session import Base, engine, SessionLocal
from app.models import (
    User, UserRole, Engineer, Department, Skill,
    CategoryDepartmentMapping, SystemConfig, AssignmentPointer,
    SLAPolicy, TicketPriority
)
from app.core.security import get_password_hash


def generate_secure_temp_password(length: int = 16) -> str:
    """
    Generate a cryptographically secure temporary password.
    
    Returns:
        A secure random password string
    """
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    password = ''.join(secrets.choice(alphabet) for _ in range(length))
    return password


def create_tables() -> None:
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)


def seed_initial_data(db: Session) -> None:
    """
    Seed initial system data including:
    - Default admin user
    - Departments
    - Skills
    - Category-Department mappings
    - System configuration
    """
    
    # Check if already seeded
    if db.query(User).filter(User.role == UserRole.ADMIN).first():
        print("Database already seeded. Skipping...")
        return
    
    # Create departments based on ML categories (10 official departments)
    departments_data = [
        {"name": "Technical Support", "description": "Handles technical issues and system problems"},
        {"name": "Billing and Payments", "description": "Handles billing inquiries and payment issues"},
        {"name": "Sales and Pre-Sales", "description": "Handles sales inquiries and pre-sales support"},
        {"name": "Product Support", "description": "Handles product-related queries and issues"},
        {"name": "IT Support", "description": "Handles IT infrastructure and access issues"},
        {"name": "Customer Service", "description": "Handles general customer inquiries"},
        {"name": "Returns and Exchanges", "description": "Handles return and exchange requests"},
        {"name": "Service Outages and Maintenance", "description": "Handles service disruption reports"},
        {"name": "General Inquiry", "description": "Handles general queries"},
        {"name": "Human Resources", "description": "Handles HR inquiries, policies, and employee matters"},
    ]
    
    departments = {}
    for dept_data in departments_data:
        dept = Department(**dept_data)
        db.add(dept)
        db.flush()
        departments[dept.name] = dept
    
    # Create skills
    skills_data = [
        {"name": "Network", "description": "Network troubleshooting and configuration"},
        {"name": "Database", "description": "Database administration and queries"},
        {"name": "Security", "description": "Security protocols and incident response"},
        {"name": "Software", "description": "Software installation and configuration"},
        {"name": "Hardware", "description": "Hardware diagnostics and repair"},
        {"name": "Cloud", "description": "Cloud services and infrastructure"},
        {"name": "Analytics", "description": "Data analytics and reporting"},
        {"name": "Integration", "description": "System integration and APIs"},
        {"name": "Billing", "description": "Billing systems and payment processing"},
        {"name": "CRM", "description": "Customer relationship management systems"},
        {"name": "HR", "description": "Human resources policies and employee relations"},
    ]
    
    skills = {}
    for skill_data in skills_data:
        skill = Skill(**skill_data)
        db.add(skill)
        db.flush()
        skills[skill.name] = skill
    
    # Create category-department mappings (10 ML categories -> 10 departments)
    category_mappings = [
        {"category": "Technical Support", "department_id": departments["Technical Support"].id},
        {"category": "Billing and Payments", "department_id": departments["Billing and Payments"].id},
        {"category": "Sales and Pre-Sales", "department_id": departments["Sales and Pre-Sales"].id},
        {"category": "Product Support", "department_id": departments["Product Support"].id},
        {"category": "IT Support", "department_id": departments["IT Support"].id},
        {"category": "Customer Service", "department_id": departments["Customer Service"].id},
        {"category": "Returns and Exchanges", "department_id": departments["Returns and Exchanges"].id},
        {"category": "Service Outages and Maintenance", "department_id": departments["Service Outages and Maintenance"].id},
        {"category": "General Inquiry", "department_id": departments["General Inquiry"].id},
        {"category": "Human Resources", "department_id": departments["Human Resources"].id},
    ]
    
    for mapping_data in category_mappings:
        mapping = CategoryDepartmentMapping(**mapping_data)
        db.add(mapping)
    
    # Create admin user with known demo password
    admin_user = User(
        email="admin@aura-desk.com",
        name="System Administrator",
        hashed_password=get_password_hash("admin123"),
        role=UserRole.ADMIN,
        is_active=True,
        is_temp_password=False
    )
    db.add(admin_user)
    
    # Print admin credentials (only shown during seeding)
    print(f"\n{'='*60}")
    print("ADMIN ACCOUNT CREATED")
    print(f"{'='*60}")
    print(f"Email:    admin@aura-desk.com")
    print(f"Password: admin123")
    print(f"{'='*60}\n")
    
    # Create sample engineers - one per department for complete coverage
    engineer_password = "engineer123"
    engineer_users = [
        {"email": "john.tech@aura-desk.com", "name": "John Smith", "dept": "Technical Support", "skills": ["Network", "Software", "Security"]},
        {"email": "jane.billing@aura-desk.com", "name": "Jane Doe", "dept": "Billing and Payments", "skills": ["Billing", "CRM"]},
        {"email": "mike.product@aura-desk.com", "name": "Mike Johnson", "dept": "Product Support", "skills": ["Software", "Integration"]},
        {"email": "sarah.it@aura-desk.com", "name": "Sarah Williams", "dept": "IT Support", "skills": ["Network", "Hardware", "Security"]},
        {"email": "david.sales@aura-desk.com", "name": "David Brown", "dept": "Sales and Pre-Sales", "skills": ["CRM", "Analytics"]},
        # Additional engineers for full department coverage
        {"email": "lisa.cs@aura-desk.com", "name": "Lisa Customer", "dept": "Customer Service", "skills": ["CRM"]},
        {"email": "tom.returns@aura-desk.com", "name": "Tom Returns", "dept": "Returns and Exchanges", "skills": ["CRM"]},
        {"email": "amy.outages@aura-desk.com", "name": "Amy Outages", "dept": "Service Outages and Maintenance", "skills": ["Network", "Hardware"]},
        {"email": "bob.general@aura-desk.com", "name": "Bob General", "dept": "General Inquiry", "skills": ["CRM"]},
    ]
    
    for eng_data in engineer_users:
        user = User(
            email=eng_data["email"],
            name=eng_data["name"],
            hashed_password=get_password_hash(engineer_password),
            role=UserRole.ENGINEER,
            is_active=True,
            is_temp_password=False
        )
        db.add(user)
        db.flush()
        
        engineer = Engineer(
            user_id=user.id,
            department_id=departments[eng_data["dept"]].id,
            is_available=True,
            max_tickets=10
            # NOTE: current_ticket_count removed - load is computed dynamically
        )
        db.add(engineer)
        db.flush()
        
        # Add skills
        for skill_name in eng_data["skills"]:
            if skill_name in skills:
                engineer.skills.append(skills[skill_name])
    
    # Print engineer credentials
    print(f"ENGINEER ACCOUNTS CREATED")
    print(f"Engineer Password: {engineer_password}")
    print(f"{'='*60}\n")
    
    # Create Tech Lead users — one per major department
    # Tech Leads have role=TECH_LEAD and an Engineer record for department scoping
    tech_lead_password = "techlead123"
    tech_lead_users = [
        {"email": "tl.tech@aura-desk.com", "name": "Alex Turner", "dept": "Technical Support", "skills": ["Network", "Software", "Security"]},
        {"email": "tl.billing@aura-desk.com", "name": "Rachel Green", "dept": "Billing and Payments", "skills": ["Billing", "CRM"]},
        {"email": "tl.it@aura-desk.com", "name": "Chris Martin", "dept": "IT Support", "skills": ["Network", "Hardware", "Security"]},
    ]
    
    for tl_data in tech_lead_users:
        tl_user = User(
            email=tl_data["email"],
            name=tl_data["name"],
            hashed_password=get_password_hash(tech_lead_password),
            role=UserRole.TECH_LEAD,
            is_active=True,
            is_temp_password=False
        )
        db.add(tl_user)
        db.flush()
        
        tl_engineer = Engineer(
            user_id=tl_user.id,
            department_id=departments[tl_data["dept"]].id,
            is_available=True,
            max_tickets=10
        )
        db.add(tl_engineer)
        db.flush()
        
        for skill_name in tl_data["skills"]:
            if skill_name in skills:
                tl_engineer.skills.append(skills[skill_name])
    
    print(f"TECH LEAD ACCOUNTS CREATED")
    print(f"Tech Lead Password: {tech_lead_password}")
    print(f"{'='*60}\n")
    
    # Create sample end user
    end_user = User(
        email="user@example.com",
        name="Test User",
        hashed_password=get_password_hash("user123"),
        role=UserRole.USER,
        is_active=True,
        is_temp_password=False
    )
    db.add(end_user)
    
    # Create system configuration
    config_data = [
        {"key": "ml_confidence_threshold", "value": "0.38", "description": "Minimum confidence for auto-assignment"},
        {"key": "assignment_strategy", "value": "lowest_load", "description": "Engineer selection strategy"},
        {"key": "max_kb_suggestions", "value": "3", "description": "Maximum KB suggestions to show"},
    ]
    
    for config in config_data:
        db.add(SystemConfig(**config))
    
    # Seed default SLA policies (upsert-style: insert if not exists)
    seed_sla_policies(db)
    
    db.commit()
    print("Database seeded successfully!")


def seed_sla_policies(db: Session) -> None:
    """
    Seed default SLA policies if not already present.
    
    Uses upsert-style logic: only inserts if policy for priority doesn't exist.
    
    Default SLA targets:
    - Low: 240min response, 1440min (24h) resolution
    - Medium: 120min response, 720min (12h) resolution
    - Critical: 30min response, 240min (4h) resolution
    """
    default_policies = [
        {
            "priority": TicketPriority.LOW,
            "response_time_minutes": 240,
            "resolution_time_minutes": 1440
        },
        {
            "priority": TicketPriority.MEDIUM,
            "response_time_minutes": 120,
            "resolution_time_minutes": 720
        },
        {
            "priority": TicketPriority.CRITICAL,
            "response_time_minutes": 30,
            "resolution_time_minutes": 240
        },
    ]
    
    policies_created = 0
    for policy_data in default_policies:
        # Check if policy already exists for this priority
        existing = db.query(SLAPolicy).filter(
            SLAPolicy.priority == policy_data["priority"]
        ).first()
        
        if not existing:
            policy = SLAPolicy(**policy_data)
            db.add(policy)
            policies_created += 1
    
    if policies_created > 0:
        db.flush()
        print(f"SLA Policies: Created {policies_created} default policies")
    else:
        print("SLA Policies: Already configured, skipping")


def init_database() -> None:
    """Initialize database with tables and seed data."""
    create_tables()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
