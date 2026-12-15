"""Optional Prefect integration for seamless Datapan spec/health/retry orchestration."""

from __future__ import annotations

import functools
import logging
from typing import Any, Callable

from pub_api_client.core.errors import is_retryable_error
from pub_api_client.datapan.client import DatapanCallResult
from pub_api_client.datapan.health import HealthPolicy, HealthStatus
from pub_api_client.datapan.resolver import ResolvedOperation

logger = logging.getLogger(__name__)


def prefect_retry_condition(task: Any, task_run: Any, state: Any) -> bool:
    """Prefect `retry_condition_fn` that stops retries on spec_broken/429/auth/rights errors."""
    try:
        exc = state.result(raise_on_failure=False)
    except Exception as raised:  # noqa: BLE001
        exc = raised
    if isinstance(exc, BaseException):
        return is_retryable_error(exc)
    return False


def format_provenance_markdown(
    target: DatapanCallResult | ResolvedOperation,
    *,
    health: HealthStatus | None = None,
    item_count: int | None = None,
) -> str:
    """Render a key-free Markdown provenance table for Prefect artifacts."""
    if isinstance(target, DatapanCallResult):
        resolved = target.resolved
        effective_health = health or target.health
        effective_items = len(target.response.items) if item_count is None else item_count
    else:
        resolved = target
        effective_health = health
        effective_items = item_count

    health_status = effective_health.status if effective_health else "n/a"
    health_checked = effective_health.last_checked_at or "n/a" if effective_health else "n/a"
    snap_date = effective_health.registry_snapshot_date or "n/a" if effective_health else "n/a"
    lines = [
        "### Datapan Execution Provenance",
        "",
        "| Field | Value |",
        "| :--- | :--- |",
        f"| `dataset_id` | `{resolved.dataset_id}` |",
        f"| `operation_id` | `{resolved.operation.operation_id}` |",
        f"| `operation_name` | `{resolved.operation.operation_name}` |",
        f"| `endpoint` | `{resolved.operation.endpoint}` |",
        f"| `distribution_policy` | `{resolved.distribution_policy}` |",
        f"| `source_registry_sha256` | `{resolved.source_registry_sha256 or 'n/a'}` |",
        f"| `health_status` | `{health_status}` |",
        f"| `health_last_checked_at` | `{health_checked}` |",
        f"| `registry_snapshot_date` | `{snap_date}` |",
    ]
    if effective_items is not None:
        lines.append(f"| `items` | `{effective_items}` |")
    return "\n".join(lines) + "\n"


def _emit_prefect_artifact(
    target: DatapanCallResult | ResolvedOperation,
    *,
    health: HealthStatus | None = None,
    item_count: int | None = None,
) -> None:
    try:
        from prefect.artifacts import create_markdown_artifact
    except ImportError:
        return
    resolved = target.resolved if isinstance(target, DatapanCallResult) else target
    markdown = format_provenance_markdown(target, health=health, item_count=item_count)
    try:
        create_markdown_artifact(
            key=f"datapan-provenance-{resolved.dataset_id}",
            markdown=markdown,
            description=f"Datapan provenance for dataset {resolved.dataset_id}",
        )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Skipping Prefect provenance artifact outside flow/task context: %s", exc)


def datapan_task(
    dataset_id: str,
    *,
    operation: str | None = None,
    health_policy: HealthPolicy = "fail_on_spec_broken",
    require_zone_b_safe: bool = False,
    retries: int = 3,
    retry_delay_seconds: int = 30,
    record_artifact: bool = True,
    **task_kwargs: Any,
) -> Callable[[Callable[..., Any]], Any]:
    """Decorator wrapping Prefect `@task` with smart retry filtering and Datapan pre-flight."""

    def decorator(fn: Callable[..., Any]) -> Any:
        try:
            from prefect import task as prefect_task_decorator
        except ImportError as exc:
            raise ImportError(
                "Prefect is required for @datapan_task. Install with: pip install 'pub-api-client[prefect]'"
            ) from exc

        @functools.wraps(fn)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            client = kwargs.get("client")
            if client is None:
                for arg in args:
                    if hasattr(arg, "resolve") and hasattr(arg, "call"):
                        client = arg
                        break

            preflight_resolved: ResolvedOperation | None = None
            preflight_health: HealthStatus | None = None
            if client is not None:
                preflight_resolved, preflight_health = client.resolve(
                    dataset_id,
                    operation=operation,
                    health_policy=health_policy,
                    require_zone_b_safe=require_zone_b_safe,
                )

            result = fn(*args, **kwargs)
            if record_artifact:
                if isinstance(result, DatapanCallResult):
                    _emit_prefect_artifact(result)
                elif preflight_resolved is not None:
                    count = len(result) if isinstance(result, list) else None
                    _emit_prefect_artifact(
                        preflight_resolved, health=preflight_health, item_count=count
                    )
            return result

        return prefect_task_decorator(
            retries=retries,
            retry_delay_seconds=retry_delay_seconds,
            retry_condition_fn=prefect_retry_condition,
            **task_kwargs,
        )(wrapped)

    return decorator
