from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from paneles.model import TestResult


@pytest.mark.parametrize("value", [0, 1, 2, 3, 4, None])
def test_accepts_valid_values(value):
    """Int in range 0-4 and None are accepted unchanged."""
    tr = TestResult(value)
    assert tr.value == value


def test_float_integer_is_coerced_to_int():
    """Integer-like floats become plain ints."""
    tr = TestResult(3.0)
    assert tr.value == 3
    assert isinstance(tr.value, int)


def test_wrapping_another_TestResult_unwraps_value():
    inner = TestResult(2)
    outer = TestResult(inner)
    assert outer.value == 2


@pytest.mark.parametrize("bad_float", [0.5, 2.5, 4.2])
def test_rejects_noninteger_floats(bad_float):
    with pytest.raises(ValueError):
        TestResult(bad_float)


@pytest.mark.parametrize("out_of_range", [-1, 5, 99])
def test_rejects_out_of_range_ints(out_of_range):
    with pytest.raises(ValueError):
        TestResult(out_of_range)


def test_equality_with_same_numeric_value():
    assert TestResult(2) == TestResult(2)
    assert TestResult(2) == 2
    assert TestResult(2) == 2.0


def test_equality_returns_false_when_any_side_is_none():
    assert TestResult(None) != TestResult(None)
    assert TestResult(1) != TestResult(None)
    assert TestResult(np.nan) != TestResult(None)
    assert TestResult(pd.NA) != TestResult(None)
    assert TestResult(math.nan) != TestResult(None)
    assert TestResult(None) != 0


def test_equality_with_unsupported_type_is_false():
    assert TestResult(2) != "two"


def test_ordering():
    assert TestResult(1) < TestResult(3)
    assert TestResult(4) > 2
    assert TestResult(2) <= 2
    assert TestResult(2) >= TestResult(1)


def test_comparison_with_none_is_always_false():
    assert not (TestResult(None) < 1)
    assert not (TestResult(None) > 1)
    assert not (TestResult(1) > TestResult(None))


@pytest.mark.parametrize("op", ["<", ">", "<=", ">="])
def test_comparing_to_unsupported_type_raises(op):
    lhs = TestResult(1)
    rhs = object()

    with pytest.raises(TypeError):
        eval(f"lhs {op} rhs")
