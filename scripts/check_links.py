"""Fail on a relative Markdown link that points at nothing.

Only files tracked by git are read, and only relative links are checked: an
external URL would make the result depend on the network and on other people's
servers.

    python3 scripts/check_links.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"^```.*?^```", re.M | re.S)


def broken_links(root: Path, files: list[str]) -> list[tuple[str, str]]:
    out = []
    for name in files:
        text = FENCE.sub("", (root / name).read_text(encoding="utf-8"))
        for target in LINK.findall(text):
            if "://" in target or target.startswith(("mailto:", "#")):
                continue
            path = target.split("#", 1)[0]
            if not ((root / name).parent / path).exists():
                out.append((name, target))
    return out


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    files = subprocess.check_output(
        ["git", "-C", str(root), "ls-files", "*.md"], text=True
    ).splitlines()
    broken = broken_links(root, files)
    for name, target in broken:
        print(f"{name}: broken link {target}")
    print(f"{len(files)} files checked, {len(broken)} broken links")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
