"""Unit tests for pub_api_client.datapan.client."""

from __future__ import annotations

import asyncio
import json
import pathlib
import tempfile

import httpx
import pytest

from pub_api_client.core.errors import RateLimitError, SourceRightsBlockedError, SpecBrokenError
from pub_api_client.datapan.client import AsyncDatapanClient, DatapanClient, ExecutionProvenance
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


def test_datapan_client_does_not_force_result_type_and_respects_format_params() -> None:
    seen_params: list[dict[str, str]] = []

    def api_handler(request: httpx.Request) -> httpx.Response:
        seen_params.append(dict(request.url.params))
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "00", "resultMsg": "OK"},
                    "body": {"items": {"item": [{"ok": True}]}, "totalCount": 1},
                }
            },
        )

    with tempfile.TemporaryDirectory() as tmp:
        resolver = _make_local_resolver(pathlib.Path(tmp))
        api_http = httpx.Client(transport=httpx.MockTransport(api_handler))

        # Default result_type=None should not inject resultType.
        default_client = DatapanClient(
            "secret-k",
            resolver=resolver,
            health_gate=_health_gate("operational"),
            http_client=api_http,
        )
        default_client.call("15084084", {"base_date": "20261215"})
        default_client.call("15084084", {"base_date": "20261215", "dataType": "JSON"})

        # Explicit result_type="json" injects resultType only when no format param exists.
        typed_client = DatapanClient(
            "secret-k",
            resolver=resolver,
            health_gate=_health_gate("operational"),
            result_type="json",
            http_client=api_http,
        )
        typed_client.call("15084084", {"base_date": "20261215"})
        typed_client.call("15084084", {"base_date": "20261215", "dataType": "JSON"})

        assert "resultType" not in seen_params[0]
        assert seen_params[1]["dataType"] == "JSON"
        assert "resultType" not in seen_params[1]
        assert seen_params[2]["resultType"] == "json"
        assert seen_params[3]["dataType"] == "JSON"
        assert "resultType" not in seen_params[3]


def test_datapan_provenance_and_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    def api_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "00", "resultMsg": "OK"},
                    "body": {"items": {"item": [{"v": 1}, {"v": 2}]}, "totalCount": 2},
                }
            },
        )

    monkeypatch.delenv("DATA_GO_KR_SERVICE_KEY", raising=False)
    with pytest.raises(ValueError, match="DATA_GO_KR_SERVICE_KEY"):
        DatapanClient.from_env()

    monkeypatch.setenv("DATA_GO_KR_SERVICE_KEY", "super-secret-env-key")
    with tempfile.TemporaryDirectory() as tmp:
        resolver = _make_local_resolver(pathlib.Path(tmp))
        with DatapanClient.from_env(
            resolver=resolver,
            health_gate=_health_gate("operational"),
            http_client=httpx.Client(transport=httpx.MockTransport(api_handler)),
        ) as client:
            result = client.call("15084084", {"base_date": "20261215"})

        prov = result.provenance
        assert isinstance(prov, ExecutionProvenance)
        as_dict = prov.to_dict()
        assert as_dict["dataset_id"] == "15084084"
        assert as_dict["operation_id"] == "op_v2"
        assert as_dict["health_status"] == "operational"
        assert as_dict["item_count"] == 2
        assert "super-secret-env-key" not in json.dumps(as_dict)
        md = prov.to_markdown()
        assert "15084084" in md
        assert "`item_count` | `2`" in md
        assert "super-secret-env-key" not in md


def test_async_datapan_client_call_pagination_and_errors() -> None:
    def page_handler(request: httpx.Request) -> httpx.Response:
        page_no = int(request.url.params.get("pageNo", "1"))
        return httpx.Response(
            200,
            json={
                "response": {
                    "header": {"resultCode": "00", "resultMsg": "OK"},
                    "body": {
                        "items": {"item": [{"page": page_no}]},
                        "totalCount": 2,
                        "pageNo": page_no,
                        "numOfRows": 1,
                    },
                }
            },
        )

    def rate_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, text="Too Many Requests")

    async def run() -> None:
        with tempfile.TemporaryDirectory() as tmp:
            resolver = _make_local_resolver(pathlib.Path(tmp))

            async with AsyncDatapanClient(
                "async-secret",
                resolver=resolver,
                health_gate=_health_gate("operational"),
                http_client=httpx.AsyncClient(
                    transport=httpx.MockTransport(page_handler),
                    follow_redirects=False,
                ),
            ) as client:
                one = await client.call("15084084", {"dataType": "JSON"})
                assert one.response.items == [{"page": 1}]
                assert one.provenance.dataset_id == "15084084"

                items = await client.call_items("15084084", {"dataType": "JSON"})
                assert items == [{"page": 1}]

                all_rows = await client.call_all("15084084", num_of_rows=1)
                assert all_rows == [{"page": 1}, {"page": 2}]

            async with AsyncDatapanClient(
                "async-secret",
                resolver=resolver,
                health_gate=_health_gate("operational"),
                http_client=httpx.AsyncClient(
                    transport=httpx.MockTransport(rate_handler),
                    follow_redirects=False,
                ),
            ) as rate_client:
                with pytest.raises(RateLimitError):
                    await rate_client.call("15084084")

            async with AsyncDatapanClient(
                "async-secret",
                resolver=resolver,
                health_gate=_health_gate("spec_broken"),
                http_client=httpx.AsyncClient(
                    transport=httpx.MockTransport(page_handler),
                    follow_redirects=False,
                ),
            ) as broken_client:
                with pytest.raises(SpecBrokenError):
                    await broken_client.call("15084084")

    asyncio.run(run())
