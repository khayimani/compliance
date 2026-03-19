from typing import List, Optional
from datetime import datetime
from sqlmodel import Field, SQLModel, create_engine, Session, Relationship
from contextvars import ContextVar
import os

# Context variable for tenant isolation
current_organization_id: ContextVar[Optional[int]] = ContextVar('current_organization_id', default=None)

# Database Connection - Support both SQLite (dev) and PostgreSQL (prod)
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///compliance.db"
)
if DATABASE_URL and DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

engine = create_engine(
    DATABASE_URL, 
    echo=False,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)

# ============================================================================
# MULTI-TENANCY MODELS
# ============================================================================

class Organization(SQLModel, table=True):
    """Multi-tenant organization/broker entity"""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    slug: str = Field(unique=True, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Subscription details
    subscription_tier: str = Field(default="professional")  # starter, professional, enterprise
    max_calls_per_month: int = Field(default=2000)
    is_active: bool = Field(default=True)
    
    # Stripe integration
    stripe_customer_id: Optional[str] = Field(default=None, unique=True)
    stripe_subscription_id: Optional[str] = Field(default=None)
    subscription_status: str = Field(default="active")  # active, past_due, canceled, incomplete
    
    # Relationships
    users: List["User"] = Relationship(back_populates="organization")
    cases: List["Case"] = Relationship(back_populates="organization")
    settings: Optional["OrganizationSettings"] = Relationship(back_populates="organization")


class User(SQLModel, table=True):
    """User accounts with role-based access"""
    id: Optional[int] = Field(default=None, primary_key=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    
    email: str = Field(unique=True, index=True)
    hashed_password: str
    full_name: str
    
    role: str = Field(default="viewer")  # admin, compliance_officer, viewer
    is_active: bool = Field(default=True)
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = Field(default=None)
    
    # Relationships
    organization: Optional[Organization] = Relationship(back_populates="users")


class OrganizationSettings(SQLModel, table=True):
    """White-label branding and configuration per organization"""
    id: Optional[int] = Field(default=None, primary_key=True)
    organization_id: int = Field(foreign_key="organization.id", unique=True)
    
    # Branding
    logo_url: Optional[str] = Field(default=None)
    primary_color: str = Field(default="#3B82F6")
    company_name: str
    custom_domain: Optional[str] = Field(default=None)
    
    # Email notifications
    email_notifications_enabled: bool = Field(default=True)
    notification_email: Optional[str] = Field(default=None)
    
    # Relationships
    organization: Optional[Organization] = Relationship(back_populates="settings")


class AuditLog(SQLModel, table=True):
    """Audit trail for compliance and security"""
    id: Optional[int] = Field(default=None, primary_key=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    user_id: Optional[int] = Field(foreign_key="user.id")
    
    action: str  # "view_case", "export_pdf", "delete_case", "login", etc.
    resource_type: str  # "case", "user", "organization"
    resource_id: Optional[int] = Field(default=None)
    
    ip_address: Optional[str] = Field(default=None)
    timestamp: datetime = Field(default_factory=datetime.utcnow, index=True)
    extra_data: Optional[str] = Field(default=None)  # JSON string for additional context (renamed from metadata)


# ============================================================================
# UPDATED CASE MODELS WITH MULTI-TENANCY
# ============================================================================

class Case(SQLModel, table=True):
    """Compliance case with organization isolation"""
    id: Optional[int] = Field(default=None, primary_key=True)
    organization_id: int = Field(foreign_key="organization.id", index=True)
    
    filename: str
    processed_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    engine_version: str
    duration: float
    language: str
    
    # Usage tracking
    call_count_towards_limit: bool = Field(default=True)
    
    # Relationships
    organization: Optional[Organization] = Relationship(back_populates="cases")
    flags: List["RiskFlag"] = Relationship(back_populates="case")


class RiskFlag(SQLModel, table=True):
    """Risk flag/violation with case reference"""
    id: Optional[int] = Field(default=None, primary_key=True)
    category: str
    confidence: float
    transcript_excerpt: str
    timestamp_start: float
    timestamp_end: float
    regulation_reference: Optional[str]
    explanation: str
    source: str
    
    # Foreign Key
    case_id: Optional[int] = Field(default=None, foreign_key="case.id", index=True)
    case: Optional[Case] = Relationship(back_populates="flags")


# ============================================================================
# DATABASE UTILITIES
# ============================================================================

def create_db_and_tables():
    """Initialize all database tables"""
    SQLModel.metadata.create_all(engine)


def get_session():
    """Get database session - use with context manager"""
    return Session(engine, expire_on_commit=False)


class TenantSession:
    """Context manager for tenant-scoped database operations"""
    def __init__(self, organization_id: int):
        self.organization_id = organization_id
        self.token = None
    
    def __enter__(self):
        self.token = current_organization_id.set(self.organization_id)
        return get_session()
    
    def __exit__(self, *args):
        if self.token:
            current_organization_id.reset(self.token)


def get_current_org_id() -> Optional[int]:
    """Get current organization ID from context"""
    return current_organization_id.get()

