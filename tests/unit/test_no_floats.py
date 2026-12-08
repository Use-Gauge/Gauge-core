"""No binary floating point anywhere in src/gauge, with one named exemption.

An AST walk rather than a grep, so that a comment explaining the rule does not
trip it and ``x * 0.5`` does not slip past it.
"""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src" / "gauge"

# Log returns and a standard deviation have no exact decimal form. This is the
# only module allowed to use floats, and it does not exist until M3.
EXEMPT = {"metrics/volatility.py"}

BANNED_MODULES = {"math", "cmath", "statistics", "numpy"}


def float_uses(source: str) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Constant) and type(node.value) is float:
            found.append(f"line {node.lineno}: float literal {node.value!r}")
        elif isinstance(node, ast.Name) and node.id == "float":
            found.append(f"line {node.lineno}: the name float")
        elif isinstance(node, ast.Import | ast.ImportFrom):
            names = (
                [node.module or ""]
                if isinstance(node, ast.ImportFrom)
                else [alias.name for alias in node.names]
            )
            for name in names:
                if name.split(".")[0] in BANNED_MODULES:
                    found.append(f"line {node.lineno}: import of {name}")
    return found


@pytest.mark.parametrize(
    "path",
    sorted(SRC.rglob("*.py")),
    ids=lambda p: str(p.relative_to(SRC)),
)
def test_module_uses_no_floats(path: Path) -> None:
    if str(path.relative_to(SRC)) in EXEMPT:
        pytest.skip("the declared statistical module")
    assert float_uses(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    "source",
    ["x = 0.5", "float('1')", "import math", "from numpy import array", "y: float"],
)
def test_the_check_notices(source: str) -> None:
    assert float_uses(source)


def test_the_check_ignores_comments_and_strings() -> None:
    assert float_uses('"""never float"""\n# float64\nx = "0.5"') == []
