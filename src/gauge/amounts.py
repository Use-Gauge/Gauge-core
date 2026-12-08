"""Exact amounts.

The ledger holds every amount as a signed 64-bit count of stroops (1e-7 of a
unit), and Horizon writes it as a decimal string. This module is the only place
that string becomes a number, and the number is an ``int``. Nothing here, or
anywhere downstream of it, passes an amount through a float.

Parsing is deliberately narrow. ``int`` and ``Decimal`` both accept things the
ledger never writes (signs, spaces, underscores, exponents, non-ASCII digits),
and a lenient parser turns a malformed upstream response into a believable
amount. Anything but the plain form is refused.
"""

from __future__ import annotations

import re

SCALE = 7
STROOPS_PER_UNIT = 10_000_000  # 10**SCALE, written out so its type is int
MAX_STROOPS = 9_223_372_036_854_775_807  # int64

# [0-9] rather than \d, which also matches non-ASCII digits.
_PLAIN = re.compile(r"(-?)(0|[1-9][0-9]*)(?:\.([0-9]{1,7}))?")


class AmountError(ValueError):
    """A string that is not an amount the ledger could have written."""


def parse(text: str, *, signed: bool = False) -> int:
    """Return ``text`` as a count of stroops.

    ``signed`` is for the few fields that can be negative. Everywhere else a
    minus sign, including ``-0``, is an error.

    >>> parse("0.0000137")
    137
    """
    if not isinstance(text, str):
        raise TypeError(f"amount must be a str, not {type(text).__name__}")
    match = _PLAIN.fullmatch(text)
    if match is None:
        raise AmountError(f"not a plain decimal with at most {SCALE} places: {text!r}")
    sign, whole, fraction = match.groups()
    if sign and not signed:
        raise AmountError(f"negative amount in an unsigned field: {text!r}")
    # Integer arithmetic only: pad the fraction to seven digits and add.
    stroops = int(whole) * STROOPS_PER_UNIT + int((fraction or "").ljust(SCALE, "0"))
    if stroops > MAX_STROOPS:
        raise AmountError(f"larger than the ledger can hold: {text!r}")
    return -stroops if sign else stroops


def format_stroops(stroops: int) -> str:
    """Write a count of stroops the way Horizon does, with seven places.

    >>> format_stroops(137)
    '0.0000137'
    """
    whole, fraction = divmod(abs(stroops), STROOPS_PER_UNIT)
    sign = "-" if stroops < 0 else ""
    return f"{sign}{whole}.{fraction:07d}"
