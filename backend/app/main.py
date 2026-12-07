from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from sqlalchemy import select

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from . import apikeys
from .db import SessionLocal, init_db
from .models import ApiKey, ApiUsageDaily
from .routes import router
from .routes_extra import router as extra_router
from .routes_feeds import router as feeds_router
from .routes_tools import router as tools_router
from .routes_viz import router as viz_router
from .routes_pulse import router as pulse_router
from .routes_surv import router as surveillance_router
from .routes_research import router as research_router
from .routes_ops import router as ops_router
from .routes_resilience import router as resilience_router
from .routes_access import router as access_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Global Health Atlas API",
    description="Open epidemiological data for clinicians worldwide. Not a diagnostic tool.",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
    expose_headers=["X-RateLimit-Limit", "X-RateLimit-Remaining", "Retry-After"],
)
limiter = apikeys.make_limiter(settings.redis_url)


def _client_ip(request: Request) -> str:
    if settings.trust_proxy:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    if not request.url.path.startswith("/api/") or request.method == "OPTIONS":
        return await call_next(request)
    key = request.headers.get("x-api-key")
    tier = "anonymous"
    ident = "ip:" + _client_ip(request)
    if key:
        with SessionLocal() as db:
            found = apikeys.lookup_tier(db, key)
        if found is None:
            return JSONResponse({"detail": "Invalid or revoked API key"}, status_code=401)
        tier, ident = found, "key:" + apikeys.hash_key(key)
        request.state.api_key_hash = apikeys.hash_key(key)
        request.state.api_key_tier = tier
    limit = apikeys.TIERS[tier]
    ok, remaining, retry = limiter.check(ident, limit)
    if not ok:
        return JSONResponse({"detail": f"Rate limit exceeded ({limit}/min for tier {tier})"}, status_code=429,
                            headers={"Retry-After": str(retry), "X-RateLimit-Limit": str(limit), "X-RateLimit-Remaining": "0"})
    resp = await call_next(request)
    key_hash = getattr(request.state, "api_key_hash", None)
    if key_hash:
        try:
            with SessionLocal() as db:
                apikeys.record_usage(db, key_hash, resp.status_code)
        except Exception:  # noqa: BLE001
            import logging
            logging.getLogger(__name__).exception("API usage counter could not be persisted")
    resp.headers["X-RateLimit-Limit"] = str(limit)
    resp.headers["X-RateLimit-Remaining"] = str(remaining)
    return resp

@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Apply baseline security headers to API and error responses."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.url.scheme == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response



@app.get("/api/developer/usage")
def developer_usage(request: Request):
    """Return usage for the authenticated API key only; no key can inspect another key."""
    key_hash = getattr(request.state, "api_key_hash", None)
    if not key_hash:
        raise HTTPException(401, "A valid X-API-Key header is required")
    with SessionLocal() as db:
        key = db.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash, ApiKey.revoked.is_(False)))
        if key is None:
            raise HTTPException(401, "API key is invalid or revoked")
        since = datetime.utcnow().date() - timedelta(days=29)
        rows = list(db.scalars(
            select(ApiUsageDaily)
            .where(ApiUsageDaily.key_hash == key_hash, ApiUsageDaily.usage_date >= since)
            .order_by(ApiUsageDaily.usage_date.asc())
        ))
        total_requests = sum(row.request_count for row in rows)
        total_success = sum(row.success_count for row in rows)
        total_errors = sum(row.error_count for row in rows)
        return {
            "key": {
                "prefix": key.prefix,
                "tier": key.tier,
                "created_at": key.created_at.isoformat() if key.created_at else None,
                "last_used_at": key.last_used_at.isoformat() if key.last_used_at else None,
            },
            "rate_limit": {"requests_per_minute": apikeys.TIERS[key.tier]},
            "period_days": 30,
            "totals": {
                "requests": total_requests,
                "successful": total_success,
                "errors": total_errors,
            },
            "daily": [
                {
                    "date": row.usage_date.isoformat(),
                    "requests": row.request_count,
                    "successful": row.success_count,
                    "errors": row.error_count,
                }
                for row in rows
            ],
            "note": "Daily counters include authenticated requests accepted by the rate limiter. The current usage-dashboard request is recorded immediately after this response.",
        }


app.include_router(router)
app.include_router(surveillance_router)
app.include_router(extra_router)
app.include_router(feeds_router)
app.include_router(tools_router)
app.include_router(viz_router)
app.include_router(pulse_router)
app.include_router(research_router)
app.include_router(ops_router)
app.include_router(resilience_router)
app.include_router(access_router)


@app.get("/api/ask")
async def ask(q: str, lang: str | None = None):
    """Natural-language question -> sourced answer (see app/ask.py for the safety rules)."""
    from . import ask as A

    if not q.strip() or len(q) > 300:
        raise HTTPException(422, "q must be 1-300 characters")
    with SessionLocal() as db:
        p = A.parse(db, q)
        if not p.diseases and not p.out_of_scope:
            alt = await A.llm_extract(db, q)
            if alt is not None:
                p = alt
        return A.answer(db, q, lang if lang in ("fa", "en") else None, parsed=p)


@app.get("/api/licenses")
def licenses():
    from .licenses import LICENSES, METHOD

    return dict(sources=LICENSES, method=METHOD, tiers={k: v for k, v in apikeys.TIERS.items()},
                disclaimer="Working register, not legal advice; entries with verified=false have not been checked against the provider's current terms.")
