"""Privacy-safe, process-local API request metering.

This is operational telemetry, not billing evidence. It stores no IP addresses,
API keys, owners, query strings, request bodies, or raw URL paths. Counters are
bounded, expire after the retention window, and disappear on process restart.
Use a shared durable store only after an explicit infrastructure and privacy review.
"""
from __future__ import annotations

from collections import defaultdict
from threading import Lock
import time
from typing import Callable


class UsageMeter:
    def __init__(
        self,
        retention_minutes: int = 60,
        max_routes: int = 100,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if retention_minutes < 1:
            raise ValueError("retention_minutes must be positive")
        if max_routes < 1:
            raise ValueError("max_routes must be positive")
        self.retention_minutes = retention_minutes
        self.max_routes = max_routes
        self._clock = clock or time.time
        self._lock = Lock()
        self._buckets: dict[int, dict[tuple[str, str, str, int], int]] = {}
        self._route_labels: set[str] = set()

    def record(self, tier: str, method: str, route: str, status_code: int) -> None:
        minute = int(self._clock() // 60)
        safe_tier = tier if tier in {"anonymous", "free", "academic", "pro", "invalid_key"} else "other"
        safe_method = method.upper() if method.upper() in {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"} else "OTHER"
        safe_route = route[:120] if route.startswith("/api/") else "unmatched"
        with self._lock:
            if safe_route not in self._route_labels and len(self._route_labels) >= self.max_routes:
                safe_route = "other"
            self._route_labels.add(safe_route)
            bucket = self._buckets.setdefault(minute, defaultdict(int))
            bucket[(safe_tier, safe_method, safe_route, int(status_code))] += 1
            cutoff = minute - self.retention_minutes + 1
            for old_minute in tuple(self._buckets):
                if old_minute < cutoff:
                    del self._buckets[old_minute]

    def snapshot(self) -> dict:
        now_minute = int(self._clock() // 60)
        cutoff = now_minute - self.retention_minutes + 1
        by_tier: dict[str, dict[str, int]] = defaultdict(lambda: {
            "requests": 0, "success": 0, "client_errors": 0,
            "server_errors": 0, "rate_limited": 0,
        })
        by_route: dict[str, int] = defaultdict(int)
        total = 0
        with self._lock:
            for minute, bucket in self._buckets.items():
                if minute < cutoff:
                    continue
                for (tier, _method, route, status), count in bucket.items():
                    total += count
                    item = by_tier[tier]
                    item["requests"] += count
                    if 200 <= status < 400:
                        item["success"] += count
                    elif 400 <= status < 500:
                        item["client_errors"] += count
                    elif status >= 500:
                        item["server_errors"] += count
                    if status == 429:
                        item["rate_limited"] += count
                    by_route[route] += count
        return {
            "schema_version": 1,
            "billing_evidence": False,
            "storage": "process_memory_only",
            "retention_minutes": self.retention_minutes,
            "total_requests": total,
            "by_tier": {key: dict(value) for key, value in sorted(by_tier.items())},
            "by_route_template": dict(sorted(by_route.items())),
        }

    def clear(self) -> None:
        with self._lock:
            self._buckets.clear()
            self._route_labels.clear()
