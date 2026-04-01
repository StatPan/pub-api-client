"""pagination 모듈 테스트."""

from __future__ import annotations

import asyncio

from pub_api_client.core.pagination import apaginate, paginate
from pub_api_client.core.response import ApiResponse


def _make_response(items: list[dict], total_count: int = 0) -> ApiResponse:
    return ApiResponse(
        success=True,
        result_code="00",
        result_message="OK",
        items=items,
        total_count=total_count,
    )


class TestPaginate:
    def test_single_page(self):
        items = [{"id": i} for i in range(5)]

        def fetch(params):
            assert params["pageNo"] == 1
            return _make_response(items, total_count=5)

        result = list(paginate(fetch, {}, num_of_rows=10))
        assert len(result) == 5

    def test_multi_page(self):
        all_items = [{"id": i} for i in range(25)]
        pages_fetched = []

        def fetch(params):
            page = params["pageNo"]
            pages_fetched.append(page)
            start = (page - 1) * 10
            end = start + 10
            return _make_response(all_items[start:end], total_count=25)

        result = list(paginate(fetch, {}, num_of_rows=10))
        assert len(result) == 25
        assert pages_fetched == [1, 2, 3]

    def test_max_items(self):
        def fetch(params):
            return _make_response([{"id": i} for i in range(10)], total_count=100)

        result = list(paginate(fetch, {}, num_of_rows=10, max_items=15))
        assert len(result) == 15

    def test_max_pages(self):
        pages_fetched = []

        def fetch(params):
            pages_fetched.append(params["pageNo"])
            return _make_response([{"id": 1}], total_count=1000)

        list(paginate(fetch, {}, num_of_rows=1, max_pages=3))
        assert len(pages_fetched) == 3

    def test_empty_page_stops(self):
        call_count = 0

        def fetch(params):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _make_response([{"id": 1}], total_count=100)
            return _make_response([], total_count=100)

        result = list(paginate(fetch, {}, num_of_rows=1))
        assert len(result) == 1
        assert call_count == 2

    def test_fewer_items_than_requested_stops(self):
        def fetch(params):
            if params["pageNo"] == 1:
                return _make_response([{"id": i} for i in range(10)], total_count=0)
            return _make_response([{"id": i} for i in range(3)], total_count=0)

        result = list(paginate(fetch, {}, num_of_rows=10))
        assert len(result) == 13

    def test_params_not_mutated(self):
        original = {"basDt": "20260213"}
        original_copy = original.copy()

        def fetch(params):
            return _make_response([], total_count=0)

        list(paginate(fetch, original, num_of_rows=10))
        assert original == original_copy


class TestAsyncPaginate:
    def test_multi_page(self):
        async def run():
            all_items = [{"id": i} for i in range(5)]
            pages_fetched = []

            async def fetch(params):
                page = params["pageNo"]
                pages_fetched.append(page)
                start = (page - 1) * 2
                end = start + 2
                return _make_response(all_items[start:end], total_count=5)

            result = [item async for item in apaginate(fetch, {}, num_of_rows=2)]
            assert len(result) == 5
            assert pages_fetched == [1, 2, 3]

        asyncio.run(run())
