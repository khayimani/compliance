# CySEC Compliance Platform — Architecture Whitepaper
**Version**: 2.0 | **Classification**: Confidential — Client Distribution  
**Date**: March 2026 | **Status**: Production Architecture

---

## Executive Summary

This document describes the technical architecture of the CySEC Compliance Automation Platform — a multi-tenant, cloud-native SaaS platform designed to automate compliance monitoring for CIF (Cyprus Investment Firm) brokers regulated under CySEC, MiFID II, ESMA, and MAR.

The platform converts raw broker–client call recordings into structured compliance audit events in real time, applying a three-layer AI detection architecture to surface regulatory violations across 14 mapped regulation articles.

---

## 1. System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                     PUBLIC INTERNET (TLS 1.3)                       │
└───────────────┬─────────────────────────────────────────────────────┘
                │ HTTPS
┌───────────────▼─────────────────────────────────────────────────────┐
│                    NGINX REVERSE PROXY (SSL Termination)            │
│                    Hetzner Cloud — Frankfurt (EU)                   │
└───────────────┬─────────────────────────────────────────────────────┘
                │
┌───────────────▼─────────────────────────────────────────────────────┐
│                   FASTAPI APPLICATION SERVER                        │
│  ┌─────────────┐  ┌─────────────┐  ┌────────────┐  ┌───────────┐  │
│  │  Auth Layer │  │  Dashboard  │  │  Upload API │  │  Billing  │  │
│  │  JWT/RBAC   │  │  Routes     │  │  /api/upload│  │  (Paddle) │  │
│  └──────┬──────┘  └──────┬──────┘  └─────┬──────┘  └─────┬─────┘  │
│         └────────────────┴────────────────┴───────────────┘        │
│                           │                                         │
│  ┌────────────────────────▼────────────────────────────────────┐   │
│  │               RISK ANALYZER (3-Layer Pipeline)              │   │
│  │                                                              │   │
│  │  ┌──────────────┐ ┌────────────────┐ ┌──────────────────┐  │   │
│  │  │ Layer 1      │ │ Layer 2        │ │ Layer 3          │  │   │
│  │  │ Rules Engine │→│ ML Flag Model  │→│ LLM Client       │  │   │
│  │  │ (Regex/Dict) │ │ (Transformers) │ │ (vLLM/Mistral)   │  │   │
│  │  │ <1ms latency │ │ ~50ms latency  │ │ ~500ms latency   │  │   │
│  │  └──────────────┘ └────────────────┘ └──────────────────┘  │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────┬───────────────────────────────────────────┘
                          │
          ┌───────────────┴───────────────┐
          │                               │
┌─────────▼──────────┐       ┌────────────▼───────────┐
│    PostgreSQL DB    │       │    File Storage        │
│  (Multi-tenant,    │       │   (Audio / Exports)    │
│   AES-256 at rest) │       │   (Volume-mounted)     │
└────────────────────┘       └────────────────────────┘
```

---

## 2. Multi-Tenancy Architecture

### 2.1 Tenant Isolation Model

Every entity in the database is scoped to an `organization_id` (a 32-bit integer primary key). This provides **Row-Level Isolation** at the application layer, enforced by every database query:

```python
# Example: All case queries filter by organization_id
select(Case).where(Case.organization_id == current_user.organization_id)
```

**Isolation Guarantees**:
- No cross-tenant query is possible without first acquiring a valid JWT token belonging to that tenant.
- All API routes use `Depends(get_current_user)` which decodes the JWT and binds the organization context before any database access.
- Audit logs record every data access event with the `user_id`, `organization_id`, IP address, and timestamp.

### 2.2 Database Schema — Tenant Relationships

```
Organization (1) ──────────────── (M) User
     │                                 │
     │ (1)                             │ (creates)
     │                         AuditLog (M)
     │ (1)
     ├────────────────────────── (M) Case
     │                                 │
     │                                 │ (1)
     │                                 ├── (M) RiskFlag
     │
     └────────────────────────── (1) OrganizationSettings
                                       │ (logo, color, name)
```

### 2.3 Subscription Tiers

| Tier | Monthly Call Limit | Price | Target Client |
|---|---|---|---|
| Starter | 50 calls/month | €0 (free trial) | SME brokers |
| Professional | 2,000 calls/month | €100/month | Mid-size CIF |
| Enterprise | 100,000 calls/month | €500/month | Large-scale broker |

---

## 3. Authentication & Authorization

### 3.1 JWT Token Architecture

- Tokens are signed with **HS256** using a 256-bit secret key (`JWT_SECRET_KEY`).
- Token expiry: **8 hours** (configurable).
- Tokens contain: `user_id`, `organization_id`, `role`, `exp`.
- No server-side session storage — tokens are fully stateless.

### 3.2 Role-Based Access Control (RBAC)

| Role | Dashboard | Upload | Export PDF | Settings | Billing | Admin Panel |
|---|---|---|---|---|---|---|
| `viewer` | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ |
| `compliance_officer` | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |
| `admin` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

### 3.3 Password Security
- Passwords are hashed with **Bcrypt** (cost factor 12) — never stored in plaintext.
- Password reset tokens are time-limited (1 hour) and single-use.

---

## 4. Detection Pipeline Architecture

### 4.1 Three-Layer Model

The platform uses a cascading detection architecture inspired by defence-in-depth principles:

| Layer | Engine | Method | Latency | Coverage |
|---|---|---|---|---|
| 1 | **Rules Engine** | Compiled regex + absence detection | <1ms | Explicit keyword violations |
| 2 | **ML Flag Model** | Sentence-transformer cosine similarity | ~50ms | Paraphrases & synonyms |
| 3 | **LLM Client** | Generative reasoning (Mistral-7B) | ~500ms | Nuanced contextual violations |

**Deduplication**: After all three layers run, flags are merged by `(regulation_reference, transcript_excerpt[:80])`. The highest-confidence flag per unique event is retained. Results are sorted by confidence descending.

### 4.2 Speech-to-Text (STT) Layer

- **Engine**: OpenAI Whisper (open-source, self-hosted)
- **Models**: `tiny` → `base` → `small` → `medium` → `large-v2`
- **Recommended**: `small` for development; `large-v2` for production.
- Audio is segmented with speaker diarisation, producing `{speaker, text, start, end}` segments.
- All audio files are stored only within the tenant's file volume — no third-party STT API calls.

---

## 5. Data Encryption Architecture

### 5.1 Encryption in Transit
- All HTTP traffic is served via **TLS 1.3** (enforced by Nginx).
- Internal Docker network traffic is isolated from public interfaces.
- JWT tokens transmitted in `Authorization: Bearer` headers only — never in URL parameters.

### 5.2 Encryption at Rest
- PostgreSQL data directory is volume-mounted on an **AES-256** encrypted disk (Hetzner provides this natively with LUKS on dedicated nodes, or configurable per block volume).
- Uploaded audio files stored on encrypted block volumes.
- Environment variables (secrets) are mounted from `.env` files — never baked into Docker images.

---

## 6. Audit Trail Architecture

Every user action that touches compliance data is written to the `AuditLog` table:

```
AuditLog {
    id              INT PK
    organization_id INT FK
    user_id         INT FK
    action          VARCHAR    -- e.g. "login", "view_case", "export_pdf"
    resource_type   VARCHAR    -- e.g. "Case", "Organization"
    resource_id     VARCHAR
    ip_address      VARCHAR
    timestamp       DATETIME
}
```

Audit logs are **append-only** — no application route permits deletion or modification of audit records. This satisfies CySEC's requirement for a tamper-evident compliance trail.

---

## 7. Threat Model (STRIDE Analysis)

| Threat | Component | Risk | Mitigation |
|---|---|---|---|
| **Spoofing** | JWT tokens | Medium | Short expiry (8h), strong secret rotation policy |
| **Tampering** | Audit logs | High | Append-only DB policy, no DELETE on AuditLog |
| **Repudiation** | User actions | Medium | Audit log with IP address per action |
| **Information Disclosure** | Cross-tenant data | Critical | `organization_id` enforced on every DB query |
| **DoS** | Upload endpoint | Medium | File size limits, rate limiting (planned) |
| **Elevation of Privilege** | Role escalation | High | RBAC enforced server-side on every route |

---

## 8. Scalability Architecture

### 8.1 Horizontal Scaling Path

```
Phase 1 (Current):   Single VPS, SQLite → PostgreSQL
Phase 2 (50+ orgs):  Docker Swarm or K8s, separate worker containers for STT
Phase 3 (200+ orgs): Managed PostgreSQL (e.g., Hetzner Managed DB), Redis for job queues,
                     separate audio processing workers (Celery + Redis)
```

### 8.2 Performance Targets (Production)

| Operation | Target P95 Latency |
|---|---|
| Login (JWT issue) | < 200ms |
| Dashboard load (100 cases) | < 800ms |
| Rules-only analysis (1 call) | < 100ms |
| Full 3-layer analysis (1 call) | < 3s (with vLLM) |
| PDF report export | < 2s |

---

## 9. Disaster Recovery & Business Continuity

| Parameter | Target |
|---|---|
| **RTO** (Recovery Time Objective) | < 2 hours |
| **RPO** (Recovery Point Objective) | < 24 hours |
| **Backup Frequency** | Daily automated PostgreSQL dump |
| **Backup Retention** | 30 days (Hetzner Backups) |
| **Backup Storage** | Off-site Hetzner Backup Volume |

---

## 10. Deployment Architecture

```
docker-compose.prod.yml
├── db          (postgres:15, persistent volume, health-checked)
├── dashboard   (Python 3.12, FastAPI, uvicorn, multi-worker)
└── vllm        (optional GPU profile; Mistral-7B quantized)
```

Production is deployed behind Nginx (reverse proxy + SSL termination) on a Hetzner CX22 node in the Frankfurt `eu-central` region.

All services communicate over the internal Docker bridge network — only ports 80/443 are exposed to the public internet.
