"""Unit tests for pub_api_client.core.errors.is_retryable_error and pub_api_client.prefect."""

from __future__ import annotations

import builtins
import sys
import types
from unittest import mock

import httpx
import pytest

from pub_api_client.core.errors import (
    ApiError,
    AuthError,
    HealthDegradedError,
    NoDataError,
    RateLimitError,
    SourceRightsBlockedError,
    SpecBrokenError,
    SpecNotFoundError,
    is_retryable_error,
)
from pub_api_client.core.response import ApiResponse
from pub_api_client.datapan.client import DatapanCallResult
from pub_api_client.datapan.health import HealthStatus
from pub_api_client.datapan.resolver import OperationSpec, ResolvedOperation
from pub_api_client.prefect import (
    datapan_task,
    format_provenance_markdown,
    prefect_retry_condition,
)


def _dummy_resolved() -> ResolvedOperation:
    return ResolvedOperation(
        dataset_id="15084084",
        provider="data.go.kr",
        source_registry_sha256="c" * 64,
        distribution_policy="byo_local_only",
        rights={"license_code": "kogl_1"},
        operation=OperationSpec(
            operation_id="op_1",
            operation_name="단기예보조회",
            protocol="REST",
            method="GET",
            endpoint="https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst",
            auth_parameter_names=("serviceKey",),
            approval_parameter_names=("base_date",),
        ),
    )


def test_is_retryable_error_matrix() -> None:
    req = httpx.Request("GET", "https://apis.data.go.kr/test")

    # Never retry terminal/auth/quota/spec errors.
    assert is_retryable_error(SpecBrokenError("15084084", "404")) is False
    assert is_retryable_error(SourceRightsBlockedError("15084084", "byo_local_only")) is False
    assert is_retryable_error(SpecNotFoundError("missing")) is False
    assert is_retryable_error(AuthError("30", "unregistered")) is False
    assert is_retryable_error(RateLimitError("22", "quota")) is False
    assert is_retryable_error(NoDataError("03", "empty")) is False
    assert is_retryable_error(ValueError("bad param")) is False
    assert (
        is_retryable_error(
            httpx.HTTPStatusError("429", request=req, response=httpx.Response(429, request=req))
        )
        is False
    )

    # Retry transient upstream/network errors.
    assert is_retryable_error(HealthDegradedError("15084084", "degraded", "503")) is True
    assert is_retryable_error(httpx.ReadTimeout("timeout", request=req)) is True
    assert is_retryable_error(httpx.ConnectError("conn", request=req)) is True
    assert (
        is_retryable_error(
            httpx.HTTPStatusError("503", request=req, response=httpx.Response(503, request=req))
        )
        is True
    )
    assert is_retryable_error(ApiError("05", "SERVICE_TIME_OUT")) is True
    assert is_retryable_error(ApiError("10", "INVALID_REQUEST_PARAMETER_ERROR")) is False


def test_prefect_retry_condition_reads_failed_state_exception() -> None:
    class FakeState:
        def __init__(self, exc: BaseException):
            self._exc = exc

        def result(self, raise_on_failure: bool = True):
            return self._exc

    assert prefect_retry_condition(None, None, FakeState(SpecBrokenError("15084084", "404"))) is False
    assert prefect_retry_condition(None, None, FakeState(RateLimitError("22", "limit"))) is False
    assert (
        prefect_retry_condition(None, None, FakeState(httpx.ConnectTimeout("slow"))) is True
    )


def test_format_provenance_markdown_never_contains_secrets() -> None:
    resolved = _dummy_resolved()
    health = HealthStatus(
        dataset_id="15084084",
        status="operational",
        reason="AUTH_GATE_OK",
        http_status=401,
        uptime_pct=100.0,
        avg_latency_ms=42,
        last_checked_at="2026-12-15T06:00:00Z",
        registry_snapshot_date="2026-12-11T06:22:00Z",
        prober_version="liveness-prober/v1.1",
        monitored=True,
    )
    call_result = DatapanCallResult(
        response=ApiResponse(success=True, result_code="00", result_message="OK", items=[{"a": 1}]),
        resolved=resolved,
        health=health,
    )
    md = format_provenance_markdown(call_result)
    assert "15084084" in md
    assert "byo_local_only" in md
    assert "operational" in md
    assert "2026-12-11T06:22:00Z" in md
    assert "`items` | `1`" in md
    assert "serviceKey=" not in md


def test_datapan_task_decorator_wires_preflight_retry_and_artifact() -> None:
    captured_task_kwargs: dict = {}
    captured_artifacts: list[dict] = []

    fake_prefect = types.ModuleType("prefect")
    fake_artifacts = types.ModuleType("prefect.artifacts")

    def fake_task(**kwargs):
        captured_task_kwargs.update(kwargs)
        return lambda fn: fn

    def fake_create_markdown_artifact(**kwargs):
        captured_artifacts.append(kwargs)

    fake_prefect.task = fake_task
    fake_artifacts.create_markdown_artifact = fake_create_markdown_artifact

    resolved = _dummy_resolved()
    health = HealthStatus(
        dataset_id="15084084",
        status="operational",
        reason="AUTH_GATE_OK",
        http_status=401,
        uptime_pct=100.0,
        avg_latency_ms=40,
        last_checked_at="2026-12-15T06:00:00Z",
        registry_snapshot_date="2026-12-11T06:22:00Z",
        prober_version="liveness-prober/v1.1",
        monitored=True,
    )

    class FakeClient:
        def __init__(self):
            self.resolve_calls = 0

        def resolve(self, dataset_id, *, operation=None, health_policy="fail_on_spec_broken", require_zone_b_safe=False):
            self.resolve_calls += 1
            return resolved, health

        def call(self, dataset_id, params=None, **kwargs):
            return DatapanCallResult(
                response=ApiResponse(success=True, result_code="00", result_message="OK", items=[{"k": 1}]),
                resolved=resolved,
                health=health,
            )

    with mock.patch.dict(sys.modules, {"prefect": fake_prefect, "prefect.artifacts": fake_artifacts}):
        @datapan_task("15084084", retries=4, retry_delay_seconds=15)
        def fetch(client: FakeClient):
            return client.call("15084084")

        fake_client = FakeClient()
        out = fetch(fake_client)
        assert out.response.items == [{"k": 1}]
        assert fake_client.resolve_calls == 1
        assert captured_task_kwargs["retry_condition_fn"] is prefect_retry_condition
        assert captured_task_kwargs["retries"] == 4
        assert captured_task_kwargs["retry_delay_seconds"] == 15
        assert len(captured_artifacts) == 1
        assert captured_artifacts[0]["key"] == "datapan-provenance-15084084"


def test_datapan_task_raises_helpful_error_without_prefect() -> None:
    real_import = builtins.__import__

    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "prefect":
            raise ImportError("No module named 'prefect'")
        return real_import(name, globals, locals, fromlist, level)

    with mock.patch.object(builtins, "__import__", side_effect=fake_import):
        with pytest.raises(ImportError, match=r"pub-api-client\[prefect\]"):
            @datapan_task("15084084")
            def fn():
                return None
