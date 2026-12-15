"""Datapan 1KB per-dataset resolver and operation-manifest fallback."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from pub_api_client.core.errors import SpecNotFoundError


DEFAULT_MANIFEST_URL = (
    "https://huggingface.co/datasets/StatPan/datapan-registry/resolve/main/"
    "reports/data-go-kr/operation-manifest.json"
)
DEFAULT_CACHE_TTL_SECONDS = 3600.0
DEFAULT_CACHE_DIR = pathlib.Path.home() / ".cache" / "pub-api-client" / "datapan"
USER_AGENT = "pub-api-client-resolver/1.0"


@dataclass(frozen=True)
class OperationSpec:
    """Immutable metadata for a single Datapan-verified API operation."""

    operation_id: str
    operation_name: str
    protocol: str
    method: str | None
    endpoint: str
    auth_parameter_names: tuple[str, ...]
    approval_parameter_names: tuple[str, ...]


@dataclass(frozen=True)
class DatasetSpec:
    """Per-dataset metadata resolved from a 1KB resolver or manifest fallback."""

    dataset_id: str
    provider: str
    source_registry_sha256: str
    distribution_policy: str
    rights: dict[str, Any]
    operations: tuple[OperationSpec, ...]


@dataclass(frozen=True)
class ResolvedOperation:
    """Selected dataset + operation pair passed to DatapanClient and Prefect artifacts."""

    dataset_id: str
    provider: str
    source_registry_sha256: str
    distribution_policy: str
    rights: dict[str, Any]
    operation: OperationSpec


def _parse_operation(raw: dict[str, Any]) -> OperationSpec:
    return OperationSpec(
        operation_id=str(raw["operation_id"]),
        operation_name=str(raw.get("operation_name") or ""),
        protocol=str(raw.get("protocol") or "REST"),
        method=str(raw["method"]) if raw.get("method") is not None else None,
        endpoint=str(raw["endpoint"]),
        auth_parameter_names=tuple(str(x) for x in (raw.get("auth_parameter_names") or ())),
        approval_parameter_names=tuple(
            str(x) for x in (raw.get("approval_parameter_names") or ())
        ),
    )


def _parse_dataset_resolver_payload(payload: dict[str, Any]) -> DatasetSpec:
    if payload.get("schema_version") != "datapan.dataset-resolver.v1":
        raise ValueError(
            f"Unsupported dataset resolver schema_version: {payload.get('schema_version')!r}"
        )
    raw_ops = payload.get("operations") or []
    if not isinstance(raw_ops, list) or not raw_ops:
        raise SpecNotFoundError(f"Dataset {payload.get('dataset_id')} has no operations")
    return DatasetSpec(
        dataset_id=str(payload["dataset_id"]),
        provider=str(payload.get("provider") or "data.go.kr"),
        source_registry_sha256=str(payload.get("source_registry_sha256") or ""),
        distribution_policy=str(payload.get("distribution_policy") or "byo_local_only"),
        rights=dict(payload.get("rights") or {}),
        operations=tuple(_parse_operation(op) for op in raw_ops),
    )


class DatapanResolver:
    """Resolve `dataset_id` -> verified endpoint/auth/rights specs without full-repo sync.

    Resolution order:
    1. Local 1KB resolver directory (`resolver_dir`) with optional SHA-256 verification via `index.json`.
    2. Remote 1KB resolver URL (`resolver_base_url`, e.g. static CDN/Pages).
    3. `datapan.data-go-kr-operation-manifest.v1` (`manifest_path` or `manifest_url`, cached on disk).
    """

    def __init__(
        self,
        *,
        resolver_dir: str | pathlib.Path | None = None,
        resolver_base_url: str | None = None,
        manifest_path: str | pathlib.Path | None = None,
        manifest_url: str | None = None,
        cache_dir: str | pathlib.Path | None = None,
        ttl_seconds: float = DEFAULT_CACHE_TTL_SECONDS,
        timeout: float = 15.0,
        http_client: httpx.Client | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        env_dir = os.environ.get("DATAPAN_RESOLVER_DIR")
        env_url = os.environ.get("DATAPAN_RESOLVER_BASE_URL")
        self.resolver_dir = pathlib.Path(resolver_dir) if resolver_dir else (
            pathlib.Path(env_dir) if env_dir else None
        )
        raw_base = resolver_base_url or env_url
        self.resolver_base_url = raw_base.rstrip("/") if raw_base else None
        self.manifest_path = pathlib.Path(manifest_path) if manifest_path else None
        self.manifest_url = manifest_url or DEFAULT_MANIFEST_URL
        self.cache_dir = pathlib.Path(cache_dir) if cache_dir else DEFAULT_CACHE_DIR
        self.ttl_seconds = ttl_seconds
        self.timeout = timeout
        self._http_client = http_client
        self._clock = clock or time.monotonic

        self._dataset_cache: dict[str, tuple[float, DatasetSpec]] = {}
        self._local_index_cache: dict[str, dict[str, Any]] | None = None
        self._manifest_index: dict[str, DatasetSpec] | None = None
        self._manifest_loaded_at: float | None = None

    def resolve_dataset(self, dataset_id: str) -> DatasetSpec:
        """Resolve all verified operations and rights metadata for `dataset_id`."""
        ds_id = str(dataset_id).strip()
        if not ds_id or "/" in ds_id or "\\" in ds_id or ".." in ds_id:
            raise ValueError(f"Invalid dataset_id: {dataset_id!r}")

        now = self._clock()
        cached = self._dataset_cache.get(ds_id)
        if cached is not None and (now - cached[0]) < self.ttl_seconds:
            return cached[1]

        spec: DatasetSpec | None = None
        if self.resolver_dir is not None:
            spec = self._load_from_local_dir(ds_id)
        if spec is None and self.resolver_base_url is not None:
            spec = self._load_from_remote_resolver(ds_id)
        if spec is None:
            spec = self._load_from_manifest(ds_id)

        if spec is None:
            raise SpecNotFoundError(f"Dataset {ds_id} not found in Datapan resolver")

        self._dataset_cache[ds_id] = (now, spec)
        return spec

    def resolve_operation(
        self, dataset_id: str, operation: str | None = None
    ) -> ResolvedOperation:
        """Select a single verified operation for `dataset_id`."""
        dataset = self.resolve_dataset(dataset_id)
        selected = self._select_operation(dataset, operation)
        return ResolvedOperation(
            dataset_id=dataset.dataset_id,
            provider=dataset.provider,
            source_registry_sha256=dataset.source_registry_sha256,
            distribution_policy=dataset.distribution_policy,
            rights=dataset.rights,
            operation=selected,
        )

    @staticmethod
    def _select_operation(dataset: DatasetSpec, operation: str | None) -> OperationSpec:
        ops = dataset.operations
        if operation is None or not str(operation).strip():
            rest_ops = [op for op in ops if op.protocol.upper() == "REST"]
            return rest_ops[0] if rest_ops else ops[0]

        query = str(operation).strip()
        for op in ops:
            if op.operation_id == query or op.operation_name == query:
                return op
        for op in ops:
            if op.endpoint.rstrip("/").endswith(f"/{query.lstrip('/')}"):
                return op
        raise SpecNotFoundError(
            f"Operation {query!r} not found in dataset {dataset.dataset_id}"
        )

    def _load_local_index(self) -> dict[str, dict[str, Any]]:
        if self._local_index_cache is not None:
            return self._local_index_cache
        assert self.resolver_dir is not None
        index_path = self.resolver_dir / "index.json"
        if not index_path.is_file():
            self._local_index_cache = {}
            return self._local_index_cache
        payload = json.loads(index_path.read_text(encoding="utf-8"))
        datasets = payload.get("datasets") if isinstance(payload, dict) else {}
        self._local_index_cache = datasets if isinstance(datasets, dict) else {}
        return self._local_index_cache

    def _load_from_local_dir(self, dataset_id: str) -> DatasetSpec | None:
        assert self.resolver_dir is not None
        target = self.resolver_dir / "datasets" / f"{dataset_id}.json"
        if not target.is_file():
            return None
        raw = target.read_bytes()
        index = self._load_local_index()
        entry = index.get(dataset_id)
        if isinstance(entry, dict) and entry.get("sha256"):
            digest = hashlib.sha256(raw).hexdigest()
            if digest != entry["sha256"]:
                raise ValueError(
                    f"Resolver SHA-256 mismatch for dataset {dataset_id}: "
                    f"expected {entry['sha256']}, got {digest}"
                )
        return _parse_dataset_resolver_payload(json.loads(raw.decode("utf-8")))

    def _load_from_remote_resolver(self, dataset_id: str) -> DatasetSpec | None:
        assert self.resolver_base_url is not None
        url = f"{self.resolver_base_url}/datasets/{dataset_id}.json"
        resp = self._get_url(url)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return _parse_dataset_resolver_payload(resp.json())

    def _load_from_manifest(self, dataset_id: str) -> DatasetSpec | None:
        index = self._ensure_manifest_index()
        return index.get(dataset_id)

    def _ensure_manifest_index(self) -> dict[str, DatasetSpec]:
        now = self._clock()
        if (
            self._manifest_index is not None
            and self._manifest_loaded_at is not None
            and (now - self._manifest_loaded_at) < self.ttl_seconds
        ):
            return self._manifest_index

        raw_bytes: bytes | None = None
        if self.manifest_path is not None:
            raw_bytes = self.manifest_path.read_bytes()
        else:
            cached_manifest = self.cache_dir / "operation-manifest.json"
            if cached_manifest.is_file():
                age = time.time() - cached_manifest.stat().st_mtime
                if age < self.ttl_seconds:
                    raw_bytes = cached_manifest.read_bytes()
            if raw_bytes is None:
                resp = self._get_url(self.manifest_url, follow_redirects=True)
                resp.raise_for_status()
                raw_bytes = resp.content
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                tmp = cached_manifest.with_suffix(".tmp")
                tmp.write_bytes(raw_bytes)
                tmp.replace(cached_manifest)

        manifest = json.loads(raw_bytes.decode("utf-8"))
        self._manifest_index = self._index_operation_manifest(manifest)
        self._manifest_loaded_at = now
        return self._manifest_index

    @staticmethod
    def _index_operation_manifest(manifest: dict[str, Any]) -> dict[str, DatasetSpec]:
        source_sha = str((manifest.get("source_snapshot") or {}).get("sha256") or "")
        grouped: dict[str, list[OperationSpec]] = {}
        providers: dict[str, str] = {}
        for op in manifest.get("operations") or []:
            if not isinstance(op, dict):
                continue
            prov = op.get("provenance") or {}
            ds_id = str(prov.get("dataset_id") or "").strip()
            transport = op.get("transport") or {}
            endpoint = str(transport.get("endpoint") or "").strip()
            if not ds_id or not endpoint.startswith(("http://", "https://")):
                continue
            reqs = op.get("requirements") or {}
            grouped.setdefault(ds_id, []).append(
                OperationSpec(
                    operation_id=str(op["operation_id"]),
                    operation_name=str(prov.get("operation_name") or ""),
                    protocol=str(op.get("protocol") or "REST"),
                    method=transport.get("method"),
                    endpoint=endpoint,
                    auth_parameter_names=tuple(
                        str(x) for x in (reqs.get("auth_parameter_names") or ())
                    ),
                    approval_parameter_names=tuple(
                        str(x) for x in (reqs.get("approval_parameter_names") or ())
                    ),
                )
            )
            providers.setdefault(ds_id, str(prov.get("provider") or "data.go.kr"))

        out: dict[str, DatasetSpec] = {}
        for ds_id, ops in grouped.items():
            ops_sorted = tuple(sorted(ops, key=lambda item: item.operation_id))
            out[ds_id] = DatasetSpec(
                dataset_id=ds_id,
                provider=providers[ds_id],
                source_registry_sha256=source_sha,
                # Fail-closed when operation-manifest lacks explicit commercial rights.
                distribution_policy="byo_local_only",
                rights={},
                operations=ops_sorted,
            )
        return out

    def _get_url(self, url: str, *, follow_redirects: bool = False) -> httpx.Response:
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if self._http_client is not None:
            return self._http_client.get(url, headers=headers, follow_redirects=follow_redirects)
        with httpx.Client(timeout=self.timeout, follow_redirects=follow_redirects) as client:
            return client.get(url, headers=headers)
