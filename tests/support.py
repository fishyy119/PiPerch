from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol
from unittest.mock import patch

import httpx2

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator, Mapping, Sequence


class ApiTestClient(Protocol):
    """测试只依赖同步客户端中实际使用的最小接口。"""

    def get(self, url: str, *, params: object | None = None) -> httpx2.Response: ...

    def post(self, url: str, *, json: object | None = None) -> httpx2.Response: ...

    def put(self, url: str, *, json: object) -> httpx2.Response: ...

    def patch(self, url: str, *, json: object) -> httpx2.Response: ...

    def delete(self, url: str) -> httpx2.Response: ...


@dataclass
class MockGetRoute:
    url: httpx2.URL
    params: httpx2.QueryParams | None
    response: httpx2.Response | Iterator[httpx2.Response]
    call_count: int = 0


class MockGetRequests:
    def __init__(self) -> None:
        self.routes: list[MockGetRoute] = []

    def get(
        self,
        url: str,
        *,
        response: httpx2.Response | Sequence[httpx2.Response],
        params: Mapping[str, int | str] | tuple[tuple[str, str], ...] | None = None,
    ) -> MockGetRoute:
        route = MockGetRoute(
            httpx2.URL(url),
            httpx2.QueryParams(params) if params is not None else None,
            response if isinstance(response, httpx2.Response) else iter(response),
        )
        self.routes.append(route)
        return route

    def respond(self, request: httpx2.Request) -> httpx2.Response:
        url = request.url.copy_with(query=None)
        for route in self.routes:
            if (
                request.method == "GET"
                and route.url == url
                and (route.params is None or route.params == request.url.params)
            ):
                route.call_count += 1
                response = route.response if isinstance(route.response, httpx2.Response) else next(route.response)
                return httpx2.Response(response.status_code, headers=response.headers, content=response.content)
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")


@contextmanager
def mock_get_requests(*, assert_all_called: bool = True) -> Generator[MockGetRequests]:
    router = MockGetRequests()
    transport = httpx2.MockTransport(router.respond)
    with patch.object(httpx2.AsyncHTTPTransport, "handle_async_request", transport.handle_async_request):
        yield router
    if assert_all_called:
        missed = [route.url.copy_with(params=route.params) for route in router.routes if route.call_count == 0]
        assert not missed, f"Requests not made: {missed}"
