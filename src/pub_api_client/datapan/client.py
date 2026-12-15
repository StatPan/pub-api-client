"""Seamless Zone A Python clients powered by DatapanResolver + HealthGate."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
from dataclasses import asdict, dataclass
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
from pub_api_client.core.pagination import apaginate, paginate
from pub_api_client.core.response import ApiResponse, parse_response
from pub_api_client.datapan.health import HealthGate, HealthPolicy, HealthStatus
from pub_api_client.datapan.resolver import DatapanResolver, ResolvedOperation

_FORMAT_PARAM_KEYS = frozenset({"resultType", "dataType", "type", "_type"})


def _build_request_params(
    params: dict[str, Any] | None,
    *,
    auth_param: str,
    decoded_key: str,
    result_type: str | None,
) -> dict[str, Any]:
    """Copy caller params, optionally apply default format param, and attach decoded auth key."""
    merged = dict(params) if params else {}
    if result_type is not None and not any(key in merged for key in _FORMAT_PARAM_KEYS):
        merged["resultType"] = result_type
    merged[auth_param] = decoded_key
    return merged


def _resolve_auth_param(resolved: ResolvedOperation) -> str:
    return (
        resolved.operation.auth_parameter_names[0]
        if resolved.operation.auth_parameter_names
        else "serviceKey"
    )


def _read_env_service_key(env_var: str) -> str:
    raw = os.environ.get(env_var, "").strip()
    if not raw:
        raise ValueError(f"Environment variable {env_var!r} is missing or empty")
    return raw


def _parse_checked_response(
    response: httpx.Response, *, suppress_no_data: bool
) -> ApiResponse:
    if response.status_code == 429:
        raise RateLimitError("429", "HTTP 429 Too Many Requests")
    response.raise_for_status()

    parsed = parse_response(response)
    if not parsed.success:
        exc_class = ERROR_CODE_MAP.get(parsed.result_code)
        if suppress_no_data and exc_class is NoDataError:
            return parsed
        raise_for_code(parsed.result_code, parsed.result_message)
    return parsed


@dataclass(frozen=True)
class ExecutionProvenance:
    """Framework-agnostic, key-free execution provenance for logs, DBs, or orchestrators."""

    dataset_id: str
    provider: str
    operation_id: str
    operation_name: str
    endpoint: str
    distribution_policy: str
    source_registry_sha256: str
    health_status: str
    health_reason: str
    health_last_checked_at: str | None
    registry_snapshot_date: str | None
    prober_version: str | None
    item_count: int | None = None

    @classmethod
    def from_resolution(
        cls,
        resolved: ResolvedOperation,
        health: HealthStatus | None = None,
        *,
        item_count: int | None = None,
    ) -> ExecutionProvenance:
        """Build an `ExecutionProvenance` snapshot from resolved metadata and health state."""
        return cls(
            dataset_id=resolved.dataset_id,
            provider=resolved.provider,
            operation_id=resolved.operation.operation_id,
            operation_name=resolved.operation.operation_name,
            endpoint=resolved.operation.endpoint,
            distribution_policy=resolved.distribution_policy,
            source_registry_sha256=resolved.source_registry_sha256,
            health_status=health.status if health else "n/a",
            health_reason=health.reason if health else "n/a",
            health_last_checked_at=health.last_checked_at if health else None,
            registry_snapshot_date=health.registry_snapshot_date if health else None,
            prober_version=health.prober_version if health else None,
            item_count=item_count,
        )

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dict with zero secrets."""
        return asdict(self)

    def to_markdown(self) -> str:
        """Render a key-free Markdown provenance table."""
        lines = [
            "### Datapan Execution Provenance",
            "",
            "| Field | Value |",
            "| :--- | :--- |",
            f"| `dataset_id` | `{self.dataset_id}` |",
            f"| `provider` | `{self.provider}` |",
            f"| `operation_id` | `{self.operation_id}` |",
            f"| `operation_name` | `{self.operation_name}` |",
            f"| `endpoint` | `{self.endpoint}` |",
            f"| `distribution_policy` | `{self.distribution_policy}` |",
            f"| `source_registry_sha256` | `{self.source_registry_sha256 or 'n/a'}` |",
            f"| `health_status` | `{self.health_status}` |",
            f"| `health_reason` | `{self.health_reason}` |",
            f"| `health_last_checked_at` | `{self.health_last_checked_at or 'n/a'}` |",
            f"| `registry_snapshot_date` | `{self.registry_snapshot_date or 'n/a'}` |",
            f"| `prober_version` | `{self.prober_version or 'n/a'}` |",
        ]
        if self.item_count is not None:
            lines.append(f"| `item_count` | `{self.item_count}` |")
        return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class DatapanCallResult:
    """API response paired with exact Datapan resolver & health provenance."""

    response: ApiResponse
    resolved: ResolvedOperation
    health: HealthStatus | None

    @property
    def provenance(self) -> ExecutionProvenance:
        """Return key-free provenance metadata for this API call."""
        return ExecutionProvenance.from_resolution(
            self.resolved,
            self.health,
            item_count=len(self.response.items),
        )


def _resolve_and_gate(
    resolver: DatapanResolver,
    health_gate: HealthGate,
    dataset_id: str,
    operation: str | None,
    *,
    health_policy: HealthPolicy,
    require_zone_b_safe: bool,
) -> tuple[ResolvedOperation, HealthStatus]:
    resolved = resolver.resolve_operation(dataset_id, operation=operation)
    if require_zone_b_safe and resolved.distribution_policy != "hosted_pack_ok":
        raise SourceRightsBlockedError(resolved.dataset_id, resolved.distribution_policy)
    health = health_gate.check(resolved.dataset_id, policy=health_policy)
    return resolved, health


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
        result_type: str | None = None,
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

    @classmethod
    def from_env(
        cls,
        env_var: str = "DATA_GO_KR_SERVICE_KEY",
        **kwargs: Any,
    ) -> DatapanClient:
        """Instantiate `DatapanClient` from an environment variable containing the service key."""
        return cls(_read_env_service_key(env_var), **kwargs)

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
        return _resolve_and_gate(
            self.resolver,
            self.health_gate,
            dataset_id,
            operation,
            health_policy=health_policy,
            require_zone_b_safe=require_zone_b_safe,
        )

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
        merged = _build_request_params(
            params,
            auth_param=_resolve_auth_param(resolved),
            decoded_key=self._key.decoded,
            result_type=self.result_type,
        )
        response = self._session.get(
            resolved.operation.endpoint,
            params=merged,
            follow_redirects=False,
        )
        parsed = _parse_checked_response(response, suppress_no_data=suppress_no_data)
        return DatapanCallResult(response=parsed, resolved=resolved, health=health)

    def call_items(
        self,
        dataset_id: str,
        params: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """Execute one page and return `items`."""
        return self.call(dataset_id, params, **kwargs).response.items

    def iter_all(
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
    ) -> Iterator[dict[str, Any]]:
        """Check Health/rights once, then lazily yield items across all pages."""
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

        yield from paginate(
            fetch_fn,
            params or {},
            num_of_rows=num_of_rows,
            max_items=max_items,
            max_pages=max_pages,
        )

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
        return list(
            self.iter_all(
                dataset_id,
                params,
                operation=operation,
                health_policy=health_policy,
                require_zone_b_safe=require_zone_b_safe,
                num_of_rows=num_of_rows,
                max_items=max_items,
                max_pages=max_pages,
            )
        )


class AsyncDatapanClient:
    """Async counterpart to `DatapanClient` with non-blocking resolver/health resolution."""

    DEFAULT_TIMEOUT = DatapanClient.DEFAULT_TIMEOUT
    DEFAULT_PAGE_SIZE = DatapanClient.DEFAULT_PAGE_SIZE

    def __init__(
        self,
        service_key: str,
        *,
        resolver: DatapanResolver | None = None,
        health_gate: HealthGate | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        result_type: str | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._key = ServiceKey(service_key)
        self.resolver = resolver or DatapanResolver()
        self.health_gate = health_gate or HealthGate()
        self.timeout = timeout
        self.result_type = result_type
        self._owns_client = http_client is None
        self._session = http_client or httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(retries=2),
            timeout=httpx.Timeout(self.timeout),
            follow_redirects=False,
        )

    @classmethod
    def from_env(
        cls,
        env_var: str = "DATA_GO_KR_SERVICE_KEY",
        **kwargs: Any,
    ) -> AsyncDatapanClient:
        """Instantiate `AsyncDatapanClient` from an environment variable containing the key."""
        return cls(_read_env_service_key(env_var), **kwargs)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._session.aclose()

    async def __aenter__(self) -> AsyncDatapanClient:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.aclose()

    async def resolve(
        self,
        dataset_id: str,
        operation: str | None = None,
        *,
        health_policy: HealthPolicy = "fail_on_spec_broken",
        require_zone_b_safe: bool = False,
    ) -> tuple[ResolvedOperation, HealthStatus]:
        """Resolve operation metadata, enforce rights policy, and check Health off the event loop."""
        return await asyncio.to_thread(
            _resolve_and_gate,
            self.resolver,
            self.health_gate,
            dataset_id,
            operation,
            health_policy=health_policy,
            require_zone_b_safe=require_zone_b_safe,
        )

    async def call(
        self,
        dataset_id: str,
        params: dict[str, Any] | None = None,
        *,
        operation: str | None = None,
        health_policy: HealthPolicy = "fail_on_spec_broken",
        require_zone_b_safe: bool = False,
        suppress_no_data: bool = True,
    ) -> DatapanCallResult:
        """Resolve dataset/operation + check Health, then asynchronously execute one GET page."""
        resolved, health = await self.resolve(
            dataset_id,
            operation=operation,
            health_policy=health_policy,
            require_zone_b_safe=require_zone_b_safe,
        )
        merged = _build_request_params(
            params,
            auth_param=_resolve_auth_param(resolved),
            decoded_key=self._key.decoded,
            result_type=self.result_type,
        )
        response = await self._session.get(
            resolved.operation.endpoint,
            params=merged,
            follow_redirects=False,
        )
        parsed = _parse_checked_response(response, suppress_no_data=suppress_no_data)
        return DatapanCallResult(response=parsed, resolved=resolved, health=health)

    async def call_items(
        self,
        dataset_id: str,
        params: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """Asynchronously execute one page and return `items`."""
        return (await self.call(dataset_id, params, **kwargs)).response.items

    async def iter_all(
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
    ) -> AsyncIterator[dict[str, Any]]:
        """Check Health/rights once, then lazily yield items asynchronously across all pages."""
        await self.resolve(
            dataset_id,
            operation=operation,
            health_policy=health_policy,
            require_zone_b_safe=require_zone_b_safe,
        )

        async def fetch_fn(page_params: dict[str, Any]) -> ApiResponse:
            return (
                await self.call(
                    dataset_id,
                    page_params,
                    operation=operation,
                    health_policy="off",
                    require_zone_b_safe=require_zone_b_safe,
                )
            ).response

        async for item in apaginate(
            fetch_fn,
            params or {},
            num_of_rows=num_of_rows,
            max_items=max_items,
            max_pages=max_pages,
        ):
            yield item

    async def call_all(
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
        """Check Health/rights once, then paginate asynchronously across all matching rows."""
        return [
            item
            async for item in self.iter_all(
                dataset_id,
                params,
                operation=operation,
                health_policy=health_policy,
                require_zone_b_safe=require_zone_b_safe,
                num_of_rows=num_of_rows,
                max_items=max_items,
                max_pages=max_pages,
            )
        ]
