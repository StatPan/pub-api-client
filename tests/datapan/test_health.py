"""Unit tests for pub_api_client.datapan.health."""

from __future__ import annotations

import httpx
import pytest

from pub_api_client.core.errors import HealthDegradedError, SpecBrokenError
from pub_api_client.datapan.health import HealthGate


def _liveness_payload(*entries: dict) -> dict:
    return {
        "registry_snapshot_date": "2026-12-11T06:22:00Z",
        "prober_version": "liveness-prober/v1.1",
        "entries": list(entries),
    }


def test_health_gate_caches_liveness_and_enforces_policies() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.headers["user-agent"].startswith("pub-api-client-health-gate/")
        return httpx.Response(
            200,
            json=_liveness_payload(
                {
                    "dataset_id": "15084084",
                    "status": "operational",
                    "reason": "AUTH_GATE_OK",
                    "http_status": 401,
                    "uptime_pct": 100.0,
                    "avg_latency_ms": 42,
                    "last_checked_at": "2026-12-15T06:00:00Z",
                },
                {
                    "dataset_id": "15000002",
                    "status": "spec_broken",
                    "reason": "PATH_NOT_FOUND_404",
                    "http_status": 404,
                },
                {
                    "dataset_id": "15000003",
                    "status": "degraded",
                    "reason": "UPSTREAM_503",
                    "http_status": 503,
                },
            ),
        )

    now = [100.0]
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        gate = HealthGate(ttl_seconds=300.0, http_client=client, clock=lambda: now[0])

        ok = gate.check("15084084")
        assert ok.monitored is True
        assert ok.status == "operational"
        assert ok.registry_snapshot_date == "2026-12-11T06:22:00Z"
        assert ok.prober_version == "liveness-prober/v1.1"
        assert ok.to_dict()["status"] == "operational"
        assert ok.to_dict()["dataset_id"] == "15084084"
        assert ok.to_dict()["monitored"] is True
        assert calls == 1

        # Cached across other datasets.
        with pytest.raises(SpecBrokenError, match="PATH_NOT_FOUND_404"):
            gate.check("15000002", policy="fail_on_spec_broken")
        assert calls == 1

        # degraded allowed under fail_on_spec_broken, rejected under fail_on_degraded.
        deg = gate.check("15000003", policy="fail_on_spec_broken")
        assert deg.status == "degraded"
        with pytest.raises(HealthDegradedError):
            gate.check("15000003", policy="fail_on_degraded")

        # warn_only lets even spec_broken pass while reporting its status.
        warned = gate.check("15000002", policy="warn_only")
        assert warned.status == "spec_broken"

        # unmonitored passes cleanly.
        unmon = gate.check("19999999")
        assert unmon.monitored is False
        assert unmon.status == "unmonitored"

        # TTL expired -> re-fetches.
        now[0] = 401.0
        gate.check("15084084")
        assert calls == 2

        # off policy makes zero HTTP calls.
        skipped = gate.check("15000002", policy="off")
        assert skipped.status == "skipped"
        assert calls == 2


def test_health_gate_fail_open_vs_fail_closed_on_network_error() -> None:
    def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timeout", request=request)

    with httpx.Client(transport=httpx.MockTransport(failing_handler)) as client:
        open_gate = HealthGate(fail_closed_on_gate_error=False, http_client=client)
        status = open_gate.check("15084084")
        assert status.status == "gate_unavailable"
        assert status.monitored is False

        closed_gate = HealthGate(fail_closed_on_gate_error=True, http_client=client)
        with pytest.raises(HealthDegradedError, match="gate_unavailable"):
            closed_gate.check("15084084")
