"""
Billing Service Module — Paddle Integration
Handles Paddle-based subscriptions, checkout sessions, and usage limits.

Paddle acts as a Merchant of Record, handling EU VAT automatically.
If PADDLE_API_KEY is not set, the service falls back to safe mock mode.
"""

import os
import logging
import requests
from typing import Optional, Dict

logger = logging.getLogger("Billing")

# ---------------------------------------------------------------------------
# Paddle Configuration
# ---------------------------------------------------------------------------
PADDLE_API_KEY = os.getenv("PADDLE_API_KEY", "")
PADDLE_VENDOR_ID = os.getenv("PADDLE_VENDOR_ID", "")
PADDLE_ENVIRONMENT = os.getenv("PADDLE_ENVIRONMENT", "sandbox")  # 'sandbox' or 'production'

PADDLE_API_BASE = (
    "https://api.paddle.com"
    if PADDLE_ENVIRONMENT == "production"
    else "https://sandbox-api.paddle.com"
)

# ---------------------------------------------------------------------------
# Plan Definitions
# Maps subscription tiers to Paddle Price IDs and usage limits
# ---------------------------------------------------------------------------
PLANS = {
    "starter": {
        "name": "Starter",
        "description": "For small brokers getting started with compliance automation",
        "limits": {"calls": 50},
        "price_id": os.getenv("PADDLE_PRICE_STARTER", "pri_mock_starter"),
        "amount": 0,
        "currency": "EUR",
    },
    "professional": {
        "name": "Professional",
        "description": "Full-featured compliance monitoring for growing operations",
        "limits": {"calls": 2000},
        "price_id": os.getenv("PADDLE_PRICE_PRO", "pri_mock_pro"),
        "amount": 100,
        "currency": "EUR",
    },
    "enterprise": {
        "name": "Enterprise",
        "description": "Unlimited scale, white-label, dedicated support",
        "limits": {"calls": 100_000},
        "price_id": os.getenv("PADDLE_PRICE_ENTERPRISE", "pri_mock_enterprise"),
        "amount": 500,
        "currency": "EUR",
    },
}

_MOCK_MODE = not PADDLE_API_KEY


def _paddle_headers() -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {PADDLE_API_KEY}",
        "Content-Type": "application/json",
    }


class BillingService:
    """
    Service wrapper for all Paddle billing operations.
    Falls back to safe mock responses when PADDLE_API_KEY is not configured.
    """

    # ------------------------------------------------------------------
    # Customer Management
    # ------------------------------------------------------------------

    def create_customer(self, email: str, name: str, metadata: dict = {}) -> str:
        """
        Create a Paddle customer record.
        Returns a Paddle customer ID (e.g. 'ctm_01hn8qbmcc246...')
        """
        if _MOCK_MODE:
            mock_id = f"ctm_mock_{os.urandom(4).hex()}"
            logger.warning(f"[MOCK] Paddle key missing. Returning mock customer ID: {mock_id}")
            return mock_id

        try:
            resp = requests.post(
                f"{PADDLE_API_BASE}/customers",
                headers=_paddle_headers(),
                json={"email": email, "name": name, "custom_data": metadata},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.json()["data"]["id"]
        except Exception as e:
            logger.error(f"Paddle customer creation failed: {e}")
            raise Exception("Billing service unavailable. Please try again.")

    # ------------------------------------------------------------------
    # Checkout
    # ------------------------------------------------------------------

    def create_checkout_session(
        self,
        customer_id: str,
        price_id: str,
        success_url: str,
        cancel_url: str,
    ) -> str:
        """
        Create a Paddle Checkout transaction and return the hosted checkout URL.
        Paddle checkout handles EU VAT, currency conversion, and PCI compliance.
        """
        if _MOCK_MODE:
            logger.warning("[MOCK] Returning mock Paddle checkout URL.")
            return f"{success_url}?transaction_id=txn_mock_123"

        try:
            resp = requests.post(
                f"{PADDLE_API_BASE}/transactions",
                headers=_paddle_headers(),
                json={
                    "items": [{"price_id": price_id, "quantity": 1}],
                    "customer_id": customer_id,
                    "checkout": {
                        "url": success_url,
                        "settings": {"success_url": success_url},
                    },
                    "collection_mode": "automatic",
                },
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()["data"]
            # Paddle returns a checkout URL directly in the transaction response
            checkout_url = data.get("checkout", {}).get("url")
            if not checkout_url:
                raise Exception("Paddle did not return a checkout URL.")
            return checkout_url
        except Exception as e:
            logger.error(f"Paddle checkout creation failed: {e}")
            raise Exception("Could not initiate billing checkout.")

    # ------------------------------------------------------------------
    # Customer Portal / Subscription Management
    # ------------------------------------------------------------------

    def create_portal_session(self, customer_id: str, return_url: str) -> str:
        """
        Generate a Paddle Customer Portal URL for managing subscriptions.
        Customers can update payment methods, cancel, or view invoices.
        """
        if _MOCK_MODE:
            logger.warning("[MOCK] Returning mock Paddle portal URL.")
            return return_url

        try:
            resp = requests.post(
                f"{PADDLE_API_BASE}/customers/{customer_id}/portal-sessions",
                headers=_paddle_headers(),
                json={"urls": [{"path": "/"}]},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.json()["data"]["urls"]["general"]["overview"]
        except Exception as e:
            logger.error(f"Paddle portal session failed: {e}")
            raise Exception("Could not access billing portal.")

    # ------------------------------------------------------------------
    # Usage / Limits
    # ------------------------------------------------------------------

    def get_plan_limits(self, tier: str) -> Dict[str, int]:
        """Return monthly usage limits for the given subscription tier."""
        plan = PLANS.get(tier, PLANS["starter"])
        return plan["limits"]

    def is_within_limit(self, tier: str, current_usage: int) -> bool:
        """Check whether the organisation is within their plan's call limit."""
        limits = self.get_plan_limits(tier)
        return current_usage < limits["calls"]

    # ------------------------------------------------------------------
    # Webhook Verification
    # ------------------------------------------------------------------

    def verify_webhook(self, payload: bytes, signature: str) -> bool:
        """
        Verify that an inbound webhook is genuinely from Paddle.
        Uses HMAC-SHA256 signature verification.

        Reference: https://developer.paddle.com/webhooks/signature-verification
        """
        import hmac
        import hashlib

        paddle_webhook_secret = os.getenv("PADDLE_WEBHOOK_SECRET", "")
        if not paddle_webhook_secret:
            logger.warning("[MOCK] No PADDLE_WEBHOOK_SECRET set — skipping signature verification.")
            return True  # Allow in mock/dev mode

        try:
            expected = hmac.new(
                paddle_webhook_secret.encode(),
                payload,
                hashlib.sha256,
            ).hexdigest()
            return hmac.compare_digest(expected, signature)
        except Exception as e:
            logger.error(f"Webhook verification error: {e}")
            return False


# Singleton instance — import this across the app
billing = BillingService()
