"""The CI files are part of the attack surface (threat model T-G10).

Text checks rather than a YAML parse, so that no dependency is needed and a
violation hidden in an unusual structure is still a line that matches.
"""

import re
from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"
FILES = sorted([*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")])

USES = re.compile(r"^\s*(?:-\s*)?uses:\s*(\S+)", re.M)
PINNED = re.compile(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}")


def unpinned_actions(text: str) -> list[str]:
    return [ref for ref in USES.findall(text) if not PINNED.fullmatch(ref)]


def code_lines(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )


def test_there_is_a_workflow_to_check() -> None:
    assert FILES


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_every_action_is_pinned_to_a_commit(path: Path) -> None:
    assert unpinned_actions(path.read_text()) == []


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_no_privileged_trigger_and_no_secrets(path: Path) -> None:
    text = code_lines(path.read_text())
    # pull_request_target runs a fork's change with the base repository's token.
    assert "pull_request_target" not in text
    assert "secrets." not in text


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_the_token_can_only_read(path: Path) -> None:
    text = code_lines(path.read_text())
    assert re.search(r"^permissions:\n  contents: read\n", text, re.M)
    assert not re.search(r":\s*write(-all)?\s*$", text, re.M)


@pytest.mark.parametrize(
    "line",
    ["- uses: actions/checkout@v5", "uses: a/b@main", "- uses: a/b@0123abc"],
)
def test_the_pin_check_notices(line: str) -> None:
    assert unpinned_actions(line)
