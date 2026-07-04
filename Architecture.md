# Architecture — eParole (Karnataka State Prisons)

## System Overview

Two front doors, one backend, one database, one shared audit chain.

```
              PUBLIC INTERNET                      KSWAN (internal)
                    │                                     │
       ┌────────────▼────────────┐          ┌────────────▼────────────┐
       │  Applicant SPA          │          │  Staff SPA              │
       │  apply.eparole.*.gov.in │          │  eparole.ksp.gov.in     │
       │  React 19 + Vite        │          │  React 19 + Vite        │
       └────────────┬────────────┘          └────────────┬────────────┘
                    │                                     │
       ┌────────────▼─────────────────────────────────────▼────────────┐
       │  Cloudflare / WAF                    Nginx (KSWAN)             │
       │  - rate limit /apply/*               - SSL termination         │
       │  - CAPTCHA on signup                 - static SPA serving      │
       │  - bot filter                        - /api/* proxy → gunicorn │
       └────────────┬─────────────────────────────────────┬────────────┘
                    │                                     │
                    └──────────────┬──────────────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │  Nginx (internal reverse)   │
                    │  routes /api/* to gunicorn  │
                    │  on 127.0.0.1:8000          │
                    └──────────────┬──────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │  FastAPI (single instance)  │
                    │  Gunicorn + Uvicorn workers │
                    └───┬─────────────┬───────────┘
                        │             │
             ┌──────────▼──┐     ┌────▼──────────────────┐
             │  MySQL 8+   │     │  File storage         │
             │  eparole    │     │  /opt/eparole/uploads/│
             └─────────────┘     │  - application_docs   │
                                 │  - signed_pdfs        │
                                 │  - police_reports     │
                                 └──────────┬────────────┘
                                            │
                                 ┌──────────▼────────────┐
                                 │  Aadhaar eSign gateway│
                                 │  (NSDL / CDAC eSign)  │
                                 └───────────────────────┘
```

**Two-portal, one-backend rationale.** The applicant portal and the
staff portal share the same domain model (applications, events, orders,
signatures) — sharing the backend prevents drift and keeps the audit
chain single-sourced. They differ in **auth entry point** and **UI
surface only**; served as two independent Vite builds so a compromised
CDN on the public side can't leak the staff SPA source.

**Same DB, one schema.** No separate applicant DB. Public exposure is
mitigated at the application layer with strict `applicant_id`
row-level filters + rate limiting + WAF.

---

## Authentication & Authorization

### Two entry points, one JWT format

Both portals mint the same JWT after successful login. The token
carries a `portal` claim (`applicant` | `staff`) that a middleware
uses to reject cross-portal use — an applicant token cannot call
staff-only endpoints even if leaked, and vice versa.

```json
{
  "sub": "user_id",
  "role": "applicant | case_worker | jailor | ... | dg_pcs",
  "portal": "applicant | staff",
  "prison_id": 12,       // null for applicants, HQ, police
  "ps_id": 34,           // set for police roles
  "aadhaar_verified": true
}
```

- **Algorithm**: HS256, secret via `EPRL_JWT_SECRET` (fail-loud on
  missing / short — day-one hardening, no CyberFraud-style
  regression).
- **Expiry**: 8 hours for staff, 2 hours for applicants (public
  portal is higher risk).
- **Hashing**: bcrypt (passlib), pinned `bcrypt>=4.0.1,<4.1` from
  day one — no repeat of the CyberFraud drift.

### Applicant signup flow

```
Applicant                Backend                       External
    │                       │                            │
    ├── POST /apply/signup ─▶                            │
    │  {name, mobile,        │                           │
    │   aadhaar_last_4,      │                           │
    │   password}            │                           │
    │                       ├── check no existing user   │
    │                       ├── send mobile OTP ────────▶│  (KSP SMS gateway)
    │◀── {signup_token} ────┤                            │
    │                       │                            │
    ├── POST /apply/verify ─▶                            │
    │  {signup_token, otp}   │                           │
    │                       ├── verify OTP               │
    │                       ├── initiate Aadhaar eKYC ──▶│  (UIDAI OTP)
    │                       │                            │
    │◀── {aadhaar_otp_req} ─┤                            │
    │                       │                            │
    ├── POST /apply/verify ─▶                            │
    │  {aadhaar_otp}         │                           │
    │                       ├── verify with UIDAI ──────▶│
    │                       ├── create User row          │
    │◀── {jwt, user}────────┤                            │
```

**Rate limits** on signup and login endpoints — 5 signups / hour /
IP + CAPTCHA after 3 attempts.

### Staff login flow

Same shape as CyberFraud v2 login: District → Prison → User ID
dropdown (from `/api/v1/staff/users/public?prison_id=X`) → password.
The prison-side dropdown auto-populates from staff usernames at that
prison. Police staff log in through their PS dropdown (reuses the
CyberFraud login pattern exactly).

### Role-Based Access

| Portal | Roles | Scope |
|---|---|---|
| Applicant | `applicant` | own applications only |
| Staff (Prison) | `case_worker`, `jailor`, `asp`, `superintendent`, `chief_superintendent` | own `prison_id` only |
| Staff (HQ) | `hq_case_worker`, `office_superintendent`, `hq_asp`, `aig`, `dg_pcs` | state-wide |
| Staff (Police) | `commissioner_sp`, `sho` | own `ps_id` (SHO) / district (COP) |
| Staff (Copy-marking) | `dc_dm`, `cjm_cmm`, `dlsa` | read-only, own district |
| System | `super_admin` | full CRUD on master data, no workflow approvals |

Middleware: every route declares required roles via a dependency
(`require_role("case_worker", "jailor")` etc.).

---

## Database Schema

### ERD

```
prisons ──┬── prisoners ───┬── applications ──┬── application_events (append-only)
          │                │                  ├── documents
          │                │                  ├── sureties
          │                │                  ├── police_verification_requests
          │                │                  ├── hq_scrutiny_records
          │                │                  ├── orders (release / rejection / endorsement)
          │                │                  ├── surrender_records
          │                │                  └── copy_marking_records
          │                │
          │                └── (via prisoner_id — 1:many)
          │
          └── users (staff at this prison)

users (applicants) ── applications (via applicant_id)

districts ── police_stations ── users (police-role staff)

orders ──── signature_records (Aadhaar eSign / DSC audit)
```

### Table Definitions

Detailed CREATE TABLE statements live in `database.md`. Highlights:

#### applications
```sql
CREATE TABLE applications (
    id                 VARCHAR(36) PRIMARY KEY,   -- UUID
    application_type   ENUM('ordinary','extension','emergency') NOT NULL,
    prisoner_id        VARCHAR(36) NOT NULL,      -- FK to prisoners
    applicant_id       INT NOT NULL,              -- FK to users (applicant portal)
    parent_application_id VARCHAR(36) NULL,       -- FK for extensions
    prison_id          INT NOT NULL,              -- denormalized for fast scoping
    days_requested     INT NOT NULL,
    reason_category    VARCHAR(50) NOT NULL,
    reason_details     TEXT,
    status             VARCHAR(40) NOT NULL,      -- see state machine below
    submitted_at       DATETIME NOT NULL,
    created_at         DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_status (status),
    INDEX ix_prisoner (prisoner_id),
    INDEX ix_applicant (applicant_id),
    INDEX ix_prison_status (prison_id, status)
);
```

#### application_events (append-only)
```sql
CREATE TABLE application_events (
    id             VARCHAR(36) PRIMARY KEY,
    application_id VARCHAR(36) NOT NULL,
    from_status    VARCHAR(40) NOT NULL,
    to_status      VARCHAR(40) NOT NULL,
    actor_user_id  INT NOT NULL,
    actor_role     VARCHAR(30) NOT NULL,
    action         VARCHAR(50) NOT NULL,          -- 'forward', 'reject', 'approve', ...
    remarks        TEXT,
    signature_id   VARCHAR(36) NULL,              -- FK to signature_records
    created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_application_time (application_id, created_at)
);
```

No `UPDATE` or `DELETE` route ever touches this table. That's the
audit-immutability guarantee — all "changes" become new rows.

#### signature_records
```sql
CREATE TABLE signature_records (
    id              VARCHAR(36) PRIMARY KEY,
    signed_document_path VARCHAR(500) NOT NULL,   -- e.g. /opt/eparole/uploads/signed/xyz.pdf
    document_sha256 CHAR(64) NOT NULL,
    signer_user_id  INT NOT NULL,
    signer_role     VARCHAR(30) NOT NULL,
    signature_method ENUM('aadhaar_esign','class3_dsc') NOT NULL,
    signature_txn_id VARCHAR(100) NOT NULL,       -- eSign gateway txn ref
    signature_cert_serial VARCHAR(100),           -- cert serial from CCA chain
    signed_at       DATETIME NOT NULL,
    verified        BOOLEAN DEFAULT TRUE,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

### State machine

Statuses (with allowed transitions guarded server-side):

```
DRAFT
  → SUBMITTED
    → CW_SCRUTINY_PENDING
      → JAILOR_PENDING
        → ASP_PENDING
          → SUPT_PENDING
            → CSP_PENDING
              → ENDORSEMENT_ISSUED (ineligible; terminal)
              │
              ├─(ordinary)─→ POLICE_VERIFICATION_PENDING
              │                → COP_ROUTING (SHO assignment)
              │                  → SHO_VERIFYING
              │                    → COP_RECEIVED
              │                      → POLICE_REPORT_RECEIVED
              │                        → SURETIES_PENDING
              │                          → HQ_CW_PENDING
              │                            → HQ_OS_PENDING
              │                              → HQ_ASP_PENDING
              │                                → AIG_PENDING
              │                                  → DG_PENDING
              │                                    → APPROVED → RELEASED
              │                                    │             → SURRENDERED (terminal)
              │                                    │             → OVERDUE → FIR_LODGED (terminal)
              │                                    → REJECTED (terminal)
              │
              ├─(extension)─→ HQ_CW_PENDING → ... → DG_PENDING
              │                → APPROVED (extension order) → EXTENDED
              │                → REJECTED (terminal)
              │
              └─(emergency)─→ POLICE_VERIFICATION_PENDING (SHO direct)
                                → POLICE_REPORT_RECEIVED
                                  → SURETIES_PENDING
                                    → CSP_APPROVED → RELEASED → ...
                                    → CSP_REJECTED (terminal)
```

Every transition is validated server-side against a table-driven
whitelist; illegal transitions return 409 with the allowed set.

---

## API Reference (top-level, non-exhaustive)

### Public applicant portal — `/api/v1/apply/*`
| Method | Endpoint | Auth |
|---|---|---|
| POST | `/signup` | none, rate-limited, CAPTCHA |
| POST | `/verify-otp` | none |
| POST | `/login` | none, rate-limited |
| GET | `/me` | Bearer (applicant) |
| GET | `/prisoners/lookup?prison_id=X&reg_no=Y` | Bearer (applicant) |
| POST | `/applications` | Bearer (applicant) |
| GET | `/applications` | Bearer (applicant) |
| GET | `/applications/{id}` | Bearer (applicant) — own only |
| POST | `/applications/{id}/documents` | Bearer (applicant) |
| POST | `/applications/{id}/sureties` | Bearer (applicant) |

### Staff portal — `/api/v1/staff/*`
| Method | Endpoint | Auth |
|---|---|---|
| POST | `/login` | none |
| GET | `/users/public?prison_id=X` | none (login-dropdown source) |
| GET | `/queue` | Bearer (staff) — items pending in caller's role queue |
| POST | `/applications/{id}/transition` | Bearer (staff) — with signature payload |
| POST | `/applications/{id}/police-verification` | Bearer (SHO/COP) |
| POST | `/applications/{id}/orders/release` | Bearer (DG or CSP) |
| POST | `/applications/{id}/orders/endorsement` | Bearer (CSP) |
| POST | `/applications/{id}/surrender` | Bearer (CSP) |
| GET | `/dashboard/*` | Bearer (staff) |
| GET | `/reports/*.pdf` | Bearer (staff) |

### Signatures — `/api/v1/sign/*`
| Method | Endpoint | Auth |
|---|---|---|
| POST | `/init` | Bearer — begin eSign session for a pending action |
| POST | `/callback` | signed — eSign gateway callback |
| GET | `/verify/{signature_id}` | none — anyone can verify a signature |

---

## Digital Signatures (facade-first)

Real Aadhaar eSign / DSC integration is deferred (kickoff decision,
2026-07-04). What ships day one is a **facade** the workflow layer
codes against; a stub implementation records enough for audit; a
real implementation can drop in without touching workflow code.

### Interface

```python
# services/esign.py
class ESignProvider(Protocol):
    async def initiate(
        self,
        *,
        pdf_bytes: bytes,
        actor_user_id: int,
        actor_role: str,
        purpose: str,          # e.g. "release_order", "police_verification"
    ) -> ESignSession: ...

    async def complete(
        self,
        session_id: str,
        callback_payload: dict,
    ) -> SignatureRecord: ...

    async def verify(
        self,
        signature_id: str,
    ) -> VerificationResult: ...


class StubESignProvider(ESignProvider):
    """MVP — synthesizes a signature record from the PDF hash + actor.
    Marks signature_records.signature_method='stub' so we can later
    identify pre-integration signatures."""
    ...


# Wired via config:
def get_esign_provider() -> ESignProvider:
    if settings.ESIGN_PROVIDER == "aadhaar":
        return AadhaarESignProvider(...)
    if settings.ESIGN_PROVIDER == "class3_dsc":
        return Class3DscProvider(...)
    return StubESignProvider()          # default
```

### Workflow integration

For every approval action:

1. Backend generates the PDF representing the action.
2. Backend calls `esign_provider.initiate(pdf_bytes, ...)`.
3. Stub returns a synthetic `session_id` and immediately marks
   ready-to-complete; real providers return a redirect URL for OTP.
4. Frontend calls `esign_provider.complete(session_id, ...)`.
5. `signature_records` row written; state transition commits.

Same shape whether the provider is stubbed or real. Later swap is
zero-migration — existing pre-real records stay valid with their
`signature_method='stub'` marker.

**Verification**: `/sign/verify/{id}` is public day one — returns
`{status: "stub", audit: {...}}` for stub signatures; returns
`{status: "verified", cert_chain: ...}` once a real provider is
active.

## Prisoner registry (facade-first)

Added Phase 1.5 (2026-07-04) after NIC screenshot review. Prisoners
live in the upstream **ePrisons** system — eParole reads them
through a facade rather than owning the master record.

```python
# services/prisoner_registry.py
class PrisonerRegistry(Protocol):
    async def list_eligible(
        self, *, jail_code: str | None, search: str | None,
        offset: int, limit: int,
    ) -> tuple[list[PrisonerCore], int]: ...
    async def get_full(self, pid: int) -> PrisonerFull: ...

class StubPrisonerRegistry(PrisonerRegistry):
    """In-memory backed by services/_prisoner_seed_data.py."""

# Selected via EPRL_PRISONER_REGISTRY_PROVIDER in config.py.
# Phase 12 adds EPrisonsApiRegistry over HTTPS.
```

The `PrisonerFull` record composes `PrisonerCore` + `list[Case]` +
`list[Remission]` + `list[Punishment]` + `SentenceCalculation` —
one-to-one with the read-only sections of the application form.

Real integration in Phase 12 will introduce a local `prisoners`
cache table so eligible-list search stays fast against a large
population (NIC's demo showed 4,956 eligible prisoners state-wide).

## Aadhaar Verification (facade-first)

Same pattern as eSign — the applicant signup flow uses an
`IdentityVerifier` interface:

```python
class IdentityVerifier(Protocol):
    async def send_otp(self, mobile: str) -> OtpSession: ...
    async def verify_otp(self, session_id: str, otp: str) -> IdentityRecord: ...

class StubIdentityVerifier(IdentityVerifier):
    """Accepts any OTP where otp == last-4 of mobile. Marks
    identity_records.method='stub' so real-integration cutover is
    identifiable."""
    ...
```

Wired via `settings.IDENTITY_VERIFIER = "stub" | "aadhaar_otp" | ...`.
The applicant portal's UX is identical regardless of provider.

---

## Production Deployment

### Server Architecture
- **New Ubuntu 24.04 VM**, isolated from CyberFraud.
- Nginx on 80/443 with SSL (Let's Encrypt).
- Gunicorn + Uvicorn workers on `127.0.0.1:8000`.
- MySQL 8 co-located for MVP; extract to a separate DB VM if
  concurrency demands.
- Cloudflare in front of the applicant portal domain for WAF +
  rate limiting; KSWAN nginx-only for the staff domain.

### Paths
- Source: `/opt/eparole-src/` (git checkout)
- Runtime: `/opt/eparole/`
- Backups: `/opt/eparole/backups/`
- Uploads: `/opt/eparole/uploads/`
- Signed docs: `/opt/eparole/uploads/signed/`

### systemd services
- `eparole-backend.service` — gunicorn on 8000
- `eparole-backup.timer` + `eparole-backup.service` — nightly DB dump
- `eparole-surrender-sweep.timer` — 00:15 IST cron for missed
  surrenders

### Env prefix
- `EPRL_` (parallels `CFDSR_`).

### Deploy scripts (per project conventions)
- `deploy/update.sh` — one-liner incremental deploy, self-verifies.
- `deploy/rotate-jwt-secret.sh` — mirrors the CyberFraud script.
- `deploy/install-backup.sh` — one-time backup automation install.
- `deploy/install-surrender-sweep.sh` — one-time sweep-job install.

---

## Frontend Architecture

Two Vite apps living in the same monorepo:

```
frontend-applicant/    # public-facing, Kannada + English
frontend-staff/        # KSWAN-facing, English
```

Both share a small shared library:
```
shared/
  api-client/          # apiFetch, token storage
  ui/                  # KSP-branded components
  types/               # cross-app types
```

Each app has its own Zustand auth store (different token TTLs,
different logout redirects).

### Routing (applicant)
```
/                       → landing (public)
/signup                 → OTP + Aadhaar signup
/login                  → applicant login
/dashboard              → my applications
/apply/new              → new application form
/apply/:id              → application status timeline
/apply/:id/sureties     → surety furnishing
/orders/:id             → signed PDF download
```

### Routing (staff)
```
/login                  → staff login (District → Prison → User ID)
/queue                  → items pending in my role queue
/applications/:id       → application detail + action panel
/applications/:id/sign  → eSign initiation
/dashboard              → role-scoped dashboards
/reports                → PDF report generator
/users                  → user management (super_admin)
```
