"""
Script: Seed Admin Data
Initializes the database with default data.
"""

import os
import sys

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app.db.init_db import init_database


def main():
    """Initialize database with seed data."""
    print("=" * 60)
    print("AURA Desk - Database Initialization")
    print("=" * 60)
    
    print("\nCreating tables and seeding data...")
    init_database()
    
    print("\n" + "=" * 60)
    print("DATABASE INITIALIZED")
    print("=" * 60)
    
    print("\nDefault Accounts Created:")
    print("-" * 40)
    print("Admin:")
    print("  Email: admin@aura-desk.com")
    print("  Password: admin123")
    print("  Role: ADMIN")
    print()
    print("Sample Engineers:")
    print("  john.tech@aura-desk.com (Technical Support)")
    print("  jane.billing@aura-desk.com (Billing and Payments)")
    print("  mike.product@aura-desk.com (Product Support)")
    print("  sarah.it@aura-desk.com (IT Support)")
    print("  david.sales@aura-desk.com (Sales and Pre-Sales)")
    print("  Password for all: engineer123")
    print()
    print("Sample End User:")
    print("  Email: user@example.com")
    print("  Password: user123")
    print("  Role: USER")
    print()
    print("=" * 60)


if __name__ == "__main__":
    main()
