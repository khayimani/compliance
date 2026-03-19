"""
Authentication routes for user registration, login, and token management.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import select
from datetime import datetime, timedelta

from core.db import get_session, Organization, User, OrganizationSettings
from core.auth import (
    authenticate_user,
    create_access_token,
    create_user,
    hash_password,
    get_current_user,
    ACCESS_TOKEN_EXPIRE_MINUTES
)
from core.api_models import (
    UserLogin,
    UserRegister,
    TokenResponse,
    UserResponse,
    TokenResponse,
    UserResponse,
    OrganizationResponse,
    PasswordResetRequest,
    PasswordResetConfirm
)
from core.email import email_service

router = APIRouter(prefix="/auth", tags=["authentication"])


# ============================================================================
# REGISTRATION
# ============================================================================

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(registration: UserRegister):
    """
    Register new organization with admin user.
    Creates organization, admin user, and default settings.
    """
    with get_session() as session:
        # Check if email already exists
        existing_user = session.exec(
            select(User).where(User.email == registration.email)
        ).first()
        
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Create organization slug from name
        slug = registration.organization_name.lower().replace(" ", "-")
        
        # Check if slug exists, if so, append number
        existing_org = session.exec(
            select(Organization).where(Organization.slug == slug)
        ).first()
        
        if existing_org:
            # Add timestamp to make unique
            slug = f"{slug}-{int(datetime.utcnow().timestamp())}"
        
        # Create organization
        org = Organization(
            name=registration.organization_name,
            slug=slug,
            subscription_tier="professional",  # Default to professional
            max_calls_per_month=2000,
            is_active=True
        )
        session.add(org)
        session.commit()
        session.refresh(org)
        
        # Create admin user
        admin_user = User(
            organization_id=org.id,
            email=registration.email,
            hashed_password=hash_password(registration.password),
            full_name=registration.full_name,
            role="admin",
            is_active=True
        )
        session.add(admin_user)
        session.commit()
        session.refresh(admin_user)
        
        # Create default organization settings
        settings = OrganizationSettings(
            organization_id=org.id,
            company_name=org.name,
            primary_color="#3B82F6"
        )
        session.add(settings)
        session.commit()
        
        # Generate JWT token
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": str(admin_user.id)},
            expires_delta=access_token_expires
        )
        
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )


# ============================================================================
# LOGIN
# ============================================================================

@router.post("/login", response_model=TokenResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    Login with email and password.
    Returns JWT access token.
    """
    user = authenticate_user(form_data.username, form_data.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Generate JWT token
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(user.id)},
        expires_delta=access_token_expires
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


# ============================================================================
# USER INFO
# ============================================================================

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current authenticated user information"""
    with get_session() as session:
        org = session.get(Organization, current_user.organization_id)
        
        return UserResponse(
            id=current_user.id,
            email=current_user.email,
            full_name=current_user.full_name,
            role=current_user.role,
            organization_id=current_user.organization_id,
            organization_name=org.name if org else None,
            is_active=current_user.is_active,
            created_at=current_user.created_at,
            last_login=current_user.last_login
        )


# ============================================================================
# ORGANIZATION INFO
# ============================================================================

@router.get("/organization", response_model=OrganizationResponse)
async def get_organization_info(current_user: User = Depends(get_current_user)):
    """Get current user's organization details"""
    with get_session() as session:
        org = session.get(Organization, current_user.organization_id)
        
        if not org:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Organization not found"
            )
        
        return OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            subscription_tier=org.subscription_tier,
            max_calls_per_month=org.max_calls_per_month,
            is_active=org.is_active,
            created_at=org.created_at
        )


# ============================================================================
# PASSWORD RESET
# ============================================================================

@router.post("/forgot-password", status_code=status.HTTP_200_OK)
async def forgot_password(request: PasswordResetRequest):
    """
    Request password reset link.
    Generates token and sends email if user exists.
    Always returns 200 to prevent user enumeration.
    """
    with get_session() as session:
        user = session.exec(select(User).where(User.email == request.email)).first()
        
        if user and user.is_active:
            # Generate reset token (short lived: 15 mins)
            expires = timedelta(minutes=15)
            # We use the same create_access_token but could use a specific one
            # Ideally add a "scope" claim = "reset"
            reset_token = create_access_token(
                data={"sub": str(user.id), "scope": "reset"},
                expires_delta=expires
            )
            
            # Send Email (Async)
            # In a real app we'd get the base URL dynamically or from env
            base_url = "http://localhost:8000" 
            await email_service.send_password_reset_email(user.email, reset_token, base_url)
            
    return {"message": "If an account exists with this email, a reset link has been sent."}


@router.post("/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(request: PasswordResetConfirm):
    """
    Reset password using valid token.
    """
    from core.auth import decode_access_token
    from jose import JWTError
    
    try:
        payload = decode_access_token(request.token)
        user_id = int(payload.get("sub"))
        scope = payload.get("scope")
        
        if scope != "reset":
             raise HTTPException(status_code=400, detail="Invalid token scope")
             
    except (JWTError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired token"
        )
        
    with get_session() as session:
        user = session.get(User, user_id)
        if not user or not user.is_active:
             raise HTTPException(status_code=404, detail="User not found")
             
        # Update password
        user.hashed_password = hash_password(request.new_password)
        session.add(user)
        session.commit()
        
    return {"message": "Password updated successfully"}
