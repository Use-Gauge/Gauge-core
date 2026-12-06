import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_links.py"
spec = importlib.util.spec_from_file_location("check_links", SCRIPT)
assert spec and spec.loader
check_links = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_links)


def test_reports_only_relative_links_that_resolve_to_nothing(tmp_path: Path) -> None:
    (tmp_path / "there.md").write_text("x")
    (tmp_path / "doc.md").write_text(
        "[ok](there.md) [anchor](there.md#a) [web](https://example.org/x) [self](#b)\n"
        "[gone](missing.md)\n"
        "```\n[in a code block](also-missing.md)\n```\n"
    )
    assert check_links.broken_links(tmp_path, ["doc.md"]) == [("doc.md", "missing.md")]
