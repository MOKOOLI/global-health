"""Tiny client for the Global Health Atlas API (needs `requests` or falls back to urllib).

    from ghatlas import Atlas
    a = Atlas("https://your-host", api_key=None)
    a.ask("breast cancer incidence in the UK in 2020")
    df = a.indicator_df("who_tb_incidence")      # pandas optional
"""
from __future__ import annotations

import csv
import io
import json
import urllib.parse
import urllib.request


class Atlas:
    def __init__(self, base: str = "http://localhost:8000", api_key: str | None = None, timeout: int = 60):
        self.base, self.key, self.timeout = base.rstrip("/"), api_key, timeout

    def _get(self, path: str, **params) -> bytes:
        qs = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        req = urllib.request.Request(f"{self.base}{path}{'?' + qs if qs else ''}")
        if self.key:
            req.add_header("X-API-Key", self.key)
        with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310
            return r.read()

    def json(self, path: str, **params):
        return json.loads(self._get(path, **params))

    def ask(self, q: str, lang: str | None = None) -> dict:
        return self.json("/api/ask", q=q, lang=lang)

    def indicator_rows(self, code: str) -> list[dict]:
        text = self._get(f"/api/export/indicator/{code}.csv").decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(text)))

    def indicator_df(self, code: str):
        import pandas as pd  # optional dependency

        return pd.DataFrame(self.indicator_rows(code))

    def cite(self, kind: str, key: str) -> dict:
        return self.json("/api/cite", kind=kind, key=key)

    def signals(self, min_level: str = "watch", lang: str = "en") -> dict:
        return self.json("/api/feeds/signals.json", min_level=min_level, lang=lang)

    def surveillance_status(self, disease: str, lang: str = "en", as_of: str | None = None) -> dict:
        return self.json(f"/api/surveillance/{disease}/status", lang=lang, as_of=as_of)

    def source_profiles(self, disease: str) -> dict:
        return self.json(f"/api/surveillance/{disease}/sources")

    def source_observatory(self, disease: str, limit: int = 20) -> dict:
        return self.json(f"/api/surveillance/{disease}/sources/observatory", limit=limit)

    def source_alerts(self, disease: str) -> dict:
        return self.json(f"/api/surveillance/{disease}/sources/alerts")

    def age_standardise(self, groups: list[dict], standard: str = "segi", per: int = 100000) -> dict:
        req = urllib.request.Request(f"{self.base}/api/tools/age-standardise", method="POST",
                                     data=json.dumps(dict(groups=groups, standard=standard, per=per)).encode(),
                                     headers={"Content-Type": "application/json", **({"X-API-Key": self.key} if self.key else {})})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310
            return json.loads(r.read())

    def _post_json(self, path: str, payload: dict) -> dict:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.key:
            headers["X-API-Key"] = self.key
        req = urllib.request.Request(
            f"{self.base}{path}", method="POST",
            data=json.dumps(payload).encode("utf-8"), headers=headers,
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as response:  # noqa: S310
            return json.loads(response.read())

    def data_freshness(self) -> dict:
        """Return source-level ingestion recency, excluding synthetic observations."""
        return self.json("/api/data-freshness")

    def data_quality(self, limit: int = 50000) -> dict:
        """Return non-destructive data quality screening results."""
        if not 1000 <= limit <= 100000:
            raise ValueError("limit must be between 1000 and 100000")
        return self.json(f"/api/data-quality?limit={limit}")

    def developer_usage(self) -> dict:
        """Return the rolling usage summary for this API key (key required)."""
        if not self.key:
            raise ValueError("developer_usage requires an API key")
        return self.json("/api/developer/usage")

    def apply_for_research_access(
        self, *, name: str, email: str, institution: str,
        research_area: str, purpose: str, expected_volume: str = "unknown",
    ) -> dict:
        """Submit a research access application; this does not issue an API key."""
        return self._post_json("/api/developer/access-requests", {
            "name": name, "email": email, "institution": institution,
            "research_area": research_area, "purpose": purpose,
            "expected_volume": expected_volume,
        })

    def concordance_candidates(self, country: str | None = None, limit: int = 10000) -> dict:
        """Discover possible cross-source alignments; results require curator review."""
        if not 100 <= limit <= 20000:
            raise ValueError("limit must be between 100 and 20000")
        return self.json("/api/concordance/candidates", country=country, limit=limit)
