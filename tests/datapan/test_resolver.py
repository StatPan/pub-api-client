"""Unit tests for pub_api_client.datapan.resolver."""

from __future__ import annotations

import hashlib
import json
import pathlib
import tempfile

import httpx
import pytest

from pub_api_client.core.errors import SpecNotFoundError
from pub_api_client.datapan.resolver import DatapanResolver


def _sample_resolver_payload(
    dataset_id: str = "15084084",
    *,
    policy: str = "byo_local_only",
    endpoint: str = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst",
) -> dict:
    return {
        "schema_version": "datapan.dataset-resolver.v1",
        "dataset_id": dataset_id,
        "provider": "data.go.kr",
        "source_registry_sha256": "a" * 64,
        "distribution_policy": policy,
        "rights": {
            "commercial_ok": policy == "hosted_pack_ok",
            "derivative_ok": policy == "hosted_pack_ok",
            "third_party_rights": policy != "hosted_pack_ok",
            "license_code": "kogl_1",
            "observed_at": "2026-12-10T00:00:00Z",
        },
        "operations": [
            {
                "operation_id": "op_soap_1",
                "operation_name": "단기예보SOAP",
                "protocol": "SOAP",
                "method": None,
                "endpoint": "https://apis.data.go.kr/1360000/soap",
                "auth_parameter_names": ["serviceKey"],
                "approval_parameter_names": [],
            },
            {
                "operation_id": "op_rest_1",
                "operation_name": "단기예보조회",
                "protocol": "REST",
                "method": "GET",
                "endpoint": endpoint,
                "auth_parameter_names": ["serviceKey"],
                "approval_parameter_names": ["base_date", "base_time"],
            },
        ],
    }


def test_local_resolver_verifies_sha256_and_selects_operations() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "datasets").mkdir()
        raw = json.dumps(_sample_resolver_payload()).encode("utf-8")
        (root / "datasets/15084084.json").write_bytes(raw)
        (root / "index.json").write_text(
            json.dumps(
                {
                    "schema_version": "datapan.dataset-resolver-index.v1",
                    "datasets": {
                        "15084084": {
                            "path": "datasets/15084084.json",
                            "bytes": len(raw),
                            "sha256": hashlib.sha256(raw).hexdigest(),
                        }
                    },
                }
            ),
            encoding="utf-8",
        )

        resolver = DatapanResolver(resolver_dir=root)
        # Default selects first REST op (even though SOAP appears first).
        op = resolver.resolve_operation("15084084")
        assert op.operation.operation_id == "op_rest_1"
        assert op.distribution_policy == "byo_local_only"

        # Match by operation_name or endpoint suffix.
        assert resolver.resolve_operation("15084084", "단기예보SOAP").operation.operation_id == "op_soap_1"
        assert resolver.resolve_operation("15084084", "getVilageFcst").operation.operation_id == "op_rest_1"

        with pytest.raises(SpecNotFoundError):
            resolver.resolve_operation("15084084", "nonexistent_op")


def test_local_resolver_rejects_sha256_tampering() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "datasets").mkdir()
        raw = json.dumps(_sample_resolver_payload()).encode("utf-8")
        (root / "datasets/15084084.json").write_bytes(raw)
        (root / "index.json").write_text(
            json.dumps(
                {
                    "schema_version": "datapan.dataset-resolver-index.v1",
                    "datasets": {
                        "15084084": {
                            "path": "datasets/15084084.json",
                            "sha256": "0" * 64,
                        }
                    },
                }
            ),
            encoding="utf-8",
        )
        resolver = DatapanResolver(resolver_dir=root)
        with pytest.raises(ValueError, match="SHA-256 mismatch"):
            resolver.resolve_dataset("15084084")


def test_remote_1kb_resolver_and_ttl_cache() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if request.url.path.endswith("/15084084.json"):
            return httpx.Response(200, json=_sample_resolver_payload(policy="hosted_pack_ok"))
        return httpx.Response(404)

    now = [0.0]
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        resolver = DatapanResolver(
            resolver_base_url="https://resolver.example.com/v1",
            ttl_seconds=60.0,
            http_client=client,
            clock=lambda: now[0],
        )
        first = resolver.resolve_operation("15084084")
        second = resolver.resolve_operation("15084084")
        assert first == second
        assert first.distribution_policy == "hosted_pack_ok"
        assert calls == 1

        now[0] = 61.0
        resolver.resolve_operation("15084084")
        assert calls == 2


def test_manifest_fallback_resolves_and_is_fail_closed_for_zone_b() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        manifest_path = pathlib.Path(tmp) / "operation-manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "schema_version": "datapan.data-go-kr-operation-manifest.v1",
                    "source_snapshot": {"sha256": "f" * 64},
                    "operations": [
                        {
                            "operation_id": "op_fallback_1",
                            "protocol": "REST",
                            "provenance": {
                                "provider": "data.go.kr",
                                "dataset_id": "15094808",
                                "operation_name": "getFcst_V2",
                            },
                            "transport": {
                                "endpoint": "https://apis.data.go.kr/example/service_V2/op",
                                "method": "GET",
                            },
                            "requirements": {
                                "auth_parameter_names": ["ServiceKey"],
                                "approval_parameter_names": ["pageNo"],
                            },
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        resolver = DatapanResolver(manifest_path=manifest_path)
        op = resolver.resolve_operation("15094808")
        assert op.operation.endpoint.endswith("/service_V2/op")
        assert op.operation.auth_parameter_names == ("ServiceKey",)
        assert op.distribution_policy == "byo_local_only"
        assert op.source_registry_sha256 == "f" * 64

        with pytest.raises(SpecNotFoundError):
            resolver.resolve_dataset("99999999")
