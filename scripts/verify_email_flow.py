
import logging
import sys
from datetime import timedelta
from fastapi.testclient import TestClient
from sqlmodel import Session, select, delete

# Setup path
sys.path.append(".")

from dashboard.main import app
from core.db import engine, User, Organization, OrganizationSettings, get_session
from core.auth import create_access_token

# Configure Logger
logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(name)s:%(message)s')
logger = logging.getLogger("EmailVerify")

client = TestClient(app)

def cleanup_user(email: str):
    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == email)).first()
        if user:
            # Cascading deletes might not be set up, so delete manually
            session.exec(delete(OrganizationSettings).where(OrganizationSettings.organization_id == user.organization_id))
            session.delete(user)
            session.exec(delete(Organization).where(Organization.id == user.organization_id))
            session.commit()
            logger.info("Cleaned up existing user/org")

def verify_email_flow():
    email = "reset_test@example.com"
    password_old = "OldPass123!"
    password_new = "NewPass456!"
    
    cleanup_user(email)
    
    # 1. Register
    logger.info("1. Registering user...")
    resp = client.post("/auth/register", json={
        "organization_name": "Reset Corp",
        "email": email,
        "password": password_old,
        "full_name": "Reset User"
    })
    if resp.status_code != 201:
        logger.error(f"Registration failed: {resp.text}")
        return
    # user_id = int(client.post("/auth/login", data={"username": email, "password": password_old}).json()["access_token"].split(".")[1]) # Hacky decoding? No, let's just use DB.
    
    with Session(engine) as session:
        user = session.exec(select(User).where(User.email == email)).first()
        user_id = user.id

    logger.info(f"   User registered with ID: {user_id}")
    
    # 2. Request Password Reset
    logger.info("2. Requesting Password Reset...")
    resp = client.post("/auth/forgot-password", json={"email": email})
    if resp.status_code == 200:
        logger.info("   ✅ Reset request accepted (Email Service triggered)")
    else:
        logger.error(f"   ❌ Request failed: {resp.text}")
        return

    # 3. Simulate getting token from email (Generate locally)
    # We need to replicate logic in auth_routes.py:forgot_password
    logger.info("3. Simulating email token reception...")
    reset_token = create_access_token(
        data={"sub": str(user_id), "scope": "reset"},
        expires_delta=timedelta(minutes=15)
    )
    
    # 4. Reset Password
    logger.info("4. Resetting Password...")
    resp = client.post("/auth/reset-password", json={
        "token": reset_token,
        "new_password": password_new
    })
    
    if resp.status_code == 200:
        logger.info("   ✅ Password reset successful")
    else:
        logger.error(f"   ❌ Reset failed: {resp.text}")
        return

    # 5. Verify Login
    logger.info("5. Verifying Login with NEW password...")
    resp = client.post("/auth/login", data={"username": email, "password": password_new})
    if resp.status_code == 200:
        logger.info("   ✅ Login successful with new password")
    else:
        logger.error("   ❌ Login failed with new password")
        return
        
    logger.info("6. Verifying Login with OLD password (should fail)...")
    resp = client.post("/auth/login", data={"username": email, "password": password_old})
    if resp.status_code == 401:
        logger.info("   ✅ Old password rejected")
    else:
        logger.error("   ❌ Old password still worked!")
        return

    logger.info("\n✅ PASSED: Email/Reset Flow Verified!")
    cleanup_user(email)

if __name__ == "__main__":
    verify_email_flow()
