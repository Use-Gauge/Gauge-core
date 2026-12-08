"""PoolSource over a Horizon server.

Rules, each with a test:

* One request at a time. Concurrency is not raised without a measurement.
* Every attempt, retries included, counts against a request budget.
* 429 and 5xx are retried with exponential backoff and jitter; ``Retry-After``
  is honoured.
* A response larger than ``max_bytes`` is abandoned.
* The server's ``_links`` are never followed. The next page is requested by
  paging token against the configured host, so a response cannot send this
  client anywhere else. Redirects are refused for the same reason.
"""

from __future__ import annotations

import json
import random
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import httpx

from gauge.horizon.provider import Order, Page, Record

DEFAULT_URL = "https://horizon.stellar.org"
USER_AGENT = "gauge-core/0.1"
PAGE_LIMIT = 200

_RETRYABLE = frozenset({429, 500, 502, 503, 504})
_MAX_DELAY_SECONDS = 120
_POOL_ID = re.compile(r"[0-9a-f]{64}")


class HorizonError(Exception):
    """Horizon could not be read, or answered with something unusable."""


class BudgetExceeded(HorizonError):
    """The run has made as many requests as it was allowed."""


class ResponseTooLarge(HorizonError):
    """A body exceeded the size limit and was not read further."""


@dataclass
class Stats:
    requests: int = 0
    retries: int = 0
    bytes: int = 0  # of accepted responses
    # What each retry was for: "HTTP 503", "ReadTimeout" and so on.
    retry_causes: dict[str, int] = field(default_factory=dict)


class HorizonClient:
    def __init__(
        self,
        base_url: str = DEFAULT_URL,
        *,
        transport: httpx.BaseTransport | None = None,
        budget: int | None = None,
        max_bytes: int = 10_000_000,
        max_attempts: int = 6,
        timeout_seconds: int = 60,
        page_limit: int = PAGE_LIMIT,
        sleep: Callable[[int], None] = time.sleep,
    ) -> None:
        self.stats = Stats()
        self._budget = budget
        self._max_bytes = max_bytes
        self._max_attempts = max_attempts
        self._page_limit = page_limit
        self._sleep = sleep
        self._http = httpx.Client(
            base_url=base_url,
            transport=transport,
            timeout=timeout_seconds,
            follow_redirects=False,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )

    def close(self) -> None:
        self._http.close()

    # -- PoolSource ---------------------------------------------------------

    def server_info(self) -> Record:
        return self._object("/")

    def pools(self, cursor: str | None = None) -> Page:
        return self._page("/liquidity_pools", {}, cursor, "asc")

    def pool(self, pool_id: str) -> Record:
        return self._object(f"/liquidity_pools/{_checked(pool_id)}")

    def trades(
        self, pool_id: str, cursor: str | None = None, order: Order = "asc"
    ) -> Page:
        path = f"/liquidity_pools/{_checked(pool_id)}/trades"
        return self._page(path, {}, cursor, order)

    def operations(
        self, pool_id: str, cursor: str | None = None, order: Order = "asc"
    ) -> Page:
        path = f"/liquidity_pools/{_checked(pool_id)}/operations"
        return self._page(path, {}, cursor, order)

    def effects(
        self, pool_id: str, cursor: str | None = None, order: Order = "asc"
    ) -> Page:
        path = f"/liquidity_pools/{_checked(pool_id)}/effects"
        return self._page(path, {}, cursor, order)

    def holders(self, pool_id: str, cursor: str | None = None) -> Page:
        params = {"liquidity_pool": _checked(pool_id)}
        # Horizon returns every balance of every holder, so a full page can pass
        # the size limit. Ask for fewer accounts rather than raise the limit.
        limit = self._page_limit
        while True:
            try:
                return self._page("/accounts", params, cursor, "asc", limit)
            except ResponseTooLarge:
                if limit == 1:
                    raise
                limit = max(limit // 4, 1)

    def get_object(self, path: str, params: dict[str, str] | None = None) -> Record:
        """Any other resource, under the same limits. For recording and probes."""
        return self._object(path, params)

    # -- transport ----------------------------------------------------------

    def _page(
        self,
        path: str,
        params: dict[str, str],
        cursor: str | None,
        order: Order,
        limit: int | None = None,
    ) -> Page:
        query = {**params, "order": order, "limit": str(limit or self._page_limit)}
        if cursor is not None:
            query["cursor"] = cursor
        body = self._object(path, query)
        try:
            records = body["_embedded"]["records"]
            if not isinstance(records, list):
                raise TypeError("records is not a list")
            token = records[-1]["paging_token"] if records else None
        except (KeyError, TypeError) as error:
            raise HorizonError(f"not a page: {path}: {error!r}") from error
        # A server that repeats a cursor would otherwise be walked forever.
        if token is not None and (not isinstance(token, str) or token == cursor):
            raise HorizonError(f"paging did not advance: {path} at {cursor!r}")
        return Page(records, token)

    def _object(self, path: str, params: dict[str, str] | None = None) -> Record:
        raw = self._get(path, params or {})
        try:
            # Any JSON number with a fraction stays exact.
            body: Any = json.loads(raw, parse_float=Decimal)
        except ValueError as error:
            raise HorizonError(f"invalid JSON from {path}") from error
        if not isinstance(body, dict):
            raise HorizonError(f"expected an object from {path}")
        return body

    def _get(self, path: str, params: dict[str, str]) -> bytes:
        problem = "no attempt made"
        for attempt in range(self._max_attempts):
            if self._budget is not None and self.stats.requests >= self._budget:
                raise BudgetExceeded(f"request budget of {self._budget} used up")
            self.stats.requests += 1
            retry_after = None
            try:
                with self._http.stream("GET", path, params=params) as response:
                    if response.status_code == 200:
                        return self._read(response, path)
                    problem = f"HTTP {response.status_code}"
                    if response.status_code not in _RETRYABLE:
                        raise HorizonError(f"{problem} from {path}")
                    retry_after = response.headers.get("Retry-After")
            except httpx.TransportError as error:
                problem = type(error).__name__
            if attempt + 1 < self._max_attempts:
                self.stats.retries += 1
                causes = self.stats.retry_causes
                causes[problem] = causes.get(problem, 0) + 1
                self._sleep(_delay(attempt, retry_after))
        raise HorizonError(
            f"gave up on {path} after {self._max_attempts} attempts: {problem}"
        )

    def _read(self, response: httpx.Response, path: str) -> bytes:
        chunks = []
        size = 0
        for chunk in response.iter_bytes():
            size += len(chunk)
            if size > self._max_bytes:
                raise ResponseTooLarge(f"{path} exceeded {self._max_bytes} bytes")
            chunks.append(chunk)
        self.stats.bytes += size
        return b"".join(chunks)


def _checked(pool_id: str) -> str:
    # The id is placed in a URL path, so nothing but a pool id may pass.
    if not _POOL_ID.fullmatch(pool_id):
        raise ValueError(f"not a liquidity pool id: {pool_id!r}")
    return pool_id


def _delay(attempt: int, retry_after: str | None) -> int:
    """Whole seconds to wait before the next attempt."""
    if retry_after is not None and retry_after.isascii() and retry_after.isdigit():
        return min(int(retry_after), _MAX_DELAY_SECONDS)
    ceiling = min(1 << attempt, _MAX_DELAY_SECONDS)
    return ceiling + random.randrange(ceiling + 1)  # jitter
