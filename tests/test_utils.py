from paneles.model import TestResult
from paneles.utils import (
    has_full_coverage,
    indices_matching,
    indices_where_zero,
    is_combo_subset,
    is_valid_reaction_result,
)


class TestIsValidReactionResult:
    def test_none_input(self):
        # None means "no results provided at all" → invalid
        assert not is_valid_reaction_result(None)

    def test_list_of_test_results_is_valid(self):
        # TestResult objects are never None themselves; individual
        # not-tested values are handled downstream by each algorithm
        assert is_valid_reaction_result([TestResult(None), TestResult(None)])
        assert is_valid_reaction_result([TestResult(1), TestResult(None)])

    def test_all_valid(self):
        assert is_valid_reaction_result([TestResult(0), TestResult(2)])

    def test_empty_list(self):
        assert is_valid_reaction_result([])


class TestIndicesWhereZero:
    def test_basic(self):
        assert list(
            indices_where_zero([TestResult(0), TestResult(1), TestResult(0)])
        ) == [0, 2]

    def test_none_is_not_zero(self):
        assert list(indices_where_zero([TestResult(None), TestResult(0)])) == [1]

    def test_all_positive(self):
        assert list(indices_where_zero([TestResult(1), TestResult(2)])) == []


class TestIndicesMatching:
    def test_basic(self):
        a = [TestResult(2), TestResult(0), TestResult(1)]
        b = [TestResult(1), TestResult(0), TestResult(1)]
        assert list(indices_matching(lambda x, y: x > y, a, b)) == [0]

    def test_no_matches(self):
        a = [TestResult(0), TestResult(0)]
        b = [TestResult(1), TestResult(1)]
        assert list(indices_matching(lambda x, y: x > y, a, b)) == []


class TestIsComboSubset:
    def test_is_subset(self):
        assert is_combo_subset({"K", "D"}, [["K"], ["D", "K"]])

    def test_not_subset(self):
        assert not is_combo_subset({"K"}, [["D"]])

    def test_empty_true_set_with_empty_combos(self):
        assert is_combo_subset(set(), [[], []])

    def test_empty_combo_list_returns_false(self):
        assert not is_combo_subset({"K"}, [])


class TestHasFullCoverage:
    def test_covered(self):
        assert has_full_coverage({"K", "D"}, {"K", "D", "E"})

    def test_exact_match(self):
        assert has_full_coverage({"K"}, {"K"})

    def test_not_covered(self):
        assert not has_full_coverage({"K", "D"}, {"K"})

    def test_empty_true_set(self):
        assert has_full_coverage(set(), {"K", "D"})
