"""Record the Horizon responses the offline tests run on.

    uv run python scripts/record_fixtures.py            # everything
    uv run python scripts/record_fixtures.py NAME ...   # only these files

Saves the exact response bytes under tests/fixtures/ and writes MANIFEST.json
with the URL, capture time, status and sha256 of each. The set is small and
named: change it deliberately, because every test of response shape rests on it.
Needs the network; tests never run it.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

from gauge.horizon.client import HorizonClient

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"

# native/USDC, the busy pool.
BUSY = "a468d41d8e9b8f3c7209651608b74b7db7ac9952dcae0cdf24871d1d9c7b0088"
# A pool and a cursor just before a known deposit (2026-12-06T20:53:03Z).
DEPOSIT_POOL = "36009c163d095cc05a20f415f9ae2709993c1430506931075376005ada4696d2"
DEPOSIT_CURSOR = "282869612721782785-0"
# A pool and a cursor just before a known withdrawal (2026-12-06T18:21:28Z).
WITHDRAW_POOL = "665b70e69a43cc8cbcef49888a8eab8455f5ab8995e8800a55418f1a2340b8af"
WITHDRAW_CURSOR = "282862096528494593-0"

# A pool and a cursor just before an operation that traded against it twice.
TWICE_POOL = "4ed8d49dd64134a2a19e8e2f0f035df095dfe6443a487af5018e6974a2065059"
TWICE_CURSOR = "282631190498164737-0"

USDC_ISSUER = "GA5ZSEJYB37JRC5AVCIA5MOP4RHTM335X2KGX3IHOJAPP5RE34K4KZVN"


class Recorder(httpx.BaseTransport):
    def __init__(self) -> None:
        self.inner = httpx.HTTPTransport()
        self.last: tuple[str, bytes] | None = None

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        response = self.inner.handle_request(request)
        body = response.read()  # decoded
        response.close()
        if response.status_code == 200:
            self.last = (str(request.url), body)
        headers = {
            k: v
            for k, v in response.headers.items()
            if k.lower() not in ("content-encoding", "content-length")
        }
        return httpx.Response(response.status_code, headers=headers, content=body)


def main() -> None:
    recorder = Recorder()
    client = HorizonClient(transport=recorder, page_limit=20, budget=60)
    # Horizon returns every balance of every holder, so holder pages are large.
    few = HorizonClient(transport=recorder, page_limit=3, budget=10)
    captures = {
        "root.json": lambda: client.server_info(),
        "pools_page.json": lambda: client.pools(),
        "pool_busy.json": lambda: client.pool(BUSY),
        "trades_busy.json": lambda: client.trades(BUSY, order="desc"),
        "operations_busy.json": lambda: client.operations(BUSY, order="desc"),
        "effects_busy.json": lambda: client.effects(BUSY, order="desc"),
        "effects_deposit.json": lambda: client.effects(DEPOSIT_POOL, DEPOSIT_CURSOR),
        "effects_withdraw.json": lambda: client.effects(WITHDRAW_POOL, WITHDRAW_CURSOR),
        "effects_twice.json": lambda: client.effects(TWICE_POOL, TWICE_CURSOR),
        "holders_page.json": lambda: few.holders(DEPOSIT_POOL),
        "trade_aggregations.json": lambda: client.get_object(
            "/trade_aggregations",
            {
                "base_asset_type": "native",
                "counter_asset_type": "credit_alphanum4",
                "counter_asset_code": "USDC",
                "counter_asset_issuer": USDC_ISSUER,
                "resolution": "3600000",
                "order": "desc",
                "limit": "24",
            },
        ),
    }
    FIXTURES.mkdir(parents=True, exist_ok=True)
    wanted = sys.argv[1:] or list(captures)
    # Recording a few files leaves the others and their manifest entries alone.
    files = {}
    if sys.argv[1:]:
        files = json.loads((FIXTURES / "MANIFEST.json").read_text())["files"]
    for name in wanted:
        captures[name]()
        assert recorder.last is not None
        url, body = recorder.last
        (FIXTURES / name).write_bytes(body)
        files[name] = {
            "url": url,
            "captured_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "status": 200,
            "sha256": hashlib.sha256(body).hexdigest(),
        }
        print(f"{name}: {len(body):,} bytes")
    manifest = {"files": files}
    (FIXTURES / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    requests = client.stats.requests + few.stats.requests
    retries = client.stats.retries + few.stats.retries
    print(f"{requests} requests, {retries} retries")


if __name__ == "__main__":
    main()
