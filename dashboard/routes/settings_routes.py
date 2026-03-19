import shutil
import os
from fastapi import APIRouter, Depends, HTTPException, Request, File, UploadFile, Form
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import select

from core.db import get_session, Organization, User, OrganizationSettings
from core.auth import get_current_user, get_current_organization

router = APIRouter()
templates = Jinja2Templates(directory="dashboard/frontend/templates")

@router.get("/settings/branding", response_class=HTMLResponse)
async def branding_page(
    request: Request, 
    current_user: User = Depends(get_current_user)
):
    org = await get_current_organization(current_user)
    
    with get_session() as session:
        settings = session.exec(
            select(OrganizationSettings).where(OrganizationSettings.organization_id == org.id)
        ).first()
        
        if not settings:
            # Create default if missing
            settings = OrganizationSettings(
                organization_id=org.id,
                company_name=org.name,
                primary_color="#667eea"
            )
            session.add(settings)
            session.commit()
            session.refresh(settings)
            
    return templates.TemplateResponse("branding.html", {
        "request": request,
        "user": current_user,
        "organization": org,
        "branding": settings
    })

@router.post("/api/settings/branding")
async def update_branding(
    request: Request,
    company_name: str = Form(...),
    primary_color: str = Form(...),
    logo: UploadFile = File(None),
    current_user: User = Depends(get_current_user)
):
    org = await get_current_organization(current_user)
    
    with get_session() as session:
        settings = session.exec(
            select(OrganizationSettings).where(OrganizationSettings.organization_id == org.id)
        ).first()
        
        if not settings:
             settings = OrganizationSettings(organization_id=org.id, company_name=company_name)
        
        settings.company_name = company_name
        settings.primary_color = primary_color
        
        # Handle Logo Upload
        if logo and logo.filename:
            upload_dir = "dashboard/frontend/static/uploads/logos"
            os.makedirs(upload_dir, exist_ok=True)
            
            ext = logo.filename.split('.')[-1].lower()
            if ext in ['png', 'jpg', 'jpeg', 'svg', 'webp']:
                # Clean filename
                filename = f"logo_{org.id}_{os.urandom(4).hex()}.{ext}"
                file_path = os.path.join(upload_dir, filename)
                
                with open(file_path, "wb") as buffer:
                    shutil.copyfileobj(logo.file, buffer)
                
                settings.logo_url = f"/static/uploads/logos/{filename}"
        
        session.add(settings)
        session.commit()
        
    return RedirectResponse(url="/settings/branding", status_code=303)
