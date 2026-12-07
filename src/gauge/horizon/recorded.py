"""A PoolSource that answers from recorded responses and never opens a socket.

It is the real client with its network swapped for a directory, so decoding,
paging and limits behave as they do live. A request nothing was recorded for is
an error, never an empty page.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx

from gauge.horizon.client import HorizonClient, HorizonError


class FixtureError(HorizonError):
    """A recorded response is missing or no longer matches its manifest."""


def _key(url: httpx.URL) -> tuple[str, tuple[tuple[str, str], ...]]:
    # `limit` is left out: it sets how much was recorded, not what was asked.
    params = sorted((k, v) for k, v in url.params.multi_items() if k != "limit")
    return url.path, tuple(params)


def verify(directory: Path) -> list[str]:
    """Every way the directory disagrees with its manifest. Empty means none."""
    files = json.loads((directory / "MANIFEST.json").read_text())["files"]
    problems = []
    for name, entry in sorted(files.items()):
        path = directory / name
        if not path.is_file():
            problems.append(f"{name}: listed in the manifest but missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            problems.append(f"{name}: sha256 differs from the manifest")
    for path in sorted(directory.glob("*.json")):
        if path.name != "MANIFEST.json" and path.name not in files:
            problems.append(f"{path.name}: not in the manifest")
    return problems


def recorded_client(directory: Path) -> HorizonClient:
    problems = verify(directory)
    if problems:
        raise FixtureError("; ".join(problems))
    files = json.loads((directory / "MANIFEST.json").read_text())["files"]
    bodies = {
        _key(httpx.URL(entry["url"])): (directory / name).read_bytes()
        for name, entry in files.items()
    }

    def replay(request: httpx.Request) -> httpx.Response:
        body = bodies.get(_key(request.url))
        if body is None:
            raise FixtureError(f"nothing recorded for {request.url}")
        return httpx.Response(200, content=body)

    return HorizonClient(transport=httpx.MockTransport(replay), max_attempts=1)
