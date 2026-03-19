# CySEC Compliance Platform — Security Whitepaper
**Version**: 1.0 | **Classification**: Confidential  
**Date**: March 2026 | **Audience**: CISOs, Compliance Officers, Enterprise Buyers

---

## Executive Summary

This document describes the security posture of the CySEC Compliance Platform. It covers access control, data protection, GDPR data flows, incident response, and vulnerability management. The platform is designed to meet the requirements of **GDPR Article 32** (appropriate technical and organisational security measures) and CySEC's data security guidelines.

---

## 1. Access Control Matrix (Full RBAC)

### 1.1 API Endpoint Permissions

| Endpoint | viewer | compliance_officer | admin |
|---|---|---|---|
| `GET /dashboard` | ✅ | ✅ | ✅ |
| `GET /cases/{id}` | ✅ | ✅ | ✅ |
| `GET /api/cases/{id}/pdf` | ✅ | ✅ | ✅ |
| `POST /api/upload` | ❌ | ✅ | ✅ |
| `GET /settings` | ❌ | ❌ | ✅ |
| `POST /settings/branding` | ❌ | ❌ | ✅ |
| `GET /settings/billing` | ❌ | ❌ | ✅ |
| `POST /api/billing/upgrade` | ❌ | ❌ | ✅ |
| `GET /auth/me` | ✅ | ✅ | ✅ |
| `POST /auth/register` | Public | Public | Public |
| `POST /auth/login` | Public | Public | Public |
| `DELETE /api/users/{id}` | ❌ | ❌ | ✅ |

### 1.2 Authentication Flow

```
Client                    Server
  │                          │
  │  POST /auth/login        │
  │  {email, password}       │
  │─────────────────────────►│
  │                          │  BCrypt.verify(password, hash)
  │                          │  JWT.sign({user_id, org_id, role}, SECRET, exp=8h)
  │  {access_token: "eyJ..."}│
  │◄─────────────────────────│
  │                          │
  │  GET /dashboard          │
  │  Authorization: Bearer eyJ...
  │─────────────────────────►│
  │                          │  JWT.verify(token, SECRET)
  │                          │  → bind organization_id context
  │                          │  → query filtered by organization_id
  │  200 OK {cases: [...]}   │
  │◄─────────────────────────│
```

---

## 2. GDPR Data Flow Analysis

### 2.1 Data Inventory (PII Data Points)

| Data Item | Storage Location | Encryption | Retention | Lawful Basis |
|---|---|---|---|---|
| User email address | PostgreSQL `user.email` | AES-256 at rest | Life of account | Contract |
| Hashed password | PostgreSQL `user.hashed_password` | BCrypt + AES-256 | Life of account | Contract |
| Client name (from org) | PostgreSQL `organization.name` | AES-256 at rest | Life of contract | Contract |
| Call transcript text | PostgreSQL `riskflag.transcript_excerpt` | AES-256 at rest | 7 years (CySEC) | Legal obligation |
| Audio file (original) | File volume `/data/uploads/` | Volume encrypted | 90 days (configurable) | Legal obligation |
| IP address | PostgreSQL `auditlog.ip_address` | AES-256 at rest | 12 months | Legitimate interest |
| JWT token | Client browser (cookie/memory) | TLS 1.3 in transit | 8 hours (auto-expire) | Contract |

### 2.2 Data Subject Rights Implementation

| GDPR Right | Implementation Status | How to Execute |
|---|---|---|
| **Right of Access (Art. 15)** | ✅ Available | Admin exports all org data via `/api/export` |
| **Right to Erasure (Art. 17)** | ⏳ Planned | Manual deletion by admin; automated deletion pipeline planned |
| **Right to Portability (Art. 20)** | ⏳ Planned | JSON export endpoint planned |
| **Right to Rectification (Art. 16)** | ✅ Available | Admin can update user profile data |
| **Right to Object (Art. 21)** | ✅ Available | Users can request account deletion |

### 2.3 Data Processing Locations

| Data Type | Processing Location | Jurisdiction |
|---|---|---|
| All platform data | Hetzner Frankfurt | 🇩🇪 Germany (EU) |
| Payment processing | Paddle.com | 🇬🇧 UK / 🇺🇸 US (Paddle SCC applies) |
| Email delivery | Resend.com | 🇺🇸 US (Resend SCC applies) |

> All EU Standard Contractual Clauses (SCCs) are in place with sub-processors.

---

## 3. Penetration Test Checklist (OWASP Top 10 Coverage)

| OWASP Risk | Status | Mitigation Implemented |
|---|---|---|
| **A01: Broken Access Control** | ✅ Mitigated | RBAC enforced server-side; `organization_id` filter on all queries |
| **A02: Cryptographic Failures** | ✅ Mitigated | TLS 1.3, BCrypt passwords, AES-256 DB volume |
| **A03: Injection** | ✅ Mitigated | SQLModel ORM with parameterized queries (no raw SQL) |
| **A04: Insecure Design** | ✅ Mitigated | Multi-tenant isolation by design; STRIDE analysis complete |
| **A05: Security Misconfiguration** | ⚠️ Partial | `.env` excluded from Git; Docker network isolated. TODO: remove `CORS *` |
| **A06: Vulnerable Components** | ⚠️ Partial | `pip audit` recommended monthly; no known CVEs in core deps |
| **A07: Auth & Session Failures** | ✅ Mitigated | JWT with short expiry; BCrypt; no plaintext passwords |
| **A08: Software & Data Integrity** | ✅ Mitigated | Docker images pinned; `.dockerignore` excludes secrets |
| **A09: Logging & Monitoring** | ✅ Mitigated | Structured audit logs on all data access events |
| **A10: SSRF** | ✅ Mitigated | LLM calls go to internal Docker service (not user-supplied URLs) |

---

## 4. Secret & Key Management Policy

| Secret | Storage | Rotation Policy |
|---|---|---|
| `JWT_SECRET_KEY` | `.env` file, server-only | Rotate every 90 days; rotate immediately on suspected compromise |
| `PADDLE_API_KEY` | `.env` file, server-only | Rotate annually or on staff change |
| `PADDLE_WEBHOOK_SECRET` | `.env` file, server-only | Rotate on every webhook endpoint change |
| Database credentials | `.env` file, server-only | Rotate every 180 days |
| SSH private key (server access) | Developer machine only | Per-developer; revoke immediately on offboarding |

> **Critical**: Secrets must NEVER be committed to version control. The `.gitignore` excludes `.env` by default. Pre-commit hooks should be added to enforce this.

```bash
# Verify .env is not tracked
git ls-files .env  # Must return nothing
```

---

## 5. Incident Response Plan

### 5.1 Classification

| Severity | Definition | Response Time |
|---|---|---|
| P1 — Critical | Data breach, cross-tenant access, credential compromise | < 1 hour |
| P2 — High | Authentication bypass, privilege escalation | < 4 hours |
| P3 — Medium | Service outage, failed backups | < 24 hours |
| P4 — Low | Individual feature unavailability, non-sensitive config issue | < 72 hours |

### 5.2 Response Procedure

**Step 1 — Detection** (0–15 min)
- Source: monitoring alert, user report, or audit log anomaly
- Assign incident owner

**Step 2 — Containment** (15–60 min)
- For credential compromise: rotate all secrets immediately
- For cross-tenant leak: disable affected organization accounts
- For service compromise: take application offline (scale to 0)

**Step 3 — Eradication** (1–4 hours)
- Identify root cause from audit logs + application logs
- Apply fix, test in staging
- Deploy patched version

**Step 4 — Recovery** (4–8 hours)
- Re-enable service with hardened configuration
- Verify all tests pass
- Notify affected clients

**Step 5 — GDPR Notification** (within 72 hours of detection)
- If personal data was breached: notify Cyprus PDPC (Data Protection Commissioner)
- Notify affected data subjects if high risk to their rights
- Document the incident in the internal breach register

---

## 6. Dependency Vulnerability Management

```bash
# Run monthly
source venv/bin/activate
pip install pip-audit
pip-audit -r requirements.txt

# View results
# pip-audit will flag any known CVEs in pinned dependencies
```

Key dependencies and CVE status as of March 2026:

| Package | Version | Known CVEs |
|---|---|---|
| `fastapi` | ≥0.100 | None |
| `pydantic` | ≥2.0 | None |
| `python-jose` | ≥3.3 | Monitor: JOSE parsing issues historically |
| `passlib[bcrypt]` | ≥1.7 | None |
| `sqlmodel` | ≥0.0.14 | None |
| `requests` | ≥2.31 | None |
| `whisper` | latest | None |

> Adopt **Dependabot** or **Renovate Bot** on the GitHub repository for automated dependency update PRs.

---

## 7. Security Hardening Checklist

### Production Server
- [ ] UFW/iptables: only ports 80, 443, 22 open
- [ ] SSH: disable root login (`PermitRootLogin no`)
- [ ] SSH: key-based auth only (`PasswordAuthentication no`)
- [ ] Auto-updates: `unattended-upgrades` enabled
- [ ] Fail2ban: enabled for SSH and Nginx

### Application
- [ ] `CORS allow_origins=["*"]` replaced with specific domain whitelist
- [ ] `ENV=production` set in `.env`
- [ ] Rate limiting added to `/auth/login` and `/api/upload`
- [ ] File upload size limit enforced (e.g., 100MB max)
- [ ] `Secure`, `HttpOnly`, `SameSite=Strict` on auth cookies

### Database
- [ ] PostgreSQL not exposed on public port (internal Docker network only)
- [ ] Regular automated daily backups configured
- [ ] `POSTGRES_PASSWORD` is strong (>20 chars, random)
