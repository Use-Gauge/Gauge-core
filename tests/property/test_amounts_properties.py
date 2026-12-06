"""Properties of the amount parser, including on hostile input."""

from hypothesis import given, settings
from hypothesis import strategies as st

from gauge import amounts

ledger_stroops = st.integers(
    min_value=-amounts.MAX_STROOPS, max_value=amounts.MAX_STROOPS
)

# Strings that look nearly like amounts find more bugs than arbitrary unicode.
near_amounts = st.text(alphabet="0123456789.-+eE_, \n", max_size=30)


@given(ledger_stroops)
def test_every_ledger_amount_round_trips(stroops: int) -> None:
    text = amounts.format_stroops(stroops)
    assert amounts.parse(text, signed=True) == stroops


@settings(max_examples=1000)
@given(st.one_of(near_amounts, st.text(max_size=40)))
def test_any_string_is_either_refused_or_exact(text: str) -> None:
    try:
        stroops = amounts.parse(text, signed=True)
    except amounts.AmountError:
        return
    assert abs(stroops) <= amounts.MAX_STROOPS
    # Accepted text must mean exactly what was returned: only trailing zeros of
    # the fraction may differ from the canonical seven-place form.
    whole, _, fraction = text.partition(".")
    canonical_whole, _, canonical_fraction = amounts.format_stroops(stroops).partition(
        "."
    )
    assert fraction.ljust(7, "0") == canonical_fraction
    assert whole.lstrip("-") == canonical_whole.lstrip("-")
