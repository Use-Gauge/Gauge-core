"""Horizon amount strings become integer stroops, or are refused."""

import pytest

from gauge import amounts


@pytest.mark.parametrize(
    ("text", "stroops"),
    [
        ("0.0000137", 137),
        ("0", 0),
        ("1", 10_000_000),
        ("1.5", 15_000_000),
        ("2163392.7436475", 21_633_927_436_475),
        ("922337203685.4775807", 2**63 - 1),  # the largest amount the ledger holds
    ],
)
def test_parses_plain_decimal_strings(text: str, stroops: int) -> None:
    assert amounts.parse(text) == stroops


@pytest.mark.parametrize(
    "text",
    [
        "1e-5",
        "1,5",
        "0.00000001",  # eight places: finer than a stroop
        "922337203685.4775808",  # one stroop over int64
        "",
        " 1",
        "1\n",
        "+1",
        "1.",
        ".5",
        "01",
        "NaN",
        "Infinity",
        "1_000",
        "١",  # a digit, but not an ASCII one
    ],
)
def test_refuses_anything_else(text: str) -> None:
    with pytest.raises(amounts.AmountError):
        amounts.parse(text)


@pytest.mark.parametrize("value", [1.5, 1, None, b"1"])
def test_refuses_non_strings(value: object) -> None:
    with pytest.raises(TypeError):
        amounts.parse(value)  # type: ignore[arg-type]


@pytest.mark.parametrize("text", ["-1", "-0", "-0.0000001"])
def test_refuses_a_sign_unless_the_field_allows_it(text: str) -> None:
    with pytest.raises(amounts.AmountError):
        amounts.parse(text)


def test_signed_fields_can_be_negative() -> None:
    assert amounts.parse("-0.0000001", signed=True) == -1


@pytest.mark.parametrize(
    ("stroops", "text"),
    [
        (137, "0.0000137"),
        (0, "0.0000000"),
        (15_000_000, "1.5000000"),
        (-1, "-0.0000001"),
    ],
)
def test_formats_with_seven_places(stroops: int, text: str) -> None:
    assert amounts.format_stroops(stroops) == text
