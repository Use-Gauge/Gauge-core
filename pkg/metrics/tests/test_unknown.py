import pytest

from gauge_metrics.unknown import Reason, Unknown


def test_unknown_carries_its_reason():
    assert Unknown(Reason.SINGLE_HOLDER).reason is Reason.SINGLE_HOLDER
    assert str(Unknown(Reason.POOL_DRAINED)) == "UNKNOWN(pool_drained)"


def test_unknown_cannot_be_used_as_a_truth_value():
    with pytest.raises(TypeError):
        bool(Unknown(Reason.SINGLE_HOLDER))


def test_reason_codes_match_the_documented_contract():
    documented = {
        "entry_basis_unrecoverable",
        "pool_drained",
        "holder_set_incomplete",
        "single_holder",
        "insufficient_observations",
        "input_not_recorded",
    }
    assert {r.value for r in Reason} == documented
