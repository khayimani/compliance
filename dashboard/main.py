"""
Multi-tenant Compliance Dashboard with Authentication
FastAPI-based web application for CySEC compliance monitoring
"""

from fastapi import FastAPI, HTTPException, Request, Depends, UploadFile, File, Form
from fastapi.responses import HTMLResponse, FileResponse, Response, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from weasyprint import HTML
from datetime import datetime
from sqlmodel import select
import uvicorn
import os
import logging
import shutil
from core.analyzer import RiskAnalyzer

# Initialize Analyzer (Load model once)
analyzer = RiskAnalyzer()

# Import database models
from core.db import get_session, Case, RiskFlag, Organization, User, OrganizationSettings
from core.auth import get_current_user, get_current_organization
from core.api_models import UsageStats
from core.billing import billing

# Import authentication routes
from dashboard.routes.auth_routes import router as auth_router
from dashboard.routes.billing_routes import router as billing_router
from dashboard.routes.settings_routes import router as settings_router


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Dashboard")

# Initialize FastAPI app
app = FastAPI(
    title="CySEC Compliance Dashboard",
    version="1.0.0",
    description="Multi-tenant compliance monitoring platform"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure based on deployment
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
TEMPLATES_DIR = os.path.join(BASE_DIR, "frontend", "templates")
STATIC_DIR = os.path.join(BASE_DIR, "frontend", "static")

# Create directories
os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)

# Mount static files and templates
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# Include authentication routes
app.include_router(auth_router)
app.include_router(billing_router)
app.include_router(settings_router)


# ============================================================================
# PUBLIC ROUTES (No Authentication Required)
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def landing_page(request: Request):
    """Landing page - redirects to login or dashboard"""
    return templates.TemplateResponse("landing.html", {"request": request})


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Login page"""
    return templates.TemplateResponse("login.html", {"request": request})


@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    """Registration page"""
    return templates.TemplateResponse("register.html", {"request": request})


@app.get("/auth/forgot-password", response_class=HTMLResponse)
async def forgot_password_page(request: Request):
    """Forgot Password page"""
    return templates.TemplateResponse("auth/request_reset.html", {"request": request})


@app.get("/auth/reset-password", response_class=HTMLResponse)
async def reset_password_page(request: Request, token: str):
    """Reset Password page"""
    return templates.TemplateResponse("auth/reset_password.html", {"request": request, "token": token})


# ============================================================================
# PROTECTED ROUTES (Authentication Required)
# ============================================================================

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_home(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    """
    Main dashboard - List of all cases for current organization
    """
    cases = []
    org_name = ""
    
    with get_session() as session:
        # Get organization
        org = session.get(Organization, current_user.organization_id)
        if org:
            org_name = org.name
        
        # Get cases for this organization only (tenant isolation)
        statement = (
            select(Case)
            .where(Case.organization_id == current_user.organization_id)
            .order_by(Case.processed_at.desc())
            .limit(100)  # Pagination
        )
        results = session.exec(statement).all()
        
        for case in results:
            risk_count = len(case.flags)
            top_risk = case.flags[0].category if risk_count > 0 else "None"
            
            case_summary = {
                "id": case.id,
                "file": case.filename,
                "processed_at": case.processed_at.strftime("%Y-%m-%d %H:%M:%S"),
                "risk_count": risk_count,
                "top_risk": top_risk
            }
            cases.append(case_summary)
            
        # Get Branding
        branding = session.exec(select(OrganizationSettings).where(OrganizationSettings.organization_id == current_user.organization_id)).first()
        if not branding:
             # Default fallback
             branding = OrganizationSettings(company_name=org_name or "ComplianceCore", primary_color="#667eea")

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "cases": cases,
        "user": current_user,
        "organization": org_name,
        "branding": branding 
    })


@app.get("/cases/{case_id}", response_class=HTMLResponse)
async def case_detail(
    request: Request,
    case_id: int,
    current_user: User = Depends(get_current_user)
):
    """
    Detailed view of a specific case (with tenant isolation)
    """
    with get_session() as session:
        case = session.get(Case, case_id)
        
        # Security: Ensure case belongs to user's organization
        if not case or case.organization_id != current_user.organization_id:
            raise HTTPException(status_code=404, detail="Case not found")
        
        # Format case data for template
        case_data = {
            "id": case.id,
            "metadata": {
                "file": case.filename,
                "engine_version": case.engine_version,
                "processed_at": case.processed_at
            },
            "flags": [
                {
                    "category": f.category,
                    "confidence": f.confidence,
                    "transcript_excerpt": f.transcript_excerpt,
                    "timestamp_start": f.timestamp_start,
                    "timestamp_end": f.timestamp_end,
                    "regulation_reference": f.regulation_reference,
                    "explanation": f.explanation,
                    "source": f.source
                } for f in case.flags
            ]
        }
    
    return templates.TemplateResponse("detail.html", {
        "request": request,
        "case": case_data,
        "case_id": case_id,
        "user": current_user
    })


@app.get("/api/cases/{case_id}/pdf")
async def export_case_pdf(
    request: Request,
    case_id: int,
    current_user: User = Depends(get_current_user)
):
    """
    Generate PDF report for a case (with branding)
    """
    with get_session() as session:
        case = session.get(Case, case_id)
        
        # Security check
        if not case or case.organization_id != current_user.organization_id:
            raise HTTPException(status_code=404, detail="Case not found")
        
        # Get organization settings for branding
        org = session.get(Organization, current_user.organization_id)
        settings = session.exec(
            select(OrganizationSettings)
            .where(OrganizationSettings.organization_id == current_user.organization_id)
        ).first()
        
        # Format case data
        case_data = {
            "id": case.id,
            "metadata": {
                "file": case.filename,
                "engine_version": case.engine_version,
                "processed_at": case.processed_at.strftime("%Y-%m-%d %H:%M:%S")
            },
            "flags": [
                {
                    "category": f.category,
                    "confidence": f.confidence,
                    "transcript_excerpt": f.transcript_excerpt,
                    "timestamp_start": f.timestamp_start,
                    "timestamp_end": f.timestamp_end,
                    "regulation_reference": f.regulation_reference,
                    "explanation": f.explanation,
                    "source": f.source
                } for f in case.flags
            ]
        }
        
        # Render HTML with branding
        html_content = templates.TemplateResponse("pdf_report.html", {
            "request": request,
            "case": case_data,
            "organization": org.name if org else "Organization",
            "now": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "branding": {
                "color": settings.primary_color if settings else "#3B82F6",
                "company": settings.company_name if settings else org.name
            }
        }).body.decode("utf-8")
        
        # Generate PDF
        pdf_bytes = HTML(string=html_content).write_pdf()
        
        # Return as downloadable file
        headers = {
            'Content-Disposition': f'attachment; filename="Case_{case.id}_Report.pdf"'
        }
        return Response(content=pdf_bytes, media_type="application/pdf", headers=headers)


@app.get("/api/audio/{case_id}")
async def stream_audio(
    case_id: int,
    current_user: User = Depends(get_current_user)
):
    """
    Stream audio file for a case (with security check)
    """
    with get_session() as session:
        case = session.get(Case, case_id)
        
        # Security check
        if not case or case.organization_id != current_user.organization_id:
            raise HTTPException(status_code=404, detail="Case not found")
        
        audio_path_raw = case.filename
    
    # Find audio file
    filename = os.path.basename(audio_path_raw)
    possible_paths = [
        audio_path_raw,
        os.path.join(ROOT_DIR, "data", "processing", filename),
        os.path.join(ROOT_DIR, "data", "processed", filename),
        os.path.abspath(audio_path_raw)
    ]
    
    final_path = None
    for p in possible_paths:
        if os.path.exists(p):
            final_path = p
            break
    
    if not final_path:
        raise HTTPException(status_code=404, detail=f"Audio file not found: {filename}")
    
    return FileResponse(final_path, media_type="audio/mpeg")


@app.get("/api/usage", response_model=UsageStats)
async def get_usage_stats(current_user: User = Depends(get_current_user)):
    """Get current month usage statistics"""
    with get_session() as session:
        org = session.get(Organization, current_user.organization_id)
        
        if not org:
            raise HTTPException(status_code=404, detail="Organization not found")
        
        # Count cases this month
        from datetime import datetime
        from dateutil.relativedelta import relativedelta
        
        first_day_of_month = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        
        current_month_calls = session.exec(
            select(Case)
            .where(Case.organization_id == org.id)
            .where(Case.processed_at >= first_day_of_month)
            .where(Case.call_count_towards_limit == True)
        ).all()
        
        count = len(current_month_calls)
        
        return UsageStats(
            organization_id=org.id,
            current_month_calls=count,
            max_calls_per_month=org.max_calls_per_month,
            percentage_used=round((count / org.max_calls_per_month) * 100, 1),
            calls_remaining=org.max_calls_per_month - count,
            subscription_tier=org.subscription_tier
        )


@app.get("/settings", response_class=HTMLResponse)
async def settings_page(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    """Organization settings page (admin only)"""
    if current_user.role not in ["admin"]:
        raise HTTPException(status_code=403, detail="Admin access required")
    
    with get_session() as session:
        org = session.get(Organization, current_user.organization_id)
        settings = session.exec(
            select(OrganizationSettings)
            .where(OrganizationSettings.organization_id == current_user.organization_id)
        ).first()
        
        return templates.TemplateResponse("settings.html", {
            "request": request,
            "user": current_user,
            "organization": org,
            "settings": settings
        })


@app.get("/logout")
async def logout():
    """Logout (client-side token removal)"""
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("access_token")
    return response


# ============================================================================
# HEALTH CHECK
# ============================================================================


@app.post("/api/upload")
async def upload_audio(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    """Handle audio upload and analysis"""
    
    ALLOWED_EXTENSIONS = {'mp3', 'wav', 'm4a', 'ogg', 'webm'}
    filename = file.filename
    ext = filename.split('.')[-1].lower() if '.' in filename else ''
    
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Invalid file type '{ext}'. Allowed: {ALLOWED_EXTENSIONS}")
    
    # Check Usage Limits
    with get_session() as session:
        org = session.get(Organization, current_user.organization_id)
        # Note: In real app filter by current month
        statement = select(Case).where(Case.organization_id == org.id)
        results = session.exec(statement).all()
        usage_count = len(results)
        
        limits = billing.get_plan_limits(org.subscription_tier)
        if usage_count >= limits["calls"]:
            raise HTTPException(
                status_code=402, 
                detail=f"Monthly limit of {limits['calls']} calls reached. Please upgrade your plan."
            )
    
    # ensure directories exist
    upload_dir = "data/uploads"
    os.makedirs(upload_dir, exist_ok=True)
    
    # Save file securely
    # In prod use UUID to prevent overwrites/traversal
    safe_filename = f"{current_user.organization_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
    file_path = os.path.join(upload_dir, safe_filename)
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        logger.error(f"File save error: {e}")
        raise HTTPException(status_code=500, detail="Could not save file")
        
    # Run Analysis
    try:
        logger.info(f"Starting analysis for {file_path}")
        result = analyzer.process_file(file_path)
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
        
    # Save to Database
    with get_session() as session:
        # 1. Create Case
        case = Case(
            organization_id=current_user.organization_id,
            filename=filename, # Original name for display
            processed_at=datetime.utcnow(),
            engine_version=str(result.metadata.get("engine_version", "1.0")),
            duration=float(result.metadata.get("duration", 0.0)),
            language="en"
        )
        session.add(case)
        session.commit()
        session.refresh(case)
        
        # 2. Add Risk Flags
        for flag in result.flags:
            risk_flag = RiskFlag(
                case_id=case.id,
                category=flag.category,
                confidence=flag.confidence,
                transcript_excerpt=flag.transcript_excerpt,
                timestamp_start=flag.timestamp_start,
                timestamp_end=flag.timestamp_end,
                explanation=flag.explanation,
                regulation_reference=flag.regulation_reference,
                source=flag.source
            )
            session.add(risk_flag)
            
        session.commit()
    
    return {
        "status": "success", 
        "case_id": case.id, 
        "redirect_url": f"/cases/{case.id}"
    }

@app.get("/upload", response_class=HTMLResponse)
async def upload_page(request: Request, current_user: User = Depends(get_current_user)):
    """Render upload page"""
    from core.auth import get_current_organization # Lazy import to avoid circular issues if any
    org = await get_current_organization(current_user)
    
    with get_session() as session:
        branding = session.exec(select(OrganizationSettings).where(OrganizationSettings.organization_id == org.id)).first()
        if not branding: branding = OrganizationSettings(company_name=org.name, primary_color="#667eea")

    return templates.TemplateResponse("upload.html", {
            "request": request,
            "user": current_user,
            "organization": org.name,
            "branding": branding
    })

@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring"""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }


# ============================================================================
# RUN SERVER
# ============================================================================

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
