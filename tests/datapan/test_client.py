"""Unit tests for pub_api_client.datapan.client."""

from __future__ import annotations

import json
import pathlib
import tempfile

import httpx
import pytest

from pub_api_client.core.errors import RateLimitError, SourceRightsBlockedError, SpecBrokenError
from pub_api_client.datapan.client import DatapanClient
from pub_api_client.datapan.health import HealthGate
from pub_api_client.datapan.resolver import DatapanResolver


def _make_local_resolver(root: pathlib.Path, *, policy: str = "byo_local_only") -> DatapanResolver:
    (root / "datasets").mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "datapan.dataset-resolver.v1",
        "dataset_id": "15084084",
        "provider": "data.go.kr",
        "source_registry_sha256": "b" * 64,
        "distribution_policy": policy,
        "rights": {
            "commercial_ok": policy == "hosted_pack_ok",
            "derivative_ok": policy == "hosted_pack_ok",
            "third_party_rights": False,
            "license_code": "kogl_1",
            "observed_at": "2026-12-10T00:00:00Z",
        },
        "operations": [
            {
                "operation_id": "op_v2",
                "operation_name": "단기예보조회",
                "protocol": "REST",
                "method": "GET",
                "endpoint": "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst",
                "auth_parameter_names": ["serviceKey"],
                "approval_parameter_names": ["base_date"],
            }
        ],
    }
    (root / "datasets/15084084.json").write_text(json.dumps(payload), encoding="utf-8")
    return DatapanResolver(resolver_dir=root)


def _health_gate(status: str = "operational") -> HealthGate:
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "registry_snapshot_date": "2026-12-11T06:22:00Z",
                "prober_version": "liveness-prober/v1.1",
                "entries": [
                    {
                        "dataset_id": "15084084",
                        "status": status,
                        "reason": "AUTH_GATE_OK" if status == "operational" else "BROKEN",
                        "last_checked_at": "2026-12-15T06:00:00Z",
                    }
                ],
            },
        )

    return HealthGate(http_client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_datapan_client_resolves_endpoint_checks_health_and_calls() -> None:
    seen: list[httpx.Request] = []

    def api_handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "00", "resultMsg": "NORMAL_SERVICE"},
                    "body": {
                        "items": {"item": [{"category": "TMP", "fcstValue": "5"}]},
                        "totalCount": 1,
                        "pageNo": 1,
                        "numOfRows": 10,
                    },
                }
            },
        )

    with tempfile.TemporaryDirectory() as tmp:
        resolver = _make_local_resolver(pathlib.Path(tmp))
        api_http = httpx.Client(transport=httpx.MockTransport(api_handler), follow_redirects=False)
        client = DatapanClient(
            "abc%2B123%3D%3D",
            resolver=resolver,
            health_gate=_health_gate("operational"),
            http_client=api_http,
        )
        res = client.call("15084084", {"base_date": "20261215"})
        assert res.response.items == [{"category": "TMP", "fcstValue": "5"}]
        assert res.resolved.operation.endpoint.endswith("/getVilageFcst")
        assert res.health is not None and res.health.status == "operational"
        assert len(seen) == 1
        assert seen[0].url.params["serviceKey"] == "abc+123=="


def test_datapan_client_stops_before_call_when_spec_broken_or_zone_b_blocked() -> None:
    called = False

    def api_handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200)

    with tempfile.TemporaryDirectory() as tmp:
        resolver = _make_local_resolver(pathlib.Path(tmp), policy="byo_local_only")
        api_http = httpx.Client(transport=httpx.MockTransport(api_handler))

        broken_client = DatapanClient(
            "key",
            resolver=resolver,
            health_gate=_health_gate("spec_broken"),
            http_client=api_http,
        )
        with pytest.raises(SpecBrokenError):
            broken_client.call("15084084")
        assert called is False

        ok_client = DatapanClient(
            "key",
            resolver=resolver,
            health_gate=_health_gate("operational"),
            http_client=api_http,
        )
        with pytest.raises(SourceRightsBlockedError):
            ok_client.call("15084084", require_zone_b_safe=True)
        assert called is False


def test_datapan_client_maps_429_and_paginates_call_all() -> None:
    def rate_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="Too Many Requests")

    def page_handler(request: httpx.Request) -> httpx.Response:
        page_no = int(request.url.params.get("pageNo", "1"))
        item = {"id": page_no}
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "00", "resultMsg": "OK"},
                    "body": {
                        "items": {"item": [item]},
                        "totalCount": 2,
                        "pageNo": page_no,
                        "numOfRows": 1,
                    },
                }
            },
        )

    with tempfile.TemporaryDirectory() as tmp:
        resolver = _make_local_resolver(pathlib.Path(tmp))
        c429 = DatapanClient(
            "k",
            resolver=resolver,
            health_gate=_health_gate("operational"),
            http_client=httpx.Client(transport=httpx.MockTransport(rate_handler)),
        )
        with pytest.raises(RateLimitError):
            c429.call("15084084")

        cpage = DatapanClient(
            "k",
            resolver=resolver,
            health_gate=_health_gate("operational"),
            http_client=httpx.Client(transport=httpx.MockTransport(page_handler)),
        )
        rows = cpage.call_all("15084084", num_of_rows=1)
        assert rows == [{"id": 1}, {"id": 2}]
