# Project: eParole (Karnataka State Prisons)

Digital replacement for KSP's paper parole trail. Two audiences
(public applicants + internal staff), one FastAPI backend, MySQL,
React 19 SPAs. Three workflow types — Ordinary, Ordinary Extension,
Emergency. Full audit chain with digital signatures (facade in Phase
0; real Aadhaar eSign / DSC integration in Phase 12).

See @SPEC.md for product spec, @Architecture.md for system design,
@PLAN.md for the 11-phase roadmap, @database.md for schema
conventions.

## Deployment Context

- **New Ubuntu 24.04 VM**, isolated from CyberFraud.
- **Source**: `/opt/eparole-src/` (git checkout).
- **Runtime**: `/opt/eparole/`.
- **Backups**: `/opt/eparole/backups/`.
- **Uploads / signed docs**: `/opt/eparole/uploads/`, `/opt/eparole/uploads/signed/`.
- **Backend**: `eparole-backend.service` (gunicorn + uvicorn on 127.0.0.1:8000).
- **Backups**: `eparole-backup.timer` + `.service`.
- **Surrender sweep**: `eparole-surrender-sweep.timer` (Phase 7).
- **Nginx**: SSL termination + static SPA serving + `/api/*` proxy.
- **DB**: `EPRL_DB_NAME=eparole`, root/password from `.env`.
- **Two domains**: `apply.eparole.karnataka.gov.in` (public) and `eparole.ksp.gov.in` (KSWAN). Placeholder — confirm before Phase 11.

---

## Repo structure

```
/backend                    # FastAPI (Python, port 8000)
  eparole.py                # App entry — CORS, router mounting, lifespan
  config.py                 # Pydantic Settings (env prefix: EPRL_)
                            # fail-loud on missing/default/short JWT_SECRET
  database.py               # SQLAlchemy async engine + session factory
  seed.py                   # Bootstrap super_admin + master data (Phase 1+)
  /auth
    security.py             # JWT + bcrypt (passlib, bcrypt pinned <4.1)
  /api
    deps.py                 # get_current_user, require_role dependencies
    routes_health.py        # /health, /api/v1/features (facade info)
    routes_auth.py          # applicant + staff login (Phase 1 fills in)
  /models
    __init__.py             # Registers every model on Base.metadata
    user.py                 # User (all 13 roles + applicant)
  /schemas
    __init__.py
    auth.py                 # Login req/resp, token payloads
  /services
    esign.py                # ESignProvider facade + StubESignProvider
    identity.py             # IdentityVerifier facade + StubIdentityVerifier
  /migrations               # Alembic (Phase 1+)
  /tests                    # pytest + httpx.AsyncClient
    conftest.py
    test_config.py          # Asserts fail-loud on default JWT_SECRET
    test_health.py
    test_esign_stub.py
    test_identity_stub.py
  requirements.txt

/frontend-applicant         # Public portal (React 19 + Vite, port 5173)
  /src/pages                # LandingPage, SignupPage, LoginPage
  /src/lib/api              # client.ts, auth.ts
  /src/lib/stores           # auth-store.ts (Zustand)
  /src/assets               # ksp_logo.png
  package.json
  vite.config.ts
  tailwind.config.js
  tsconfig.json

/frontend-staff             # KSWAN portal (React 19 + Vite, port 5174)
  /src/components/auth      # LoginForm.tsx (District → Prison → User ID)
  /src/pages                # LoginPage
  /src/lib/api              # client.ts, auth.ts
  /src/lib/stores           # auth-store.ts
  /src/assets               # ksp_logo.png
  package.json
  vite.config.ts

/deploy                     # Ubuntu deploy scripts (per project conventions)
  update.sh                 # One-liner incremental deploy, self-verifies
  rotate-jwt-secret.sh      # JWT secret rotation on prod
  backup-db.sh              # Nightly MySQL dump
  install-backup.sh         # One-time backup automation install
  eparole-backend.service   # systemd unit
  eparole-backup.service    # systemd unit
  eparole-backup.timer      # systemd timer
  nginx.conf                # Reference nginx config
  README.md                 # Operator docs

.env.example                # Copy to backend/.env
```

---

## Essential commands

```bash
# ── Backend ──────────────────────────────────────────────────
cd backend
pip install -r requirements.txt
# copy .env.example → .env, set EPRL_JWT_SECRET (openssl rand -hex 32)

# Bootstrap master data + a super_admin (Phase 1+)
python seed.py

# Run tests
pytest -q

# Start dev server
uvicorn eparole:app --host 0.0.0.0 --port 8000 --reload

# ── Frontends (two Vite apps, run each in its own terminal) ──
cd frontend-applicant && npm install && npm run dev   # port 5173
cd frontend-staff     && npm install && npm run dev   # port 5174
```

**Prerequisites**: MySQL 8+, Python 3.10+, Node.js 18+.

---

## Stack

**Backend**
- FastAPI 0.115+, async endpoints
- SQLAlchemy 2.0 with asyncmy async MySQL driver
- Pydantic v2 + pydantic-settings
- JWT (HS256) via python-jose
- passlib[bcrypt] + `bcrypt>=4.0.1,<4.1` pinned from day one
- pytest + httpx.AsyncClient for tests

**Frontends** (two independent Vite apps)
- React 19, TypeScript strict
- Vite for build/dev
- Tailwind CSS
- Zustand for auth state
- React Router 7
- Sonner for toasts
- Lucide React icons

**Infra**
- MySQL 8
- Nginx (SSL + static + `/api/*` proxy)
- Gunicorn + Uvicorn workers
- systemd

---

## Naming conventions

- Backend files: snake_case (`routes_auth.py`, `esign.py`)
- Frontend pages: PascalCase (`LoginPage.tsx`)
- API routes: kebab-case (`/api/v1/apply/prisoners/lookup`)
- DB tables: snake_case plural (`applications`, `application_events`)
- Env vars: `EPRL_` prefix + SCREAMING_SNAKE
- Roles (in DB + code): snake_case (`chief_superintendent`, `commissioner_sp`)
- Deployment paths on Ubuntu: `/opt/eparole/` runtime, `/opt/eparole-src/` git checkout

---

## Architecture rules

**Two portals, one backend, one DB.**
- Applicant portal: public internet.
- Staff portal: KSWAN internal.
- JWT carries a `portal` claim; middleware rejects cross-portal use.

**Role-based access**
- 13 staff roles + `applicant` + `super_admin`. Full list in SPEC.md.
- Every route declares required role via `require_role(...)`.

**Append-only audit log**
- `application_events` table. Never `UPDATE` or `DELETE` — all
  "changes" become new event rows.

**Facades (Phase 0 + 1.5)**
- `services/esign.py` — `ESignProvider` protocol; MVP is
  `StubESignProvider`. Real providers land in Phase 12.
- `services/identity.py` — `IdentityVerifier` protocol; MVP is
  `StubIdentityVerifier`.
- `services/prisoner_registry.py` — `PrisonerRegistry` protocol;
  MVP is `StubPrisonerRegistry` backed by
  `services/_prisoner_seed_data.py`. Prisoners live in the
  upstream ePrisons system — eParole reads them through this
  facade, does NOT own the master. Real integration in Phase 12.

**PS-style scoping**
- Prison staff: own `prison_id` only.
- Police staff (SHO): own `ps_id` only. COP/SP: own district.
- HQ + DG: state-wide.
- Applicant: own `applicant_id` only.

---

## Environment variables

- Env file: `backend/.env`
- Prefix: `EPRL_`
- NEVER commit `.env`

| Variable | Purpose | Default |
|---|---|---|
| `EPRL_DB_HOST` | MySQL host | `localhost` |
| `EPRL_DB_PORT` | MySQL port | `3306` |
| `EPRL_DB_USER` | MySQL user | `root` |
| `EPRL_DB_PASSWORD` | MySQL password | (empty) |
| `EPRL_DB_NAME` | MySQL database | `eparole` |
| `EPRL_JWT_SECRET` | JWT signing secret — backend refuses to start if missing/default/<32 chars | **REQUIRED** (`openssl rand -hex 32`) |
| `EPRL_JWT_ALGORITHM` | JWT algorithm | `HS256` |
| `EPRL_STAFF_JWT_EXPIRE_MINUTES` | Staff token expiry | `480` (8h) |
| `EPRL_APPLICANT_JWT_EXPIRE_MINUTES` | Applicant token expiry | `120` (2h) |
| `EPRL_CORS_ORIGINS` | Allowed CORS origins | dev defaults |
| `EPRL_DISABLE_DOCS` | Hide /docs + /openapi.json | `false` (set true on prod) |
| `EPRL_ESIGN_PROVIDER` | eSign facade backend | `stub` |
| `EPRL_IDENTITY_VERIFIER` | Identity facade backend | `stub` |
| `EPRL_PRISONER_REGISTRY_PROVIDER` | Prisoner registry facade backend | `stub` |

---

## Git workflow

- Commit prefix: `eParole: <description>`
- Never commit `.env`, `__pycache__/`, `node_modules/`, `frontend-*/dist/`
- Never commit real prisoner data, applications, or signed PDFs
- Repo name on GitHub: `eParole` (matches folder name)

---

## Things Claude often gets wrong on this project

- Do NOT integrate real Aadhaar eSign / UIDAI / DSC / ePrisons API in Phase 0–11. Facade only. Real integration = Phase 12.
- Do NOT model prisoner personal / case / remission / punishment / sentence data as eParole tables. That data lives in ePrisons; go through `services/prisoner_registry.py`.
- Do NOT use raw SQL — SQLAlchemy ORM only.
- Do NOT use sync DB sessions — all DB access is async (`AsyncSession`).
- Do NOT `UPDATE` or `DELETE` on `application_events`. Append-only.
- Do NOT forget the `portal` JWT claim check on every staff route.
- Do NOT expose `application_id` guessable resources without an `applicant_id` filter for applicant-portal routes.
- Do NOT drift bcrypt past 4.0.x — pinned `<4.1` from day one.
- Do NOT default `EPRL_JWT_SECRET`. Backend fails loud from day one.
- Do NOT add cross-portal endpoints (mixing applicant + staff auth). Split into `/apply/*` and `/staff/*`.
- Do NOT create new models without adding them to `models/__init__.py`.
- Do NOT create new routes without mounting in `eparole.py`.
- Do NOT create new frontends outside `frontend-applicant/` and `frontend-staff/`.
- Do NOT push to GitHub without local pytest passing + boot verified.
