"""Pre-flight Datapan Health liveness gate."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any, Literal

import httpx

from pub_api_client.core.errors import HealthDegradedError, SpecBrokenError


DEFAULT_LIVENESS_URL = "https://status.statpan.com/datapan/v1/liveness"
USER_AGENT = "pub-api-client-health-gate/1.0"
HealthPolicy = Literal["fail_on_spec_broken", "fail_on_degraded", "warn_only", "off"]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class HealthStatus:
    """Cached liveness observation for a monitored dataset."""

    dataset_id: str
    status: str
    reason: str
    http_status: int | None
    uptime_pct: float | None
    avg_latency_ms: int | None
    last_checked_at: str | None
    registry_snapshot_date: str | None
    prober_version: str | None
    monitored: bool

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable representation of this health observation."""
        return asdict(self)


class HealthGate:
    """Consults `status.statpan.com/datapan/v1/liveness` with TTL caching before API calls."""

    def __init__(
        self,
        *,
        liveness_url: str = DEFAULT_LIVENESS_URL,
        ttl_seconds: float = 300.0,
        timeout: float = 5.0,
        fail_closed_on_gate_error: bool = False,
        http_client: httpx.Client | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.liveness_url = liveness_url
        self.ttl_seconds = ttl_seconds
        self.timeout = timeout
        self.fail_closed_on_gate_error = fail_closed_on_gate_error
        self._http_client = http_client
        self._clock = clock or time.monotonic

        self._cached_at: float | None = None
        self._cached_snapshot_date: str | None = None
        self._cached_prober_version: str | None = None
        self._cached_entries: dict[str, dict[str, Any]] | None = None

    def check(
        self,
        dataset_id: str,
        *,
        policy: HealthPolicy = "fail_on_spec_broken",
    ) -> HealthStatus:
        """Check dataset health according to `policy`."""
        ds_id = str(dataset_id).strip()
        if policy == "off":
            return HealthStatus(
                dataset_id=ds_id,
                status="skipped",
                reason="health_gate_off",
                http_status=None,
                uptime_pct=None,
                avg_latency_ms=None,
                last_checked_at=None,
                registry_snapshot_date=None,
                prober_version=None,
                monitored=False,
            )

        try:
            entries, snap_date, prober_ver = self._load_liveness()
        except Exception as exc:  # noqa: BLE001
            if self.fail_closed_on_gate_error:
                raise HealthDegradedError(
                    ds_id, "gate_unavailable", f"Failed to reach {self.liveness_url}: {exc}"
                ) from exc
            logger.warning("Datapan health gate unreachable (%s); proceeding unverified", exc)
            return HealthStatus(
                dataset_id=ds_id,
                status="gate_unavailable",
                reason=str(exc),
                http_status=None,
                uptime_pct=None,
                avg_latency_ms=None,
                last_checked_at=None,
                registry_snapshot_date=None,
                prober_version=None,
                monitored=False,
            )

        entry = entries.get(ds_id)
        if entry is None:
            return HealthStatus(
                dataset_id=ds_id,
                status="unmonitored",
                reason="not_in_liveness_catalog",
                http_status=None,
                uptime_pct=None,
                avg_latency_ms=None,
                last_checked_at=None,
                registry_snapshot_date=snap_date,
                prober_version=prober_ver,
                monitored=False,
            )

        status = str(entry.get("status") or "unknown")
        reason = str(entry.get("reason") or "")
        health = HealthStatus(
            dataset_id=ds_id,
            status=status,
            reason=reason,
            http_status=entry.get("http_status"),
            uptime_pct=entry.get("uptime_pct"),
            avg_latency_ms=entry.get("avg_latency_ms"),
            last_checked_at=entry.get("last_checked_at"),
            registry_snapshot_date=snap_date,
            prober_version=prober_ver,
            monitored=True,
        )

        if status == "spec_broken":
            if policy in ("fail_on_spec_broken", "fail_on_degraded"):
                raise SpecBrokenError(ds_id, reason or "spec_broken", entry)
            logger.warning("Dataset %s is spec_broken (%s)", ds_id, reason)
        elif status in ("degraded", "outage"):
            if policy == "fail_on_degraded":
                raise HealthDegradedError(ds_id, status, reason or status, entry)
            logger.warning("Dataset %s is %s (%s)", ds_id, status, reason)

        return health

    def _load_liveness(self) -> tuple[dict[str, dict[str, Any]], str | None, str | None]:
        now = self._clock()
        if (
            self._cached_entries is not None
            and self._cached_at is not None
            and (now - self._cached_at) < self.ttl_seconds
        ):
            return (
                self._cached_entries,
                self._cached_snapshot_date,
                self._cached_prober_version,
            )

        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if self._http_client is not None:
            resp = self._http_client.get(self.liveness_url, headers=headers)
        else:
            with httpx.Client(timeout=self.timeout, follow_redirects=False) as client:
                resp = client.get(self.liveness_url, headers=headers)
        resp.raise_for_status()
        payload = resp.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("entries"), list):
            raise ValueError("Invalid liveness payload shape")

        by_id: dict[str, dict[str, Any]] = {}
        for row in payload["entries"]:
            if isinstance(row, dict) and row.get("dataset_id"):
                by_id[str(row["dataset_id"])] = row

        self._cached_entries = by_id
        self._cached_snapshot_date = payload.get("registry_snapshot_date")
        self._cached_prober_version = payload.get("prober_version")
        self._cached_at = now
        return by_id, self._cached_snapshot_date, self._cached_prober_version
