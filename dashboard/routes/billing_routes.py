from fastapi import APIRouter, Depends, HTTPException, Request, Header
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import select, Session
import logging

from core.db import get_session, Organization, User, Case
from core.auth import get_current_user, get_current_organization
from core.billing import billing, PLANS

router = APIRouter()
templates = Jinja2Templates(directory="dashboard/frontend/templates")
logger = logging.getLogger("BillingRoutes")


# ---------------------------------------------------------------------------
# Billing Settings Page
# ---------------------------------------------------------------------------

@router.get("/settings/billing", response_class=HTMLResponse)
async def billing_page(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Render the subscription & billing management page."""
    org = await get_current_organization(current_user)

    with get_session() as session:
        statement = select(Case).where(Case.organization_id == org.id)
        usage_count = len(session.exec(statement).all())

    current_plan = PLANS.get(org.subscription_tier, PLANS["starter"])

    return templates.TemplateResponse("billing.html", {
        "request": request,
        "user": current_user,
        "organization": org,
        "plans": PLANS,
        "current_plan": current_plan,
        "usage": {
            "calls": usage_count,
            "limit": org.max_calls_per_month,
            "percentage": round((usage_count / max(org.max_calls_per_month, 1)) * 100, 1),
        },
    })


# ---------------------------------------------------------------------------
# Upgrade Plan — Creates a Paddle Checkout Session
# ---------------------------------------------------------------------------

@router.post("/api/billing/upgrade")
async def upgrade_plan(
    request: Request,
    tier: str,
    current_user: User = Depends(get_current_user),
):
    """
    Initiate a Paddle Checkout flow to upgrade subscription tier.
    Returns a checkout URL for the client to redirect to.
    """
    org = await get_current_organization(current_user)

    plan = PLANS.get(tier)
    if not plan:
        raise HTTPException(status_code=400, detail=f"Unknown plan tier: '{tier}'")

    # Ensure the org has a Paddle customer ID
    if not org.stripe_customer_id:
        # Create a Paddle customer on the fly
        customer_id = billing.create_customer(
            email=current_user.email,
            name=current_user.full_name or org.name,
            metadata={"organization_id": str(org.id), "organization_slug": org.slug},
        )
        with get_session() as session:
            db_org = session.get(Organization, org.id)
            db_org.stripe_customer_id = customer_id   # Reusing existing column for Paddle customer ID
            session.add(db_org)
            session.commit()
    else:
        customer_id = org.stripe_customer_id

    # Build success and cancel URLs
    base_url = str(request.base_url).rstrip("/")
    success_url = f"{base_url}/settings/billing?upgrade=success"
    cancel_url = f"{base_url}/settings/billing?upgrade=cancelled"

    try:
        checkout_url = billing.create_checkout_session(
            customer_id=customer_id,
            price_id=plan["price_id"],
            success_url=success_url,
            cancel_url=cancel_url,
        )
    except Exception as e:
        logger.error(f"Checkout creation failed for org {org.id}: {e}")
        raise HTTPException(status_code=503, detail="Billing service temporarily unavailable.")

    return {"url": checkout_url}


# ---------------------------------------------------------------------------
# Customer Portal — Manage Existing Subscription
# ---------------------------------------------------------------------------

@router.post("/api/billing/portal")
async def customer_portal(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    """Generate a Paddle Customer Portal URL for subscription self-management."""
    org = await get_current_organization(current_user)

    if not org.stripe_customer_id:
        raise HTTPException(
            status_code=400,
            detail="No billing account found. Please subscribe to a plan first.",
        )

    return_url = str(request.url_for("billing_page"))

    try:
        portal_url = billing.create_portal_session(
            customer_id=org.stripe_customer_id,
            return_url=return_url,
        )
    except Exception as e:
        logger.error(f"Portal session failed for org {org.id}: {e}")
        raise HTTPException(status_code=503, detail="Billing portal temporarily unavailable.")

    return {"url": portal_url}


# ---------------------------------------------------------------------------
# Paddle Webhook Receiver
# ---------------------------------------------------------------------------

@router.post("/api/billing/paddle-webhook")
async def paddle_webhook(
    request: Request,
    paddle_signature: str = Header(None, alias="Paddle-Signature"),
):
    """
    Receive and process Paddle webhook events.
    
    Key events handled:
    - subscription.activated  → Mark org as subscribed, update tier
    - subscription.cancelled  → Downgrade org to starter
    - transaction.payment_failed → Log failure, notify admin
    """
    payload = await request.body()

    # Verify the webhook signature
    if not billing.verify_webhook(payload, paddle_signature or ""):
        logger.warning("Paddle webhook signature verification FAILED.")
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")

    try:
        import json
        event = json.loads(payload)
        event_type = event.get("event_type", "")
        event_data = event.get("data", {})

        logger.info(f"Paddle webhook received: {event_type}")

        if event_type == "subscription.activated":
            await _handle_subscription_activated(event_data)

        elif event_type == "subscription.cancelled":
            await _handle_subscription_cancelled(event_data)

        elif event_type == "transaction.payment_failed":
            logger.warning(f"Payment failed for customer: {event_data.get('customer_id')}")

        return {"status": "processed", "event_type": event_type}

    except Exception as e:
        logger.error(f"Webhook processing error: {e}")
        raise HTTPException(status_code=500, detail="Webhook processing failed.")


async def _handle_subscription_activated(data: dict):
    """Update organisation subscription tier when Paddle confirms activation."""
    customer_id = data.get("customer_id")
    # Map Paddle price ID back to our internal tier
    items = data.get("items", [{}])
    price_id = items[0].get("price", {}).get("id", "") if items else ""

    tier = next(
        (name for name, plan in PLANS.items() if plan["price_id"] == price_id),
        "professional",
    )

    with get_session() as session:
        statement = select(Organization).where(Organization.stripe_customer_id == customer_id)
        org = session.exec(statement).first()
        if org:
            org.subscription_tier = tier
            session.add(org)
            session.commit()
            logger.info(f"Org '{org.slug}' upgraded to tier: {tier}")


async def _handle_subscription_cancelled(data: dict):
    """Downgrade organisation to starter tier on subscription cancellation."""
    customer_id = data.get("customer_id")

    with get_session() as session:
        statement = select(Organization).where(Organization.stripe_customer_id == customer_id)
        org = session.exec(statement).first()
        if org:
            org.subscription_tier = "starter"
            session.add(org)
            session.commit()
            logger.info(f"Org '{org.slug}' downgraded to starter (subscription cancelled).")
