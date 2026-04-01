"""공공데이터포털 API 자동 페이지네이션.

대부분의 data.go.kr API는 동일한 페이지네이션 방식을 사용한다:
- pageNo (1-based)
- numOfRows (페이지 크기, 기본 10)
- totalCount (전체 건수, 응답 body에 포함)
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Iterator

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from pub_api_client.core.response import ApiResponse


def paginate(
    fetch_fn: Callable[[dict[str, Any]], ApiResponse],
    params: dict[str, Any],
    num_of_rows: int = 100,
    max_items: int | None = None,
    max_pages: int | None = None,
) -> Iterator[dict[str, Any]]:
    """모든 페이지의 아이템을 lazy하게 순회한다.

    Args:
        fetch_fn: params dict를 받아 ApiResponse를 반환하는 함수.
        params: 기본 요청 파라미터 (복사하여 사용, 원본 변경 없음).
        num_of_rows: 페이지당 건수. 100이 대부분 API에서 안전한 기본값.
        max_items: 최대 수집 건수. None이면 제한 없음.
        max_pages: 최대 페이지 수. None이면 제한 없음.

    Yields:
        각 아이템 dict.
    """
    page = 1
    yielded = 0

    while True:
        page_params = {**params, "pageNo": page, "numOfRows": num_of_rows}
        response = fetch_fn(page_params)

        if not response.items:
            break

        for item in response.items:
            yield item
            yielded += 1
            if max_items is not None and yielded >= max_items:
                return

        # 전체 건수 확인
        if response.total_count > 0 and yielded >= response.total_count:
            break

        # 요청한 것보다 적게 왔으면 마지막 페이지
        if len(response.items) < num_of_rows:
            break

        page += 1

        if max_pages is not None and page > max_pages:
            break


async def apaginate(
    fetch_fn: Callable[[dict[str, Any]], Awaitable[ApiResponse]],
    params: dict[str, Any],
    num_of_rows: int = 100,
    max_items: int | None = None,
    max_pages: int | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """모든 페이지의 아이템을 lazy하게 비동기 순회한다."""
    page = 1
    yielded = 0

    while True:
        page_params = {**params, "pageNo": page, "numOfRows": num_of_rows}
        response = await fetch_fn(page_params)

        if not response.items:
            break

        for item in response.items:
            yield item
            yielded += 1
            if max_items is not None and yielded >= max_items:
                return

        if response.total_count > 0 and yielded >= response.total_count:
            break

        if len(response.items) < num_of_rows:
            break

        page += 1

        if max_pages is not None and page > max_pages:
            break
