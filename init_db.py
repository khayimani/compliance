"""
Database initialization script for multi-tenant platform.
Creates all tables and optionally seeds demo data.
"""

import sys
import os
from datetime import datetime, timedelta
import random

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.db import (
    create_db_and_tables,
    get_session,
    Organization,
    User,
    OrganizationSettings,
    Case,
    RiskFlag,
    engine
)
from core.auth import hash_password
from sqlmodel import inspect


def init_database():
    """Initialize database schema"""
    print("🗄️  Initializing database schema...")
    create_db_and_tables()
    
    print("✅ Verifying tables...")
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print(f"   Tables created: {', '.join(tables)}")
    
    expected_tables = {
        'organization', 'user', 'organizationsettings', 
        'auditlog', 'case', 'riskflag'
    }
    
    if expected_tables.issubset(set(tables)):
        print("✅ All expected tables present")
        return True
    else:
        missing = expected_tables - set(tables)
        print(f"❌ Missing tables: {missing}")
        return False


def create_demo_organization():
    """Create demo organization with sample data"""
    print("\n🎭 Creating demo organization...")
    
    with get_session() as session:
        # Check if demo org already exists
        from sqlmodel import select
        existing = session.exec(
            select(Organization).where(Organization.slug == "demo-broker")
        ).first()
        
        if existing:
            print("⚠️  Demo organization already exists, skipping...")
            return
        
        # Create demo organization
        demo_org = Organization(
            name="Demo Broker Ltd",
            slug="demo-broker",
            subscription_tier="professional",
            max_calls_per_month=2000,
            is_active=True
        )
        session.add(demo_org)
        session.commit()
        session.refresh(demo_org)
        print(f"   Created organization: {demo_org.name} (ID: {demo_org.id})")
        
        # Create demo admin user
        admin = User(
            organization_id=demo_org.id,
            email="demo@compliance.com",
            hashed_password=hash_password("demo123"),
            full_name="Demo Admin",
            role="admin",
            is_active=True
        )
        session.add(admin)
        session.commit()
        print(f"   Created admin user: {admin.email} / password: demo123")
        
        # Create demo compliance officer
        officer = User(
            organization_id=demo_org.id,
            email="officer@compliance.com",
            hashed_password=hash_password("officer123"),
            full_name="Compliance Officer",
            role="compliance_officer",
            is_active=True
        )
        session.add(officer)
        session.commit()
        print(f"   Created compliance officer: {officer.email} / password: officer123")
        
        # Create organization settings
        settings = OrganizationSettings(
            organization_id=demo_org.id,
            company_name=demo_org.name,
            primary_color="#3B82F6",
            email_notifications_enabled=True
        )
        session.add(settings)
        session.commit()
        print("   Created organization settings")
        
        # Create sample cases with violations
        print("\n   Creating sample cases with violations...")
        violation_examples = [
            {
                "category": "Guaranteed Returns",
                "excerpt": "I guarantee profit on this",
                "regulation": "MiFID II Art. 24(4)",
                "explanation": "Promising guaranteed returns is prohibited"
            },
            {
                "category": "Pressure Selling",
                "excerpt": "Offer expires in 10 minutes",
                "regulation": "CySEC Circular C168",
                "explanation": "Creating false urgency"
            },
            {
                "category": "Misleading Comparison",
                "excerpt": "Safe as a bank account",
                "regulation": "ESMA Guidelines",
                "explanation": "Misleading risk comparison"
            }
        ]
        
        for i in range(25):
            # Create case
            days_ago = random.randint(0, 30)
            processed_time = datetime.utcnow() - timedelta(days=days_ago)
            
            case = Case(
                organization_id=demo_org.id,
                filename=f"call_{i+1:03d}.mp3",
                processed_at=processed_time,
                engine_version="0.1.0",
                duration=random.uniform(120, 600),
                language="en",
                call_count_towards_limit=True
            )
            session.add(case)
            session.commit()
            session.refresh(case)
            
            # Add 0-3 random violations
            num_violations = random.randint(0, 3)
            for _ in range(num_violations):
                violation = random.choice(violation_examples)
                flag = RiskFlag(
                    case_id=case.id,
                    category=violation["category"],
                    confidence=random.uniform(0.85, 1.0),
                    transcript_excerpt=violation["excerpt"],
                    timestamp_start=random.uniform(0, 300),
                    timestamp_end=random.uniform(300, 600),
                    regulation_reference=violation["regulation"],
                    explanation=violation["explanation"],
                    source=random.choice(["Rules", "LLM"])
                )
                session.add(flag)
            
            session.commit()
        
        print(f"   Created 25 sample cases with random violations")
        print("\n✅ Demo organization setup complete!")
        print(f"\n   🔗 Login credentials:")
        print(f"      Admin:  demo@compliance.com / demo123")
        print(f"      Officer: officer@compliance.com / officer123")


def create_production_org():
    """Create production organization interactively"""
    print("\n🏢 Creating production organization...")
    
    org_name = input("Organization name: ")
    admin_email = input("Admin email: ")
    admin_name = input("Admin full name: ")
    
    import getpass
    admin_password = getpass.getpass("Admin password: ")
    confirm_password = getpass.getpass("Confirm password: ")
    
    if admin_password != confirm_password:
        print("❌ Passwords don't match!")
        return
    
    if len(admin_password) < 8:
        print("❌ Password must be at least 8 characters!")
        return
    
    with get_session() as session:
        from sqlmodel import select
        
        # Check email
        existing = session.exec(select(User).where(User.email == admin_email)).first()
        if existing:
            print(f"❌ Email {admin_email} already registered!")
            return
        
        # Create org
        slug = org_name.lower().replace(" ", "-")
        org = Organization(
            name=org_name,
            slug=slug,
            subscription_tier="professional",
            max_calls_per_month=2000,
            is_active=True
        )
        session.add(org)
        session.commit()
        session.refresh(org)
        
        # Create admin
        admin = User(
            organization_id=org.id,
            email=admin_email,
            hashed_password=hash_password(admin_password),
            full_name=admin_name,
            role="admin",
            is_active=True
        )
        session.add(admin)
        session.commit()
        
        # Create settings
        settings = OrganizationSettings(
            organization_id=org.id,
            company_name=org_name,
            primary_color="#3B82F6"
        )
        session.add(settings)
        session.commit()
        
        print(f"\n✅ Organization created successfully!")
        print(f"   Organization: {org.name} ({org.slug})")
        print(f"   Admin: {admin.email}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Initialize compliance database")
    parser.add_argument("--demo", action="store_true", help="Create demo organization with sample data")
    parser.add_argument("--prod", action="store_true", help="Create production organization (interactive)")
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("  CySEC Compliance Platform - Database Initialization")
    print("=" * 60)
    
    # Always initialize schema
    success = init_database()
    
    if not success:
        print("\n❌ Database initialization failed!")
        sys.exit(1)
    
    # Optional: create demo org
    if args.demo:
        create_demo_organization()
    
    # Optional: create production org
    if args.prod:
        create_production_org()
    
    if not args.demo and not args.prod:
        print("\n💡 Tip: Run with --demo to create sample data")
        print("   Or use --prod to create a production organization")
    
    print("\n" + "=" * 60)
    print("✅ Database ready!")
    print("=" * 60)
