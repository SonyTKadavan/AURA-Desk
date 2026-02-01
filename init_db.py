"""
Quick script to initialize the database
"""
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from app.db.init_db import init_database

def main():
    print('Initializing database...')
    init_database()
    print('Database initialized!')
    print()
    print('Default accounts:')
    print('  Admin: admin@aura-desk.com / admin123')
    print('  User: user@example.com / user123')
    print('  Engineer: john.tech@aura-desk.com / engineer123')

if __name__ == "__main__":
    main()
