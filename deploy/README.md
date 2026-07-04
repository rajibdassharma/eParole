# Deploy — eParole

Operator quick reference. Fresh install below; day-to-day is `update.sh`.

## Layout

```
/opt/eparole-src/    # git checkout
/opt/eparole/        # runtime
  backend/           # synced from src by update.sh
  frontend-applicant/dist/
  frontend-staff/dist/
  backups/
  uploads/
  uploads/signed/
```

## First-time install (once per server)

```bash
# 1. System deps (Ubuntu 24.04)
sudo apt update
sudo apt install -y mysql-server python3.12 python3.12-venv nginx nodejs npm openssl curl

# 2. Create the eparole OS user
sudo useradd -r -m -s /bin/bash -d /opt/eparole eparole

# 3. Clone source
sudo mkdir -p /opt/eparole-src
sudo chown eparole:eparole /opt/eparole-src
sudo -u eparole git clone https://github.com/rajibdassharma/eParole.git /opt/eparole-src

# 4. Runtime tree
sudo mkdir -p /opt/eparole/backend /opt/eparole/uploads/signed /opt/eparole/backups
sudo cp -r /opt/eparole-src/backend/* /opt/eparole/backend/
sudo -u eparole python3.12 -m venv /opt/eparole/backend/venv
sudo -u eparole /opt/eparole/backend/venv/bin/pip install -r /opt/eparole/backend/requirements.txt
sudo chown -R eparole:eparole /opt/eparole

# 5. Create the .env — set EPRL_JWT_SECRET or backend refuses to boot
sudo cp /opt/eparole-src/.env.example /opt/eparole/backend/.env
sudo bash /opt/eparole-src/deploy/rotate-jwt-secret.sh   # generates + sets
# ... then edit .env for DB credentials, CORS_ORIGINS, and DISABLE_DOCS=true

# 6. Seed the DB + bootstrap super_admin (Phase 0)
sudo -u eparole bash -c "cd /opt/eparole/backend && venv/bin/python seed.py"
# Capture the credentials CSV from stdout, then delete it.

# 7. Install systemd unit for the backend
sudo cp /opt/eparole-src/deploy/eparole-backend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now eparole-backend

# 8. Install nightly backup
sudo bash /opt/eparole-src/deploy/install-backup.sh

# 9. Nginx
sudo cp /opt/eparole-src/deploy/nginx.conf /etc/nginx/sites-available/eparole
sudo ln -s /etc/nginx/sites-available/eparole /etc/nginx/sites-enabled/eparole
sudo nginx -t
sudo systemctl reload nginx

# 10. SSL certs via Let's Encrypt (or KSP CA)
sudo certbot --nginx -d apply.eparole.karnataka.gov.in -d eparole.ksp.gov.in
```

## Day-to-day: update.sh

Every code change deploys with:

```bash
cd /opt/eparole-src && git pull && sudo bash deploy/update.sh
```

Idempotent, self-verifying (systemctl is-active + /health + /api/v1/features).

## JWT secret rotation

```bash
sudo bash /opt/eparole-src/deploy/rotate-jwt-secret.sh
```

Invalidates all existing sessions. Users re-login on next request.

## Troubleshooting

- Backend won't start with `RuntimeError: EPRL_JWT_SECRET is using the placeholder default` → set `EPRL_JWT_SECRET` in `.env`, restart.
- `RuntimeError: EPRL_JWT_SECRET is too short` → generate 64-char hex via `openssl rand -hex 32`.
- CORS errors on the SPAs → check `EPRL_CORS_ORIGINS` includes the SPA origin.
