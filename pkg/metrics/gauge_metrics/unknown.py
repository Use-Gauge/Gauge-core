"""UNKNOWN: a metric that could not be computed, and why.

A missing value is not zero, and it is not a weaker number. This type cannot be
confused with either: it is not a ``Decimal``, it is falsy-free (there is no
``__bool__``, so ``if result:`` is a bug that fails loudly in review), and it
carries the reason a reader needs. The codes are the contract in
docs/metrics.md and docs/api/openapi.yaml.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Reason(StrEnum):
    ENTRY_BASIS_UNRECOVERABLE = "entry_basis_unrecoverable"
    POOL_DRAINED = "pool_drained"
    HOLDER_SET_INCOMPLETE = "holder_set_incomplete"
    SINGLE_HOLDER = "single_holder"
    INSUFFICIENT_OBSERVATIONS = "insufficient_observations"
    INPUT_NOT_RECORDED = "input_not_recorded"


@dataclass(frozen=True)
class Unknown:
    reason: Reason

    def __bool__(self) -> bool:  # pragma: no cover - the point is that it raises
        raise TypeError(
            "an Unknown has no truth value; test isinstance(x, Unknown) so that "
            "a missing metric cannot be treated as zero or as false"
        )

    def __str__(self) -> str:
        return f"UNKNOWN({self.reason.value})"
