from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from time import monotonic

from sqlalchemy import case, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from . import apikeys
from .db import SessionLocal, init_db
from .models import ApiKey, ApiUsageDaily, ApiPerformanceDaily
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
from .routes_concordance import router as concordance_router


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




@app.middleware("http")
async def api_performance_metrics(request: Request, call_next):
    """Persist coarse daily latency aggregates without recording query strings, IPs or payloads."""
    if not request.url.path.startswith("/api/") or request.url.path == "/api/metrics/performance" or request.method == "OPTIONS":
        return await call_next(request)
    started = monotonic()
    response = await call_next(request)
    elapsed_ms = round((monotonic() - started) * 1000, 2)
    route_obj = request.scope.get("route")
    route = (getattr(route_obj, "path", None) or "unmatched")[:180]
    method = request.method[:8]
    today = datetime.utcnow().date()
    bucket = "le_100_ms" if elapsed_ms <= 100 else "le_300_ms" if elapsed_ms <= 300 else "le_1000_ms" if elapsed_ms <= 1000 else "gt_1000_ms"
    try:
        with SessionLocal() as db:
            values = {
                "route": route, "method": method, "usage_date": today,
                "request_count": 1,
                "server_error_count": int(response.status_code >= 500),
                "total_latency_ms": elapsed_ms, "max_latency_ms": elapsed_ms,
                "le_100_ms": int(bucket == "le_100_ms"),
                "le_300_ms": int(bucket == "le_300_ms"),
                "le_1000_ms": int(bucket == "le_1000_ms"),
                "gt_1000_ms": int(bucket == "gt_1000_ms"),
            }
            dialect = db.get_bind().dialect.name
            insert_stmt = pg_insert(ApiPerformanceDaily) if dialect == "postgresql" else sqlite_insert(ApiPerformanceDaily)
            table = ApiPerformanceDaily.__table__
            stmt = insert_stmt.values(**values).on_conflict_do_update(
                index_elements=["route", "method", "usage_date"],
                set_={
                    "request_count": table.c.request_count + 1,
                    "server_error_count": table.c.server_error_count + values["server_error_count"],
                    "total_latency_ms": table.c.total_latency_ms + elapsed_ms,
                    "max_latency_ms": case((table.c.max_latency_ms < elapsed_ms, elapsed_ms), else_=table.c.max_latency_ms),
                    bucket: getattr(table.c, bucket) + 1,
                },
            )
            db.execute(stmt)
            db.commit()
    except Exception:  # noqa: BLE001
        import logging
        logging.getLogger(__name__).exception("API performance metric could not be persisted")
    return response


@app.get("/api/metrics/performance")
def api_performance(days: int = 7):
    """Public, aggregated API performance view; route templates only, no user-level telemetry."""
    if days not in (1, 7, 30):
        raise HTTPException(422, "days must be 1, 7, or 30")
    since = datetime.utcnow().date() - timedelta(days=days - 1)
    with SessionLocal() as db:
        rows = list(db.scalars(
            select(ApiPerformanceDaily)
            .where(ApiPerformanceDaily.usage_date >= since)
            .order_by(ApiPerformanceDaily.route, ApiPerformanceDaily.usage_date)
        ))
    grouped = {}
    for row in rows:
        key = (row.method, row.route)
        item = grouped.setdefault(key, {
            "method": row.method, "route": row.route, "requests": 0,
            "server_errors": 0, "total_latency_ms": 0.0, "max_latency_ms": 0.0,
            "le_100_ms": 0, "le_300_ms": 0, "le_1000_ms": 0, "gt_1000_ms": 0,
        })
        item["requests"] += row.request_count
        item["server_errors"] += row.server_error_count
        item["total_latency_ms"] += row.total_latency_ms
        item["max_latency_ms"] = max(item["max_latency_ms"], row.max_latency_ms)
        for field in ("le_100_ms", "le_300_ms", "le_1000_ms", "gt_1000_ms"):
            item[field] += getattr(row, field)
    endpoints = []
    total_requests = total_errors = 0
    total_latency = 0.0
    for item in grouped.values():
        n = item["requests"]
        item["average_latency_ms"] = round(item["total_latency_ms"] / n, 2) if n else 0
        item["error_rate_percent"] = round(100 * item["server_errors"] / n, 2) if n else 0
        target = max(1, int(n * 0.95 + 0.999))
        cumulative = 0
        estimate = ">1000"
        for field, label in (("le_100_ms", "100"), ("le_300_ms", "300"), ("le_1000_ms", "1000")):
            cumulative += item[field]
            if cumulative >= target:
                estimate = label
                break
        item["p95_latency_bucket_ms"] = estimate
        total_latency += item["total_latency_ms"]
        item.pop("total_latency_ms")
        for field in ("le_100_ms", "le_300_ms", "le_1000_ms", "gt_1000_ms"):
            item.pop(field)
        endpoints.append(item)
        total_requests += n
        total_errors += item["server_errors"]
    endpoints.sort(key=lambda x: (x["average_latency_ms"], x["requests"]), reverse=True)
    return {
        "period_days": days,
        "totals": {
            "requests": total_requests,
            "server_errors": total_errors,
            "error_rate_percent": round(100 * total_errors / total_requests, 2) if total_requests else 0,
            "average_latency_ms": round(total_latency / total_requests, 2) if total_requests else 0,
        },
        "endpoints": endpoints[:30],
        "methodology": "Daily aggregates by HTTP route template and method. p95 is a coarse bucket estimate (100/300/1000 ms), not an exact percentile. 5xx responses are counted as server errors. No IP addresses, query strings, request bodies or API keys are stored.",
    }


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
app.include_router(concordance_router)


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
