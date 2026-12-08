"""The record of a run. It is written last, so a run without one is unfinished."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

NAME = "manifest.json"


def write(directory: Path, manifest: Mapping[str, Any]) -> None:
    text = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    (directory / NAME).write_text(text)


def read(directory: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((directory / NAME).read_text())
    return loaded


def verify(directory: Path) -> list[str]:
    """Every file that no longer matches what the manifest recorded."""
    problems = []
    for name, entry in sorted(read(directory)["files"].items()):
        path = directory / name
        if not path.is_file():
            problems.append(f"{name}: missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            problems.append(f"{name}: sha256 differs from the manifest")
    return problems
