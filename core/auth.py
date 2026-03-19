"""
Authentication and authorization module for multi-tenant SaaS platform.
Provides JWT-based authentication, password hashing, and role-based access control.
"""

from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import select
import os

from core.db import get_session, User, Organization, AuditLog

# Configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-secret-key-change-in-production-12345")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 8  # 8 hours

# Password hashing
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")

# OAuth2 scheme for JWT bearer tokens
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ============================================================================
# PASSWORD UTILITIES
# ============================================================================

def hash_password(password: str) -> str:
    """Hash a plain password"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against hash"""
    return pwd_context.verify(plain_password, hashed_password)


# ============================================================================
# JWT TOKEN UTILITIES
# ============================================================================

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create JWT access token"""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> dict:
    """Decode and validate JWT token"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ============================================================================
# AUTHENTICATION DEPENDENCIES
# ============================================================================

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    request: Request = None
) -> User:
    """
    Dependency to get current authenticated user from JWT token.
    Raises 401 if token is invalid or user not found.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    # Configure logger if not already
    import logging
    logger = logging.getLogger("Auth")
    
    try:
        payload = decode_access_token(token)
        user_id = int(payload.get("sub"))
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    # Fetch user from database
    with get_session() as session:
        user = session.get(User, user_id)
        if user is None or not user.is_active:
            raise credentials_exception
        
        # Update last login
        user.last_login = datetime.utcnow()
        session.add(user)
        session.commit()
        session.refresh(user)
        
        # Audit log
        if request:
            log_audit(
                session,
                organization_id=user.organization_id,
                user_id=user.id,
                action="authenticate",
                resource_type="user",
                resource_id=user.id,
                ip_address=request.client.host if request.client else None
            )
        
        return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Get current active user (additional check)"""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


# ============================================================================
# AUTHORIZATION (ROLE-BASED ACCESS CONTROL)
# ============================================================================

def check_role(*required_roles: str):
    """
    Dependency factory to check if user has required role.
    Usage: @app.get("/admin", dependencies=[Depends(check_role("admin"))])
    """
    async def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in required_roles and current_user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required: {required_roles}"
            )
        return current_user
    return role_checker


def check_organization_access(organization_id: int):
    """
    Dependency factory to check if user has access to specific organization.
    Prevents cross-tenant data access.
    """
    async def org_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.organization_id != organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Organization mismatch"
            )
        return current_user
    return org_checker


async def get_current_organization(
    current_user: User = Depends(get_current_user)
) -> Organization:
    """Get current user's organization"""
    with get_session() as session:
        org = session.get(Organization, current_user.organization_id)
        if not org or not org.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Organization inactive or not found"
            )
        return org


# ============================================================================
# USER MANAGEMENT UTILITIES
# ============================================================================

def authenticate_user(email: str, password: str) -> Optional[User]:
    """
    Authenticate user with email and password.
    Returns User if successful, None otherwise.
    """
    with get_session() as session:
        statement = select(User).where(User.email == email)
        user = session.exec(statement).first()
        
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        if not user.is_active:
            return None
        
        return user


def create_user(
    organization_id: int,
    email: str,
    password: str,
    full_name: str,
    role: str = "viewer"
) -> User:
    """Create new user account"""
    with get_session() as session:
        # Check if email already exists
        existing = session.exec(select(User).where(User.email == email)).first()
        if existing:
            raise ValueError(f"User with email {email} already exists")
        
        user = User(
            organization_id=organization_id,
            email=email,
            hashed_password=hash_password(password),
            full_name=full_name,
            role=role,
            is_active=True
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user


# ============================================================================
# AUDIT LOGGING
# ============================================================================

def log_audit(
    session,
    organization_id: int,
    user_id: Optional[int],
    action: str,
    resource_type: str,
    resource_id: Optional[int] = None,
    ip_address: Optional[str] = None,
    extra_data: Optional[str] = None
):
    """Create audit log entry"""
    log = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        extra_data=extra_data
    )
    session.add(log)
    session.commit()
