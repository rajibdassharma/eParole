"""FastAPI app entry.

Run locally:   uvicorn eparole:app --host 0.0.0.0 --port 8000 --reload
Run on prod:   gunicorn eparole:app -k uvicorn.workers.UvicornWorker -w 4 -b 127.0.0.1:8000
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from api.routes_applicant import router as applicant_router
from api.routes_auth import router as auth_router
from api.routes_health import router as health_router
from api.routes_public import router as public_router
from config import settings

logger = logging.getLogger(__name__)


# ── Security Headers Middleware ──────────────────────────────────


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


# ── App setup ────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("eParole backend starting (esign=%s, identity=%s)",
                settings.ESIGN_PROVIDER, settings.IDENTITY_VERIFIER)
    yield
    logger.info("eParole backend shutting down.")


docs_url = None if settings.DISABLE_DOCS else "/docs"
openapi_url = None if settings.DISABLE_DOCS else "/openapi.json"

app = FastAPI(
    title="eParole",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=docs_url,
    openapi_url=openapi_url,
)

app.add_middleware(SecurityHeadersMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(public_router)
app.include_router(applicant_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("eparole:app", host="0.0.0.0", port=8000, reload=True)
