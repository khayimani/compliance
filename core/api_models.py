"""
Pydantic models for API requests and responses.
Separates API models from database models for better data validation.
"""

from typing import List, Optional
from pydantic import BaseModel, Field, EmailStr
from datetime import datetime


# ============================================================================
# AUTHENTICATION MODELS
# ============================================================================

class UserLogin(BaseModel):
    """Login request"""
    email: EmailStr
    password: str


class UserRegister(BaseModel):
    """Registration request for new organization + admin user"""
    organization_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str = Field(..., min_length=2, max_length=255)


class TokenResponse(BaseModel):
    """JWT token response"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 28800  # 8 hours in seconds


class UserResponse(BaseModel):
    """User profile response"""
    id: int
    email: str
    full_name: str
    role: str
    organization_id: int
    organization_name: Optional[str] = None
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime]


class PasswordResetRequest(BaseModel):
    """Request password reset via email"""
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Confirm reset with token and new password"""
    token: str
    new_password: str = Field(..., min_length=8)


# ============================================================================
# ORGANIZATION MODELS
# ============================================================================

class OrganizationResponse(BaseModel):
    """Organization details"""
    id: int
    name: str
    slug: str
    subscription_tier: str
    max_calls_per_month: int
    is_active: bool
    created_at: datetime


class OrganizationSettingsUpdate(BaseModel):
    """Update organization branding settings"""
    logo_url: Optional[str] = None
    primary_color: Optional[str] = None
    company_name: Optional[str] = None
    email_notifications_enabled: Optional[bool] = None
    notification_email: Optional[EmailStr] = None


# ============================================================================
# ANALYSIS MODELS (from original models.py)
# ============================================================================

class Segment(BaseModel):
    """Transcript segment"""
    start: float
    end: float
    text: str
    speaker: str = Field(..., description="Speaker identifier, e.g., 'Agent' or 'Client'")


class Transcript(BaseModel):
    """Full transcript with segments"""
    segments: List[Segment]
    duration: float
    language: str


class RiskFlag(BaseModel):
    """Risk flag/violation"""
    category: str = Field(..., description="e.g. 'Guaranteed Returns', 'Pressure Selling'")
    confidence: float = Field(..., ge=0.0, le=1.0)
    transcript_excerpt: str
    timestamp_start: float
    timestamp_end: float
    regulation_reference: Optional[str] = None
    explanation: str
    source: str  # "Rules" or "LLM"


class AnalysisResult(BaseModel):
    """Complete analysis result"""
    flags: List[RiskFlag]
    metadata: dict


# ============================================================================
# CASE MODELS
# ============================================================================

class CaseResponse(BaseModel):
    """Case summary for list view"""
    id: int
    filename: str
    processed_at: datetime
    risk_count: int
    top_risk: Optional[str] = None


class CaseDetailResponse(BaseModel):
    """Detailed case view"""
    id: int
    filename: str
    processed_at: datetime
    engine_version: str
    duration: float
    language: str
    flags: List[RiskFlag]


# ============================================================================
# USAGE & BILLING MODELS
# ============================================================================

class UsageStats(BaseModel):
    """Current month usage statistics"""
    organization_id: int
    current_month_calls: int
    max_calls_per_month: int
    percentage_used: float
    calls_remaining: int
    subscription_tier: str
