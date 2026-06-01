import pytest
import pandas as pd

from paneles.model import AntigenPresence, TestResult, Results


class TestAntigenPresence:
    def test_from_int(self):
        assert AntigenPresence.from_value(1) == AntigenPresence.POS
        assert AntigenPresence.from_value(0) == AntigenPresence.NEG
        assert AntigenPresence.from_value(-1) == AntigenPresence.NT

    def test_from_string(self):
        assert AntigenPresence.from_value("+") == AntigenPresence.POS
        assert AntigenPresence.from_value("+w") == AntigenPresence.POS
        assert AntigenPresence.from_value("+ w") == AntigenPresence.POS
        assert AntigenPresence.from_value("0") == AntigenPresence.NEG
        assert AntigenPresence.from_value("-") == AntigenPresence.NEG
        assert AntigenPresence.from_value("nt") == AntigenPresence.NT
        assert AntigenPresence.from_value("") == AntigenPresence.NT

    def test_from_none(self):
        assert AntigenPresence.from_value(None) == AntigenPresence.NT
        assert AntigenPresence.from_value(pd.NA) == AntigenPresence.NT
        assert AntigenPresence.from_value(float("nan")) == AntigenPresence.NT

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            AntigenPresence.from_value("invalid")
        with pytest.raises(ValueError):
            AntigenPresence.from_value("++")


class TestTestResult:
    def test_is_positive(self):
        assert TestResult(1).is_positive()
        assert TestResult(4).is_positive()
        assert not TestResult(0).is_positive()

    def test_not_tested(self):
        assert TestResult(None).not_tested()
        assert not TestResult(0).not_tested()

    def test_is_maximum(self):
        assert TestResult(4).is_maximum()
        assert not TestResult(3).is_maximum()
        assert not TestResult(None).is_maximum()

    def test_equality(self):
        assert TestResult(2) == TestResult(2)
        assert TestResult(2) == 2
        assert not (TestResult(2) == TestResult(3))

    def test_ordering(self):
        assert TestResult(2) > TestResult(1)
        assert TestResult(1) < TestResult(2)
        assert TestResult(2) >= TestResult(2)
        assert TestResult(2) <= TestResult(2)

    def test_none_comparisons_always_false(self):
        assert not (TestResult(None) == TestResult(None))
        assert not (TestResult(None) > TestResult(1))
        assert not (TestResult(None) < TestResult(1))
        assert not (TestResult(1) == TestResult(None))

    def test_float_coercion(self):
        assert TestResult(2.0).value == 2

    def test_non_integer_float_raises(self):
        with pytest.raises(ValueError):
            TestResult(2.5)

    def test_out_of_range_raises(self):
        with pytest.raises(ValueError):
            TestResult(5)
        with pytest.raises(ValueError):
            TestResult(-1)

    def test_nested_test_result_unwrapped(self):
        assert TestResult(TestResult(3)).value == 3

    def test_nan_becomes_none(self):
        assert TestResult(float("nan")).value is None


class TestResults:
    def test_length_mismatch_raises(self):
        with pytest.raises(ValueError):
            Results(
                liss=[TestResult(0), TestResult(1)],
                enzyme=[TestResult(0)],
                cold=[TestResult(0), TestResult(1)],
            )

    def test_len(self):
        r = Results(
            liss=[TestResult(0), TestResult(1)],
            enzyme=[TestResult(0), TestResult(0)],
            cold=[TestResult(None), TestResult(None)],
        )
        assert len(r) == 2

    def test_iter_yields_three_lists(self):
        r = Results(
            liss=[TestResult(1)],
            enzyme=[TestResult(0)],
            cold=[TestResult(None)],
        )
        assert len(list(r)) == 3

    def test_from_iterables(self):
        r = Results.from_iterables([1, 0], [None, None], [None, None])
        assert r.liss[0] == TestResult(1)
        assert r.liss[1] == TestResult(0)
