"""
Seed Tech Lead users for existing database.

Creates Tech Lead accounts (one per main department) with associated Engineer records.
Idempotent: skips if accounts already exist.

Usage: python scripts/seed_tech_leads.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from app.db.session import SessionLocal
from app.models import User, UserRole, Engineer, Department
from app.core.security import get_password_hash


TECH_LEAD_PASSWORD = "techlead123"

TECH_LEADS = [
    {
        "email": "tl.tech@aura-desk.com",
        "name": "Alex Turner",
        "dept": "Technical Support",
        "skills": ["Network", "Software", "Security"],
    },
    {
        "email": "tl.billing@aura-desk.com",
        "name": "Rachel Green",
        "dept": "Billing and Payments",
        "skills": ["Billing", "CRM"],
    },
    {
        "email": "tl.it@aura-desk.com",
        "name": "Chris Martin",
        "dept": "IT Support",
        "skills": ["Network", "Hardware", "Security"],
    },
]


def seed_tech_leads():
    db = SessionLocal()
    try:
        created = 0
        for tl_data in TECH_LEADS:
            # Skip if user already exists
            existing = db.query(User).filter(User.email == tl_data["email"]).first()
            if existing:
                print(f"  SKIP: {tl_data['email']} already exists (role={existing.role.value})")
                continue

            # Find department
            dept = db.query(Department).filter(Department.name == tl_data["dept"]).first()
            if not dept:
                print(f"  ERROR: Department '{tl_data['dept']}' not found, skipping {tl_data['email']}")
                continue

            # Create user with TECH_LEAD role
            user = User(
                email=tl_data["email"],
                name=tl_data["name"],
                hashed_password=get_password_hash(TECH_LEAD_PASSWORD),
                role=UserRole.TECH_LEAD,
                is_active=True,
                is_temp_password=False,
            )
            db.add(user)
            db.flush()

            # Create engineer record (required for department scoping)
            engineer = Engineer(
                user_id=user.id,
                department_id=dept.id,
                is_available=True,
                max_tickets=10,
            )
            db.add(engineer)
            db.flush()

            # Add skills
            from app.models import Skill
            for skill_name in tl_data.get("skills", []):
                skill = db.query(Skill).filter(Skill.name == skill_name).first()
                if skill:
                    engineer.skills.append(skill)

            created += 1
            print(f"  CREATED: {tl_data['name']} ({tl_data['email']}) -> {tl_data['dept']} [TECH_LEAD]")

        db.commit()
        print(f"\n{'='*60}")
        print(f"Tech Leads created: {created}")
        print(f"Tech Lead password: {TECH_LEAD_PASSWORD}")
        print(f"{'='*60}")

    except Exception as e:
        db.rollback()
        print(f"ERROR: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_tech_leads()
