"""Research API access application and operator review endpoints."""
from __future__ import annotations

import hmac
import re
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import ApiAccessRequest

router = APIRouter(prefix="/api/developer", tags=["developer-access"])


class AccessApplication(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=6, max_length=254)
    institution: str = Field(min_length=2, max_length=180)
    research_area: str = Field(min_length=2, max_length=120)
    purpose: str = Field(min_length=30, max_length=3000)
    expected_volume: str = Field(default="unknown", pattern="^(low|moderate|high|unknown)$")
    website: str = Field(default="", max_length=200)  # honeypot; must remain empty

    @field_validator("name", "institution", "research_area", "purpose")
    @classmethod
    def trim_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value


class ReviewDecision(BaseModel):
    status: str = Field(pattern="^(approved|rejected|pending)$")
    admin_note: str | None = Field(default=None, max_length=500)


def _require_admin(value: str | None) -> None:
    configured = settings.api_access_admin_key
    if not configured:
        raise HTTPException(503, "Research access review is disabled until API_ACCESS_ADMIN_KEY is configured.")
    if not value or not hmac.compare_digest(value, configured):
        raise HTTPException(403, "Invalid research access administrator key.")


@router.post("/access-requests", status_code=201)
def submit_access_request(payload: AccessApplication, db: Session = Depends(get_db)):
    """Submit a research access request. Approval and key issuance remain manual."""
    if payload.website:
        # Return a neutral response to bots that fill the hidden field.
        return {"status": "received", "message": "Your request has been received."}
    duplicate = db.scalar(
        select(ApiAccessRequest).where(
            ApiAccessRequest.email == payload.email,
            ApiAccessRequest.status.in_(("pending", "approved")),
        )
    )
    if duplicate:
        raise HTTPException(409, "An active application already exists for this email address.")
    row = ApiAccessRequest(
        name=payload.name, email=payload.email, institution=payload.institution,
        research_area=payload.research_area, purpose=payload.purpose,
        expected_volume=payload.expected_volume, status="pending",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, "message": "Application received for manual review."}


@router.get("/access-requests")
def list_access_requests(
    status: str = "pending",
    db: Session = Depends(get_db),
    admin_key: str | None = Header(default=None, alias="X-API-Access-Admin-Key"),
):
    """Operator-only application queue; never exposed through the public portal."""
    _require_admin(admin_key)
    if status not in ("pending", "approved", "rejected", "all"):
        raise HTTPException(422, "status must be pending, approved, rejected or all")
    query = select(ApiAccessRequest)
    if status != "all":
        query = query.where(ApiAccessRequest.status == status)
    rows = db.scalars(query.order_by(ApiAccessRequest.created_at.desc()).limit(200)).all()
    return {"items": [{
        "id": row.id, "name": row.name, "email": row.email,
        "institution": row.institution, "research_area": row.research_area,
        "purpose": row.purpose, "expected_volume": row.expected_volume,
        "status": row.status, "admin_note": row.admin_note,
        "created_at": row.created_at.isoformat(),
        "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
    } for row in rows]}


@router.patch("/access-requests/{request_id}")
def review_access_request(
    request_id: int,
    payload: ReviewDecision,
    db: Session = Depends(get_db),
    admin_key: str | None = Header(default=None, alias="X-API-Access-Admin-Key"),
):
    """Record an auditable decision; this endpoint does not issue or reveal API keys."""
    _require_admin(admin_key)
    row = db.get(ApiAccessRequest, request_id)
    if row is None:
        raise HTTPException(404, "Application not found.")
    row.status = payload.status
    row.admin_note = payload.admin_note.strip() if payload.admin_note else None
    row.reviewed_at = datetime.utcnow()
    db.commit()
    return {"id": row.id, "status": row.status, "reviewed_at": row.reviewed_at.isoformat()}
