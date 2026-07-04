#!/usr/bin/env bash
# ============================================================================
# eParole — INCREMENTAL UPDATE deploy. Idempotent, self-verifying.
#
# What it does:
#   1. git pull on /opt/eparole-src
#   2. Install/upgrade pip deps from backend/requirements.txt
#   3. Pre-deploy MySQL backup via backup-db.sh
#   4. Run migrations (Phase 1+)
#   5. Build both frontends (npm install + npm run build) into
#      /opt/eparole/frontend-applicant/dist + frontend-staff/dist
#   6. Sync backend/ + built dists → /opt/eparole/
#   7. Restart eparole-backend systemd service
#   8. Self-verify: service active, /health responding
#
# Usage on the server:
#   cd /opt/eparole-src && git pull && \
#     sudo bash deploy/update.sh
# ============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE="$(cd "$SCRIPT_DIR/.." && pwd)"
RUNTIME=/opt/eparole
SVC=eparole-backend

echo "================================================================"
echo "  eParole incremental update"
echo "  SOURCE : $SOURCE"
echo "  RUNTIME: $RUNTIME"
echo "================================================================"

# ── 1. Pull latest source ────────────────────────────────────────────
echo
echo "=== 1. git pull on $SOURCE ==="
cd "$SOURCE"
git pull
echo "    HEAD: $(git log -1 --oneline)"

# ── 2. Install / upgrade Python deps ─────────────────────────────────
echo
echo "=== 2. Install pip dependencies ==="
sudo -u eparole bash -c "
    cd $RUNTIME/backend
    venv/bin/pip install --quiet --upgrade -r $SOURCE/backend/requirements.txt
"
echo "    Done."

# ── 3. Pre-deploy DB backup ──────────────────────────────────────────
echo
echo "=== 3. Pre-deploy DB backup ==="
sudo -u eparole bash "$SOURCE/deploy/backup-db.sh"

# ── 4. Run migrations (Phase 1+) ─────────────────────────────────────
echo
echo "=== 4. Run Alembic migrations ==="
if [ -f "$SOURCE/backend/alembic.ini" ]; then
    sudo cp -r "$SOURCE/backend/migrations" "$RUNTIME/backend/"
    sudo chown -R eparole:eparole "$RUNTIME/backend/migrations"
    sudo -u eparole bash -c "
        cd $RUNTIME/backend
        venv/bin/alembic upgrade head
    "
else
    echo "    (no alembic.ini yet — Phase 0; skipping migrations)"
fi

# ── 5. Build the frontends ───────────────────────────────────────────
echo
echo "=== 5. Build applicant frontend ==="
cd "$SOURCE/frontend-applicant"
npm install --silent
npm run build

echo
echo "=== 5b. Build staff frontend ==="
cd "$SOURCE/frontend-staff"
npm install --silent
npm run build

# ── 6. Sync code from source to runtime ──────────────────────────────
echo
echo "=== 6. Sync backend + frontend dists → $RUNTIME ==="
sudo cp -r "$SOURCE/backend" "$RUNTIME/"
sudo mkdir -p "$RUNTIME/frontend-applicant" "$RUNTIME/frontend-staff"
sudo cp -r "$SOURCE/frontend-applicant/dist" "$RUNTIME/frontend-applicant/"
sudo cp -r "$SOURCE/frontend-staff/dist"     "$RUNTIME/frontend-staff/"
sudo chown -R eparole:eparole "$RUNTIME/backend" "$RUNTIME/frontend-applicant" "$RUNTIME/frontend-staff"

# ── 7. Restart backend ───────────────────────────────────────────────
echo
echo "=== 7. Restart backend service ==="
sudo systemctl restart "$SVC"
sleep 2
sudo systemctl is-active "$SVC"

# ── 8. Self-verify ───────────────────────────────────────────────────
echo
echo "=== 8. Self-verify ==="
if curl -sk --max-time 5 https://localhost/health | grep -q '"ok"'; then
    echo "    ✓ /health responding via nginx"
else
    echo "    ✗ /health check failed via nginx — checking backend directly..."
    curl -s --max-time 5 http://127.0.0.1:8000/health || true
    exit 1
fi

if curl -s --max-time 5 http://127.0.0.1:8000/api/v1/features | grep -q '"esign_provider"'; then
    echo "    ✓ /api/v1/features mounted"
else
    echo "    ✗ /api/v1/features not responding"
    exit 1
fi

echo
echo "================================================================"
echo "  ✓ Incremental update complete."
echo "================================================================"
