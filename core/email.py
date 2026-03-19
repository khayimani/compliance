"""
Email Service for sending transactional emails (Password Reset, Invites)
"""
import os
import logging
from typing import List
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig, MessageType
from pydantic import EmailStr
from pathlib import Path

# Configure Logger
logger = logging.getLogger("EmailService")

# Service Configuration
class EmailService:
    def __init__(self):
        self.enabled = False
        
        # Load config from env
        self.conf = ConnectionConfig(
            MAIL_USERNAME = os.getenv("MAIL_USERNAME", ""),
            MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", ""),
            MAIL_FROM = os.getenv("MAIL_FROM", "noreply@compliance-core.com"),
            MAIL_PORT = int(os.getenv("MAIL_PORT", 587)),
            MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com"),
            MAIL_STARTTLS = os.getenv("MAIL_STARTTLS", "True").lower() == "true",
            MAIL_SSL_TLS = os.getenv("MAIL_SSL_TLS", "False").lower() == "true",
            USE_CREDENTIALS = True,
            VALIDATE_CERTS = True
        )
        
        # Check if we should actually send emails
        if os.getenv("SUPPRESS_SEND", "0") == "1" or not os.getenv("MAIL_USERNAME"):
             self.conf.SUPPRESS_SEND = 1  # Log to console only
             logger.info("📧 Email Service running in MOCK mode (Console Logging)")
        else:
             self.enabled = True
             logger.info(f"📧 Email Service Configured for {self.conf.MAIL_SERVER}")

        self.fastmail = FastMail(self.conf)

    async def send_password_reset_email(self, email: EmailStr, token: str, base_url: str):
        """Send password reset link"""
        reset_link = f"{base_url}/auth/reset-password?token={token}"
        
        html = f"""
        <html>
            <body style="font-family: Arial, sans-serif;">
                <h2>Password Reset Request</h2>
                <p>Hello,</p>
                <p>You requested a password reset for your Compliance Core account.</p>
                <p>Click the link below to set a new password:</p>
                <p>
                    <a href="{reset_link}" style="background-color: #3B82F6; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">
                        Reset Password
                    </a>
                </p>
                <p>Or copy this link: {reset_link}</p>
                <p>If you didn't ask for this, please ignore this email.</p>
            </body>
        </html>
        """

        message = MessageSchema(
            subject="Reset Your Password - Compliance Core",
            recipients=[email],
            body=html,
            subtype=MessageType.html
        )

        try:
            await self.fastmail.send_message(message)
            logger.info(f"✅ Password reset email sent to {email}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to send email: {e}")
            return False

# Singleton instance
email_service = EmailService()
