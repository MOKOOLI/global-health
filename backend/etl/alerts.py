"""Live outbreak alerts from WHO Disease Outbreak News and CDC Health Alert Network."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Country, Disease, OutbreakAlert
from etl.common import Run, http_get_json

DON_API = "https://www.who.int/api/news/diseaseoutbreaknews"
DON_BASE = "https://www.who.int/emergencies/disease-outbreak-news/item"
CDC_HAN_INDEX = "https://www.cdc.gov/han/site.html"
CDC_HAN_NOTICE_RE = re.compile(r"/han/php/notices/(?:han|cdchan)\d{5}\.html", re.I)
CDC_DATE_RE = re.compile(r"\b([A-Z][a-z]+ \d{1,2}, \d{4})\b")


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
            try:
                return datetime.strptime(s.strip(), "%B %d, %Y")
            except ValueError:
                return None


class _HANHTMLParser(HTMLParser):
    """Small stdlib parser for CDC's stable public site-index and notice markup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.ordered: list[tuple[str, str]] = []
        self.all_text: list[str] = []
        self._tag: str | None = None
        self._buffer: list[str] = []
        self._href: str | None = None
        self._anchor: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = dict(attrs)
        if tag == "a":
            self._href = attrs_dict.get("href")
            self._anchor = []
        if tag in {"title", "h1", "h2", "p"}:
            self._tag = tag
            self._buffer = []

    def handle_data(self, data: str) -> None:
        self.all_text.append(data)
        if self._tag:
            self._buffer.append(data)
        if self._href is not None:
            self._anchor.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            if self._anchor and self._href:
                self.links.append(self._href)
            self._href = None
            self._anchor = []
        if self._tag == tag:
            value = " ".join(" ".join(self._buffer).split())
            if value:
                self.ordered.append((tag, value))
            self._tag = None
            self._buffer = []


def _extract_han_links(html: str, base_url: str = CDC_HAN_INDEX) -> list[str]:
    parser = _HANHTMLParser()
    parser.feed(html)
    links: list[str] = []
    for href in parser.links:
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        if parsed.hostname not in {"cdc.gov", "www.cdc.gov"}:
            continue
        if CDC_HAN_NOTICE_RE.search(parsed.path) and absolute not in links:
            links.append(absolute)
    return links


def _parse_han_notice(html: str) -> tuple[str | None, datetime | None, str | None]:
    parser = _HANHTMLParser()
    parser.feed(html)
    title = next((value for tag, value in parser.ordered if tag == "h1"), None)
    if not title:
        title = next((value for tag, value in parser.ordered if tag == "title"), None)
        if title:
            title = re.sub(r"\s*\|\s*HAN\s*\|\s*CDC\s*$", "", title, flags=re.I)
    summary = None
    for i, (tag, value) in enumerate(parser.ordered):
        if tag == "h2" and value.casefold() == "summary":
            summary = next((v for t, v in parser.ordered[i + 1:] if t == "p"), None)
            break
    date_match = CDC_DATE_RE.search(" ".join(parser.all_text))
    published = _parse_dt(date_match.group(1)) if date_match else None
    return title, published, summary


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
    """Import CDC's current HAN archive notices, not the stale generic HAN RSS metadata feed."""
    headers = {"User-Agent": "GlobalHealthAtlas/1.0 (+https://global-health-nu.vercel.app)", "Accept": "text/html"}
    index_response = httpx.get(CDC_HAN_INDEX, timeout=30.0, follow_redirects=True, headers=headers)
    index_response.raise_for_status()
    notice_urls = _extract_han_links(index_response.text)[:limit]
    if not notice_urls:
        raise RuntimeError("CDC HAN site index returned no official notice links")

    known = set(db.scalars(select(OutbreakAlert.url)))
    added = 0
    fetched = 0
    with Run(db, "cdc_han") as run:
        with httpx.Client(timeout=30.0, follow_redirects=True, headers=headers) as client:
            for url in notice_urls:
                if url in known:
                    continue
                response = client.get(url)
                response.raise_for_status()
                title, published, summary = _parse_han_notice(response.text)
                if not title:
                    raise RuntimeError(f"CDC HAN notice page has no title: {url}")
                db.add(
                    OutbreakAlert(
                        title=title[:400],
                        url=url[:500],
                        source="CDC HAN",
                        published_at=published,
                        summary=(summary or "")[:1500] or None,
                    )
                )
                known.add(url)
                added += 1
                fetched += 1
        run.rows = added
    return {"added": added, "notice_links_seen": len(notice_urls), "new_pages_fetched": fetched}
