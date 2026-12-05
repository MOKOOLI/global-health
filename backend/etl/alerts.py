"""Live outbreak alerts from WHO Disease Outbreak News and CDC Health Alert Network."""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Country, Disease, OutbreakAlert
from etl.common import Run, http_get_json

DON_API = "https://www.who.int/api/news/diseaseoutbreaknews"
DON_BASE = "https://www.who.int/emergencies/disease-outbreak-news/item"
CDC_HAN_API = "https://tools.cdc.gov/api/v2/resources/media"


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        try:
            parsed = parsedate_to_datetime(s)
            return parsed.astimezone(timezone.utc).replace(tzinfo=None) if parsed.tzinfo else parsed
        except (TypeError, ValueError, OverflowError):
            return None


def load_alerts(db: Session, top: int = 60) -> dict:
    data = http_get_json(
        DON_API,
        {"sf_culture": "en", "$orderby": "PublicationDateAndTime desc", "$top": top},
    )
    countries = sorted(db.scalars(select(Country)), key=lambda c: -len(c.name_en))
    diseases = sorted(db.scalars(select(Disease)), key=lambda d: -len(d.name_en))
    known = set(db.scalars(select(OutbreakAlert.url)))
    added = 0
    with Run(db, "who_don") as run:
        for item in data.get("value", []):
            title = (item.get("Title") or item.get("OverrideTitle") or "").strip()
            path = item.get("ItemDefaultUrl") or item.get("UrlName") or ""
            if not title or not path:
                continue
            url = DON_BASE + (path if path.startswith("/") else "/" + path)
            if url in known:
                continue
            tl = title.lower()
            country = next((c for c in countries if c.name_en.lower() in tl), None)
            disease = next((d for d in diseases if d.name_en.lower() in tl), None)
            db.add(
                OutbreakAlert(
                    title=title,
                    url=url,
                    source="WHO DON",
                    published_at=_parse_dt(item.get("PublicationDateAndTime")),
                    country_iso3=country.iso3 if country else None,
                    disease_id=disease.id if disease else None,
                    summary=(item.get("Summary") or "")[:1500] or None,
                )
            )
            known.add(url)
            added += 1
        run.rows = added
    return {"added": added}


def load_cdc_han(db: Session, limit: int = 60) -> dict:
    """Import official CDC HAN records via CDC's documented Content Services API."""
    response = httpx.get(
        CDC_HAN_API,
        params={
            "sourceUrlContains": "cdc.gov/han/",
            "max": limit,
            "sort": "-datePublished",
            "fields": "id,name,description,datePublished,sourceUrl,targetUrl,persistentUrl,mediaType",
        },
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": "global-health-atlas/0.1", "Accept": "application/json"},
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("meta", {}).get("status") != 200:
        raise RuntimeError("CDC Content Services API returned an unsuccessful status")
    results = payload.get("results") or []
    known = set(db.scalars(select(OutbreakAlert.url)))
    added = 0
    seen = 0
    with Run(db, "cdc_han") as run:
        for item in results:
            title = (item.get("name") or "").strip()
            url = (item.get("targetUrl") or item.get("sourceUrl") or item.get("persistentUrl") or "").strip()
            # Do not ingest generic CDC content: only official HAN archive records qualify.
            if not title or not url or "/han/" not in url.lower():
                continue
            seen += 1
            if url in known:
                continue
            summary = (item.get("description") or "").strip()
            db.add(
                OutbreakAlert(
                    title=title[:400],
                    url=url[:500],
                    source="CDC HAN",
                    published_at=_parse_dt(item.get("datePublished")),
                    summary=summary[:1500] or None,
                )
            )
            known.add(url)
            added += 1
        run.rows = added
    return {"added": added, "items_seen": len(results), "han_records_seen": seen}
