"""Seamless Zone A Python client powered by DatapanResolver + HealthGate."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from pub_api_client.core.auth import ServiceKey
from pub_api_client.core.errors import (
    ERROR_CODE_MAP,
    NoDataError,
    RateLimitError,
    SourceRightsBlockedError,
    raise_for_code,
)
from pub_api_client.core.pagination import paginate
from pub_api_client.core.response import ApiResponse, parse_response
from pub_api_client.datapan.health import HealthGate, HealthPolicy, HealthStatus
from pub_api_client.datapan.resolver import DatapanResolver, ResolvedOperation


@dataclass(frozen=True)
class DatapanCallResult:
    """API response paired with exact Datapan resolver & health provenance."""

    response: ApiResponse
    resolved: ResolvedOperation
    health: HealthStatus | None


class DatapanClient:
    """High-level public-data client that resolves endpoints and checks Health automatically.

    Keys never leave the caller's environment to any Datapan proxy (Zone A BYO).
    Redirects are disabled (`follow_redirects=False`) so `serviceKey` cannot leak
    across cross-host HTTP redirects.
    """

    DEFAULT_TIMEOUT = 30
    DEFAULT_PAGE_SIZE = 100

    def __init__(
        self,
        service_key: str,
        *,
        resolver: DatapanResolver | None = None,
        health_gate: HealthGate | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        result_type: str = "json",
        http_client: httpx.Client | None = None,
    ) -> None:
        self._key = ServiceKey(service_key)
        self.resolver = resolver or DatapanResolver()
        self.health_gate = health_gate or HealthGate()
        self.timeout = timeout
        self.result_type = result_type
        self._owns_client = http_client is None
        self._session = http_client or httpx.Client(
            transport=httpx.HTTPTransport(retries=2),
            timeout=httpx.Timeout(self.timeout),
            follow_redirects=False,
        )

    def close(self) -> None:
        if self._owns_client:
            self._session.close()

    def __enter__(self) -> DatapanClient:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def resolve(
        self,
        dataset_id: str,
        operation: str | None = None,
        *,
        health_policy: HealthPolicy = "fail_on_spec_broken",
        require_zone_b_safe: bool = False,
    ) -> tuple[ResolvedOperation, HealthStatus]:
        """Resolve operation metadata, enforce rights policy, and check Health."""
        resolved = self.resolver.resolve_operation(dataset_id, operation=operation)
        if require_zone_b_safe and resolved.distribution_policy != "hosted_pack_ok":
            raise SourceRightsBlockedError(resolved.dataset_id, resolved.distribution_policy)
        health = self.health_gate.check(resolved.dataset_id, policy=health_policy)
        return resolved, health

    def call(
        self,
        dataset_id: str,
        params: dict[str, Any] | None = None,
        *,
        operation: str | None = None,
        health_policy: HealthPolicy = "fail_on_spec_broken",
        require_zone_b_safe: bool = False,
        suppress_no_data: bool = True,
    ) -> DatapanCallResult:
        """Resolve dataset/operation + check Health, then execute one GET page."""
        resolved, health = self.resolve(
            dataset_id,
            operation=operation,
            health_policy=health_policy,
            require_zone_b_safe=require_zone_b_safe,
        )
        auth_param = (
            resolved.operation.auth_parameter_names[0]
            if resolved.operation.auth_parameter_names
            else "serviceKey"
        )
        merged = {
            "resultType": self.result_type,
            **(params or {}),
            auth_param: self._key.decoded,
        }
        response = self._session.get(
            resolved.operation.endpoint,
            params=merged,
            follow_redirects=False,
        )
        if response.status_code == 429:
            raise RateLimitError("429", "HTTP 429 Too Many Requests")
        response.raise_for_status()

        parsed = parse_response(response)
        if not parsed.success:
            exc_class = ERROR_CODE_MAP.get(parsed.result_code)
            if suppress_no_data and exc_class is NoDataError:
                return DatapanCallResult(response=parsed, resolved=resolved, health=health)
            raise_for_code(parsed.result_code, parsed.result_message)

        return DatapanCallResult(response=parsed, resolved=resolved, health=health)

    def call_items(
        self,
        dataset_id: str,
        params: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """Execute one page and return `items`."""
        return self.call(dataset_id, params, **kwargs).response.items

    def call_all(
        self,
        dataset_id: str,
        params: dict[str, Any] | None = None,
        *,
        operation: str | None = None,
        health_policy: HealthPolicy = "fail_on_spec_broken",
        require_zone_b_safe: bool = False,
        num_of_rows: int = DEFAULT_PAGE_SIZE,
        max_items: int | None = None,
        max_pages: int | None = None,
    ) -> list[dict[str, Any]]:
        """Check Health/rights once, then paginate across all matching rows."""
        self.resolve(
            dataset_id,
            operation=operation,
            health_policy=health_policy,
            require_zone_b_safe=require_zone_b_safe,
        )

        def fetch_fn(page_params: dict[str, Any]) -> ApiResponse:
            return self.call(
                dataset_id,
                page_params,
                operation=operation,
                health_policy="off",
                require_zone_b_safe=require_zone_b_safe,
            ).response

        return list(
            paginate(
                fetch_fn,
                params or {},
                num_of_rows=num_of_rows,
                max_items=max_items,
                max_pages=max_pages,
            )
        )
