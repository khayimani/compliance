# Service-Ready Productization Roadmap
## Technical Implementation Plan for Commercial Launch

**Timeline**: 6-8 weeks  
**Goal**: Transform MVP into production-ready B2B SaaS platform  
**Priority**: Must-have features for first paying customers

---

## Phase 1: Critical Service-Ready Features (Weeks 1-4)

### 1.1 Multi-Tenancy Architecture (Week 1-2)

#### Database Schema Updates

**Add organization/tenant support**:

```sql
-- New table: organizations
CREATE TABLE organization (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    subscription_tier VARCHAR(50) DEFAULT 'professional',
    max_calls_per_month INTEGER DEFAULT 2000,
    is_active BOOLEAN DEFAULT TRUE
);

-- New table: users (for authentication)
CREATE TABLE user (
    id SERIAL PRIMARY KEY,
    organization_id INTEGER REFERENCES organization(id),
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(255),
    role VARCHAR(50) DEFAULT 'viewer', -- admin, compliance_officer, viewer
    created_at TIMESTAMP DEFAULT NOW(),
    last_login TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE
);

-- Update existing tables
ALTER TABLE case ADD COLUMN organization_id INTEGER REFERENCES organization(id);
CREATE INDEX idx_case_org ON case(organization_id);
```

**Implementation files**:
- `core/models.py`: Add `Organization`, `User` models
- `core/db.py`: Update schema, add tenant filtering
- `dashboard/auth.py`: JWT authentication middleware
- `dashboard/main.py`: Add organization context to all queries

#### Row-Level Security

```python
# core/db.py - Add tenant filtering
from contextvars import ContextVar

current_organization_id: ContextVar[int] = ContextVar('current_organization_id')

class TenantSession:
    def __init__(self, organization_id: int):
        self.organization_id = organization_id
    
    def __enter__(self):
        current_organization_id.set(self.organization_id)
        return get_session()
    
    def __exit__(self, *args):
        current_organization_id.set(None)

# Automatic filtering in queries
def get_cases(session):
    org_id = current_organization_id.get()
    return session.exec(
        select(Case).where(Case.organization_id == org_id)
    ).all()
```

---

### 1.2 Authentication & Authorization (Week 2)

#### JWT-Based Authentication

**Dependencies**:
```bash
pip install python-jose[cryptography] passlib[bcrypt]
```

**Implementation**:

```python
# dashboard/auth.py
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

SECRET_KEY = "your-secret-key-here"  # Use env variable
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401)
        # Fetch user from DB
        return get_user_by_id(user_id)
    except JWTError:
        raise HTTPException(status_code=401)
```

**Endpoints to add**:
- `POST /auth/register`: Create new organization + admin user
- `POST /auth/login`: Email/password login → JWT token
- `POST /auth/refresh`: Refresh expired tokens
- `GET /auth/me`: Get current user info

**Role-Based Access Control**:
```python
def check_role(required_role: str):
    def role_checker(current_user = Depends(get_current_user)):
        if current_user.role not in [required_role, "admin"]:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return current_user
    return role_checker

# Usage in endpoints
@app.get("/cases")
async def list_cases(user = Depends(check_role("compliance_officer"))):
    # Only compliance officers and admins can access
    pass
```

---

### 1.3 Security Hardening (Week 2-3)

#### Encryption at Rest

**Database encryption** (PostgreSQL with pgcrypto):
```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Encrypt sensitive fields
ALTER TABLE case ADD COLUMN encrypted_transcript BYTEA;

-- Application-level encryption
```

```python
# core/encryption.py
from cryptography.fernet import Fernet
import os

ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")  # Store in env
cipher = Fernet(ENCRYPTION_KEY)

def encrypt_text(plaintext: str) -> bytes:
    return cipher.encrypt(plaintext.encode())

def decrypt_text(ciphertext: bytes) -> str:
    return cipher.decrypt(ciphertext).decode()
```

#### TLS/SSL Configuration

**Nginx SSL termination** (production):
```nginx
server {
    listen 443 ssl http2;
    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    
    # Security headers
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
}
```

#### Audit Logging

```python
# core/audit.py
from datetime import datetime
from sqlmodel import Field, SQLModel

class AuditLog(SQLModel, table=True):
    id: int = Field(primary_key=True)
    organization_id: int
    user_id: int
    action: str  # "view_case", "export_pdf", "delete_case"
    resource_type: str  # "case", "user", "organization"
    resource_id: int
    ip_address: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict = {}

# Usage
def log_audit(action: str, resource_type: str, resource_id: int, user_id: int):
    log = AuditLog(
        organization_id=current_org_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=request.client.host
    )
    session.add(log)
    session.commit()
```

---

### 1.4 Production STT Deployment (Week 3)

#### OpenAI Whisper with GPU

**Installation**:
```bash
# Requires CUDA-enabled GPU
pip install openai-whisper torch torchvision torchaudio

# Download model
whisper --model large-v2 --download_model
```

**Implementation**:

```python
# core/stt.py - Replace MockSTTEngine
import whisper
import logging

logger = logging.getLogger("STT")

class WhisperSTTEngine(STTEngine):
    def __init__(self, model_size: str = "large-v2"):
        logger.info(f"Loading Whisper model: {model_size}")
        self.model = whisper.load_model(model_size)
        logger.info("Whisper model loaded successfully")
    
    def transcribe(self, filepath: str) -> Transcript:
        logger.info(f"Transcribing: {filepath}")
        
        # Run Whisper transcription
        result = self.model.transcribe(
            filepath,
            language="en",  # Auto-detect or specify
            task="transcribe",
            word_timestamps=True  # For precise timing
        )
        
        # Convert to our Transcript format
        segments = []
        for seg in result["segments"]:
            # Speaker diarization (simple heuristic for demo)
            speaker = self._detect_speaker(seg["text"])
            
            segments.append(TranscriptSegment(
                speaker=speaker,
                text=seg["text"].strip(),
                start=seg["start"],
                end=seg["end"]
            ))
        
        return Transcript(
            segments=segments,
            duration=result["duration"],
            language=result["language"]
        )
    
    def _detect_speaker(self, text: str) -> str:
        # Simple heuristic: questions = Client, statements = Agent
        # In production, use pyannote.audio for speaker diarization
        if "?" in text or text.lower().startswith(("how", "what", "when", "where", "why")):
            return "Client"
        return "Agent"
```

**Performance optimization**:
- Run on GPU (10x faster than CPU)
- Batch processing for multiple files
- Cache results in database to avoid re-transcription

---

### 1.5 White-Label Dashboard (Week 4)

#### Configurable Branding

**Organization settings**:
```python
# core/models.py
class OrganizationSettings(SQLModel, table=True):
    id: int = Field(primary_key=True)
    organization_id: int = Field(foreign_key="organization.id")
    logo_url: str = None
    primary_color: str = "#3B82F6"
    company_name: str
    custom_domain: str = None  # e.g., compliance.clientbroker.com
```

**Dynamic theming**:
```html
<!-- dashboard/frontend/templates/base.html -->
<style>
:root {
    --primary-color: {{ org_settings.primary_color }};
    --logo-url: url('{{ org_settings.logo_url }}');
}

.btn-primary {
    background-color: var(--primary-color);
}

.logo {
    background-image: var(--logo-url);
}
</style>
```

**Self-service branding UI**:
- `GET /settings/branding`: Show current branding
- `POST /settings/branding`: Update logo, colors, company name
- File upload for logo (S3 or local storage)

---

## Phase 2: Commercial Launch Features (Weeks 5-6)

### 2.1 Billing & Subscription Management (Week 5)

#### Stripe Integration

**Installation**:
```bash
pip install stripe
```

**Implementation**:

```python
# core/billing.py
import stripe
import os

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

class BillingService:
    def create_customer(self, organization_id: int, email: str, name: str):
        customer = stripe.Customer.create(
            email=email,
            name=name,
            metadata={"organization_id": organization_id}
        )
        # Save customer_id to organization
        update_organization(organization_id, stripe_customer_id=customer.id)
        return customer
    
    def create_subscription(self, customer_id: str, plan: str):
        # Plan IDs from Stripe Dashboard
        price_map = {
            "starter": "price_starter_12345",
            "professional": "price_pro_12345",
            "enterprise": "price_enterprise_12345"
        }
        
        subscription = stripe.Subscription.create(
            customer=customer_id,
            items=[{"price": price_map[plan]}],
            trial_period_days=30  # Free trial
        )
        return subscription
    
    def check_usage_limits(self, organization_id: int):
        org = get_organization(organization_id)
        current_month_calls = count_cases_this_month(organization_id)
        
        if current_month_calls >= org.max_calls_per_month:
            raise HTTPException(
                status_code=429,
                detail=f"Monthly limit reached ({org.max_calls_per_month} calls). Upgrade plan."
            )
```

**Webhooks** (for subscription updates):
```python
@app.post("/webhooks/stripe")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    
    event = stripe.Webhook.construct_event(
        payload, sig_header, os.getenv("STRIPE_WEBHOOK_SECRET")
    )
    
    if event["type"] == "customer.subscription.deleted":
        # Deactivate organization
        customer_id = event["data"]["object"]["customer"]
        org = get_org_by_stripe_customer(customer_id)
        org.is_active = False
        session.commit()
    
    return {"status": "success"}
```

---

### 2.2 Usage Metering & Limits

**Track calls per month**:
```python
# Enforce limits on ingestion
@app.post("/api/ingest")
async def ingest_file(file: UploadFile, user = Depends(get_current_user)):
    billing.check_usage_limits(user.organization_id)
    
    # Process file
    result = analyzer.process_file(file.filename)
    
    # Increment usage counter
    increment_monthly_usage(user.organization_id)
    
    return result
```

**Usage dashboard**:
- Show current month usage vs. limit
- Charts: calls per day, violations per day
- Upgrade prompts when nearing limit

---

### 2.3 Deployment Automation (Week 5)

#### Docker Compose for Production

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  db:
    image: postgres:15
    volumes:
      - postgres_data:/var/lib/postgresql/data
    environment:
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    restart: always

  dashboard:
    build: ./dashboard
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql://admin:${DB_PASSWORD}@db:5432/compliance_core
      STRIPE_SECRET_KEY: ${STRIPE_SECRET_KEY}
    depends_on:
      - db
    restart: always

  vllm:
    image: vllm/vllm-openai:latest
    runtime: nvidia  # GPU support
    ports:
      - "8080:8080"
    environment:
      - MODEL=mistralai/Mistral-7B-Instruct-v0.2
    restart: always

volumes:
  postgres_data:
```

**Deploy script**:
```bash
#!/bin/bash
# deploy.sh

docker-compose -f docker-compose.prod.yml pull
docker-compose -f docker-compose.prod.yml up -d
docker-compose -f docker-compose.prod.yml exec dashboard python init_db.py

echo "Deployment complete!"
```

---

### 2.4 Monitoring & Alerting (Week 6)

#### Prometheus Metrics

```python
# dashboard/main.py
from prometheus_client import Counter, Histogram, generate_latest

# Metrics
requests_total = Counter('http_requests_total', 'Total HTTP requests', ['method', 'endpoint'])
request_duration = Histogram('http_request_duration_seconds', 'HTTP request duration')
cases_processed = Counter('cases_processed_total', 'Total cases analyzed', ['organization'])

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type="text/plain")

@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    with request_duration.time():
        response = await call_next(request)
    requests_total.labels(method=request.method, endpoint=request.url.path).inc()
    return response
```

**Grafana dashboard** (import JSON):
- Request rate & latency
- Database connections
- LLM inference time
- Error rate by endpoint

**PagerDuty alerts**:
- Uptime < 99.5%
- Error rate > 1%
- Database connection failures

---

## Phase 3: Sales Enablement (Week 6)

### 3.1 Demo Environment

**Seed data script**:
```python
# scripts/create_demo_data.py
import random
from faker import Faker

fake = Faker()

def create_demo_organization():
    org = Organization(
        name="Demo Broker Ltd",
        slug="demo-broker",
        subscription_tier="professional"
    )
    session.add(org)
    session.commit()
    
    # Create 50 demo cases with realistic violations
    for i in range(50):
        case = Case(
            organization_id=org.id,
            filename=f"call_{i:03d}.mp3",
            processed_at=fake.date_time_this_month()
        )
        session.add(case)
        
        # Add random violations
        for _ in range(random.randint(0, 3)):
            flag = RiskFlag(
                case_id=case.id,
                category=random.choice(["Guaranteed Returns", "Pressure Selling"]),
                confidence=random.uniform(0.8, 1.0),
                transcript_excerpt=fake.sentence(),
                timestamp_start=random.uniform(0, 300),
                timestamp_end=random.uniform(300, 600),
                regulation_reference="MiFID II Art. 24(4)",
                explanation=fake.paragraph(),
                source="Rules"
            )
            session.add(flag)
    
    session.commit()
    print(f"Created demo org: {org.slug}")

if __name__ == "__main__":
    create_demo_organization()
```

**Demo credentials**:
- Email: `demo@compliance-platform.com`
- Password: `demo123`
- Auto-reset every 24 hours

---

### 3.2 Sales Collateral

#### ROI Calculator Widget

```javascript
// static/roi-calculator.js
function calculateROI() {
    const agents = parseInt(document.getElementById('agents').value);
    const callsPerDay = parseInt(document.getElementById('calls-per-day').value);
    
    // Assumptions
    const manualReviewTime = 15; // minutes per call
    const complianceOfficerCost = 50; // €/hour
    const platformCost = agents < 30 ? 2500 : (agents < 100 ? 6500 : 15000);
    
    // Calculations
    const monthlyManualCost = (callsPerDay * 22 * manualReviewTime / 60) * complianceOfficerCost;
    const monthlySavings = monthlyManualCost - platformCost;
    const annualSavings = monthlySavings * 12;
    const roi = ((annualSavings / (platformCost * 12)) * 100).toFixed(0);
    
    // Display
    document.getElementById('manual-cost').innerText = `€${monthlyManualCost.toLocaleString()}`;
    document.getElementById('platform-cost').innerText = `€${platformCost.toLocaleString()}`;
    document.getElementById('savings').innerText = `€${monthlySavings.toLocaleString()}`;
    document.getElementById('roi').innerText = `${roi}%`;
}
```

**Output**: "Save €87,500/year with 175% ROI"

---

## Critical Dependencies

### Infrastructure
- [ ] PostgreSQL 15+ database server
- [ ] GPU server for vLLM (NVIDIA A10 or better)
- [ ] SSL certificate (Let's Encrypt)
- [ ] Domain name

### Third-Party Services
- [ ] Stripe account (billing)
- [ ] SendGrid/Postmark (transactional emails)
- [ ] AWS S3 or similar (file storage)
- [ ] Sentry (error tracking)

### Estimated Costs
- **Development time**: 6-8 weeks × 1 developer = €20K-€30K
- **Infrastructure**: €500-€1,000/month (servers, GPU, database)
- **SaaS tools**: €200/month (Stripe, SendGrid, Sentry)
- **Total pre-launch**: €25K-€35K

---

## Launch Readiness Checklist

### Technical
- [ ] Multi-tenancy fully implemented
- [ ] JWT authentication working
- [ ] Stripe billing integrated
- [ ] Production STT deployed
- [ ] Database backups automated
- [ ] SSL configured
- [ ] Monitoring dashboards live

### Legal & Compliance
- [ ] Terms of Service drafted
- [ ] Privacy Policy (GDPR-compliant)
- [ ] Data Processing Agreement (DPA)
- [ ] Security audit completed
- [ ] Insurance (E&O, cyber liability)

### Sales & Marketing
- [ ] Demo environment set up
- [ ] Sales deck finalized
- [ ] Pricing page published
- [ ] First 10 prospect calls booked

---

**Status**: Ready for implementation  
**Next Step**: Kick off multi-tenancy development (Week 1)
