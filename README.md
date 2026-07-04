# eParole

Karnataka State Prisons — digital parole workflow platform.

Three workflow types (Ordinary, Ordinary Extension, Emergency), two
audiences (applicant portal + KSWAN staff portal), one backend, one
DB, one audit chain, one signature model.

See:
- **[SPEC.md](SPEC.md)** — product scope
- **[Architecture.md](Architecture.md)** — system design
- **[PLAN.md](PLAN.md)** — 11-phase roadmap
- **[database.md](database.md)** — schema conventions
- **[CLAUDE.md](CLAUDE.md)** — Claude Code context

## Status

Phase 0 (scaffolding) complete. Facades for eSign + Aadhaar
verification ship in stub mode. Real integration deferred to
Phase 12.

## Local dev

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
cp ../.env.example .env
python -c "import secrets; print(f'EPRL_JWT_SECRET={secrets.token_hex(32)}')" >> .env
python seed.py
uvicorn eparole:app --host 0.0.0.0 --port 8000 --reload

# Applicant SPA (terminal 2)
cd frontend-applicant && npm install && npm run dev   # http://localhost:5173

# Staff SPA (terminal 3)
cd frontend-staff && npm install && npm run dev       # http://localhost:5174

# Tests
cd backend && pytest
```

## Prod deploy

See [deploy/README.md](deploy/README.md).
