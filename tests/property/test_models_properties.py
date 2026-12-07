"""Whatever upstream sends, a decoder returns a record or raises DecodeError."""

import contextlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from hypothesis import given
from hypothesis import strategies as st

from gauge.horizon import models

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def load(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text())


def first(name: str, prefix: str = "") -> Any:
    records = load(name)["_embedded"]["records"]
    return next(r for r in records if str(r.get("type", "")).startswith(prefix))


SAMPLES: list[tuple[Callable[[Any], object], Any]] = [
    (models.decode_pool, load("pool_busy")),
    (models.decode_trade, first("trades_busy")),
    (models.decode_effect, first("effects_deposit", "liquidity_pool_")),
    (models.decode_effect, first("effects_withdraw", "liquidity_pool_")),
    (lambda r: models.decode_holder(r, "0" * 64), first("holders_page")),
    (models.decode_server_info, load("root")),
]

junk = st.recursive(
    st.none() | st.booleans() | st.integers() | st.text(max_size=20),
    lambda inner: (
        st.lists(inner, max_size=3)
        | st.dictionaries(st.text(max_size=8), inner, max_size=3)
    ),
    max_leaves=6,
)


def paths(value: Any, prefix: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    items: list[tuple[Any, Any]] = []
    if isinstance(value, dict):
        items = list(value.items())
    elif isinstance(value, list):
        items = list(enumerate(value))
    found = []
    for key, child in items:
        found.append((*prefix, key))
        found += paths(child, (*prefix, key))
    return found


@given(st.data())
def test_one_replaced_or_removed_field_never_escapes_as_another_error(
    data: st.DataObject,
) -> None:
    decode, sample = data.draw(st.sampled_from(SAMPLES))
    record = json.loads(json.dumps(sample))
    path = data.draw(st.sampled_from(paths(record)))
    parent = record
    for key in path[:-1]:
        parent = parent[key]
    if data.draw(st.booleans()):
        del parent[path[-1]]
    else:
        parent[path[-1]] = data.draw(junk)
    with contextlib.suppress(models.DecodeError):
        decode(record)


@given(st.sampled_from(SAMPLES), junk)
def test_a_record_that_is_not_the_right_shape_at_all(
    sample: tuple[Callable[[Any], object], Any], value: object
) -> None:
    with contextlib.suppress(models.DecodeError):
        sample[0](value)
