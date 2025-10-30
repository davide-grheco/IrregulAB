import numpy as np
import pytest

from paneles.model import AntigenPresence, TestResult


@pytest.mark.parametrize(
    "input_value, expected",
    [
        ("+", AntigenPresence.POS),
        ("0", AntigenPresence.NEG),
        ("nt", AntigenPresence.NT),
        (None, AntigenPresence.NT),
        (np.nan, AntigenPresence.NT),
        ("positive", AntigenPresence.POS),
        ("neg", AntigenPresence.NEG),
        ("", AntigenPresence.NT),
        (1, AntigenPresence.POS),
        (0, AntigenPresence.NEG),
        (-1, AntigenPresence.NT),
    ],
)
def test_str_to_antigen_presence(input_value, expected):
    assert AntigenPresence.from_value(input_value) == expected


def test_result_not_tested():
    result = TestResult(None)

    assert result.not_tested()
    assert not result.is_positive()

    result = TestResult(0)
    assert not result.not_tested()

    result = TestResult(4)
    assert not result.not_tested()


@pytest.mark.parametrize("value", ["maybe", -2, 0.5, 1.5, 4])
def test_str_to_antigen_presence_invalid(value):
    with pytest.raises(ValueError):
        AntigenPresence.from_value(value)
