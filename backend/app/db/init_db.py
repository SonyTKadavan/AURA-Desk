"""
Database Initialization
Creates all tables and populates initial data.
"""

from sqlalchemy.orm import Session
from app.db.session import Base, engine, SessionLocal
from app.models import (
    User, UserRole, Engineer, Department, Skill,
    CategoryDepartmentMapping, SystemConfig
)
from app.core.security import get_password_hash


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
    
    # Create departments based on ML categories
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
    ]
    
    skills = {}
    for skill_data in skills_data:
        skill = Skill(**skill_data)
        db.add(skill)
        db.flush()
        skills[skill.name] = skill
    
    # Create category-department mappings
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
    ]
    
    for mapping_data in category_mappings:
        mapping = CategoryDepartmentMapping(**mapping_data)
        db.add(mapping)
    
    # Create admin user
    admin_user = User(
        email="admin@aura-desk.com",
        name="System Administrator",
        hashed_password=get_password_hash("admin123"),
        role=UserRole.ADMIN,
        is_active=True,
        is_temp_password=True
    )
    db.add(admin_user)
    
    # Create sample engineers
    engineer_users = [
        {"email": "john.tech@aura-desk.com", "name": "John Smith", "dept": "Technical Support", "skills": ["Network", "Software", "Security"]},
        {"email": "jane.billing@aura-desk.com", "name": "Jane Doe", "dept": "Billing and Payments", "skills": ["Billing", "CRM"]},
        {"email": "mike.product@aura-desk.com", "name": "Mike Johnson", "dept": "Product Support", "skills": ["Software", "Integration"]},
        {"email": "sarah.it@aura-desk.com", "name": "Sarah Williams", "dept": "IT Support", "skills": ["Network", "Hardware", "Security"]},
        {"email": "david.sales@aura-desk.com", "name": "David Brown", "dept": "Sales and Pre-Sales", "skills": ["CRM", "Analytics"]},
    ]
    
    for eng_data in engineer_users:
        user = User(
            email=eng_data["email"],
            name=eng_data["name"],
            hashed_password=get_password_hash("engineer123"),
            role=UserRole.ENGINEER,
            is_active=True,
            is_temp_password=True
        )
        db.add(user)
        db.flush()
        
        engineer = Engineer(
            user_id=user.id,
            department_id=departments[eng_data["dept"]].id,
            is_available=True,
            max_tickets=10,
            current_ticket_count=0
        )
        db.add(engineer)
        db.flush()
        
        # Add skills
        for skill_name in eng_data["skills"]:
            if skill_name in skills:
                engineer.skills.append(skills[skill_name])
    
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
    
    db.commit()
    print("Database seeded successfully!")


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
