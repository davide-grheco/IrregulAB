from io import StringIO

import pandas as pd
import pytest

from paneles.AntibodyPanel import AntibodyPanel
from paneles.antibody_set_finder import _reactivity_matches, smallest_matching_antibody_sets
from paneles.io import read_panel_list
from paneles.liss_procedure import apply_discard_rules
from paneles.model import Results, TestResult

# ── Helpers ───────────────────────────────────────────────────────────────────

ANTIGENS = ["D", "K", "k", "Lua", "Lub"]


def make_panel(rows, liss=None, enzyme=None, cold=None):
    n = len(rows)
    liss = liss or [None] * n
    enzyme = enzyme or [None] * n
    cold = cold or [None] * n
    return AntibodyPanel.from_dataframe(read_panel_list(rows, ANTIGENS, liss, enzyme, cold))


def read_panel(table_text, results):
    """Parse a space-separated panel string and attach LISS/ENZYME/COLD columns."""
    df = pd.read_csv(StringIO(table_text), sep=r"\s+", engine="python")
    df["LISS"] = pd.Series(results[0])
    df["ENZYME"] = pd.Series(results[1])
    df["COLD"] = pd.Series(results[2])
    return df


def nt_results(n):
    return [TestResult(None)] * n


# ── Unit tests ────────────────────────────────────────────────────────────────

class TestReactivityMatches:
    def test_empty_always_matches(self):
        obs = Results(liss=[], enzyme=[], cold=[])
        sim = Results(liss=[], enzyme=[], cold=[])
        assert _reactivity_matches(obs, sim)

    def test_matching_positivity(self):
        obs = Results(liss=[TestResult(2), TestResult(0)], enzyme=nt_results(2), cold=nt_results(2))
        sim = Results(liss=[TestResult(1), TestResult(0)], enzyme=nt_results(2), cold=nt_results(2))
        assert _reactivity_matches(obs, sim)

    def test_mismatched_positivity(self):
        obs = Results(liss=[TestResult(2), TestResult(0)], enzyme=nt_results(2), cold=nt_results(2))
        sim = Results(liss=[TestResult(0), TestResult(1)], enzyme=nt_results(2), cold=nt_results(2))
        assert not _reactivity_matches(obs, sim)

    def test_not_tested_rows_are_skipped(self):
        obs = Results(liss=[TestResult(None), TestResult(0)], enzyme=nt_results(2), cold=nt_results(2))
        sim = Results(liss=[TestResult(1),    TestResult(0)], enzyme=nt_results(2), cold=nt_results(2))
        assert _reactivity_matches(obs, sim)

    def test_length_mismatch_raises(self):
        obs = Results(liss=[TestResult(1)], enzyme=nt_results(1), cold=nt_results(1))
        sim = Results(liss=[TestResult(1), TestResult(0)], enzyme=nt_results(2), cold=nt_results(2))
        with pytest.raises(ValueError):
            _reactivity_matches(obs, sim)


class TestSmallestMatchingAntibodySets:
    def test_single_antibody_identified(self):
        panel = make_panel(
            [["0", "+", "0", "0", "0"],
             ["0", "0", "+", "0", "0"],
             ["+", "0", "0", "0", "0"]],
            liss=[2, 0, 0],
        )
        apply_discard_rules(panel)
        result = smallest_matching_antibody_sets(panel)
        assert len(result) == 1
        assert result[0] == ("K",)

    def test_empty_candidate_pool_returns_empty(self):
        panel = make_panel(
            [["+", "+", "0", "0", "0"],
             ["+", "+", "0", "0", "0"]],
            liss=[2, 2],
        )
        apply_discard_rules(panel)
        panel.discard_antigens(list(panel.antigens_to_assess))
        assert smallest_matching_antibody_sets(panel) == []

    def test_returns_smallest_set(self):
        panel = make_panel(
            [["+", "+", "0", "0", "0"],
             ["0", "0", "+", "0", "0"],
             ["+", "0", "0", "0", "0"]],
            liss=[2, 0, 0],
        )
        apply_discard_rules(panel)
        result = smallest_matching_antibody_sets(panel)
        assert all(len(combo) == 1 for combo in result)


# ── Real-world parametrized cases ─────────────────────────────────────────────

test_data = [
    [
        """D C E c e Cw K k Kpa Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Xga
+ + 0 0 + + 0 + 0 + 0 + 0 0 + + 0 + + + 0 0
+ + 0 0 + 0 + + 0 0 + 0 + 0 + + + 0 + + 0 0
+ 0 + + 0 0 0 + 0 + 0 + 0 0 + 0 + + + 0 0 +
0 + 0 + + 0 0 + 0 0 + + + + 0 0 0 + 0 + 0 0
0 0 + + + 0 0 + 0 0 + 0 + 0 + + + 0 0 + 0 +
0 0 0 + + 0 + 0 0 + 0 + 0 0 + + + 0 + + 0 +
0 0 0 + + 0 0 + 0 0 + 0 + + 0 0 + 0 + 0 0 +
+ 0 0 + + 0 0 + 0 0 0 + + 0 + + 0 + 0 + 0 +
0 0 0 + + 0 0 + 0 0 + + 0 0 0 0 0 + 0 + + +
0 0 0 + + 0 0 + 0 + 0 0 + 0 0 + + 0 + 0 0 +
0 0 0 + + 0 0 + + + 0 + + 0 + + + 0 + + 0 0""",
        [
            [1, 0, 1, 1, 1, 0, 0, 1, 1, 0, 0],
            [0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0],
            [1, 0, 1, 1, 1, 0, 0, 1, 1, 0, 0],
        ],
        [("E", "N")],
    ],
    [
        """D C E c e Cw K k Kpa Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Xga
+ + nt 0 + + 0 + 0 + 0 + 0 0 + + 0 + + + 0 0
+ + 0 0 + 0 + + 0 0 + 0 + 0 + + + 0 + + 0 0
+ 0 + + 0 0 0 + 0 + 0 + 0 0 + 0 + + + 0 0 +
0 + 0 + + 0 0 + 0 0 + + + + 0 0 0 + 0 + 0 0
0 0 + + + 0 0 + 0 0 + 0 + 0 + + + 0 0 + 0 nt
0 0 0 + + 0 + 0 0 + 0 + 0 0 + + + 0 + + 0 +
0 0 0 + + 0 0 + 0 0 + 0 + + 0 0 + 0 + 0 0 +
+ 0 0 + + 0 0 + 0 0 0 + + 0 + + 0 + 0 + 0 +
0 0 0 + + 0 0 + 0 0 + + 0 0 0 0 0 + 0 + + +
0 0 0 + + 0 0 + 0 + 0 0 + 0 0 + + 0 + 0 0 +
0 0 0 + + 0 0 + + + 0 + + 0 + + + 0 + + 0 0""",
        [
            [1, 0, 1, 1, 1, 0, 0, 1, 1, 0, 0],
            [0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0],
            [1, 0, 1, 1, 1, 0, 0, 1, 1, 0, 0],
        ],
        [("E", "N")],
    ],
    # Test dosis effect evaluation
    [
        """D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
+ + 0 0 + + 0 + 0 + nt nt + 0 0 + 0 + + + 0 0 + 0 + +
+ + 0 0 + 0 + + 0 + nt nt 0 + + 0 0 + + 0 + 0 + 0 + +
+ 0 + + 0 0 0 + 0 + nt nt + 0 + + 0 0 0 0 + + 0 0 + +
0 + 0 + + 0 0 + 0 + nt nt + + + + + 0 + 0 + 0 + 0 + +
0 0 + + + 0 0 + 0 + nt nt + + + + + 0 0 0 + + + 0 + +
0 0 0 + + 0 + + 0 + nt nt 0 + 0 + 0 + + + + + 0 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + + + 0 + 0 0 + 0 + + + +
+ 0 0 + + 0 0 + 0 + nt nt 0 0 + + + 0 + + 0 0 + 0 + +
0 0 0 + + 0 0 + 0 + nt nt + 0 + 0 + 0 0 + 0 + + 0 + +
0 0 0 + + 0 0 + 0 + nt nt + 0 0 + 0 0 + + 0 + 0 0 + +
0 0 0 + + 0 0 + + + nt nt 0 + + 0 + 0 + + 0 + 0 0 + +""",
        [
            [0, 4, 4, 0, 0, 4, 0, 0, 0, 0, 0],
            [0, 4, 4, 0, 0, 4, 0, 0, 0, 0, 0],
            [0, 4, 4, 0, 0, 4, 0, 0, 0, 0, 0],
        ],
        [("E", "K")],
    ],
    # Test cold enhanced
    [
        """D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
+ + 0 0 + + 0 + 0 + nt nt + 0 0 + 0 + + + 0 0 + 0 + +
+ + 0 0 + 0 + + 0 + nt nt 0 + + 0 0 + + 0 + 0 + 0 + +
+ 0 + + 0 0 0 + 0 + nt nt + 0 + + 0 0 0 0 + + 0 0 + +
0 + 0 + + 0 0 + 0 + nt nt + + + + + 0 + 0 + 0 + 0 + +
0 0 + + + 0 0 + 0 + nt nt + + + + + 0 0 0 + + + 0 + +
0 0 0 + + 0 + + 0 + nt nt 0 + 0 + 0 + + + + + 0 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + + + 0 + 0 0 + 0 + + + +
+ 0 0 + + 0 0 + 0 + nt nt 0 0 + + + 0 + + 0 0 + 0 + +
0 0 0 + + 0 0 + 0 + nt nt + 0 + 0 + 0 0 + 0 + + 0 + +
0 0 0 + + 0 0 + 0 + nt nt + 0 0 + 0 0 + + 0 + 0 0 + +
0 0 0 + + 0 0 + + + nt nt 0 + + 0 + 0 + + 0 + 0 0 + +""",
        [
            [1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0],
            [3, 3, 3, 0, 0, 0, 0, 3, 0, 0, 0],
            [1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0],
        ],
        [("D")],
    ],
]

test_ids = [f"expected={expected_combos}" for _, _, expected_combos in test_data]


@pytest.mark.parametrize(
    "table_text, results, expected_combos",
    test_data,
    ids=test_ids,
)
def test_find_minimum_combinations(table_text, results, expected_combos):
    df_raw = read_panel(table_text, results)

    panel = AntibodyPanel.from_dataframe(df_raw)

    combos = smallest_matching_antibody_sets(panel, min_k=1, max_k=3)

    actual_set = {frozenset(c) for c in combos}
    expected_set = {frozenset(c) for c in expected_combos}

    assert actual_set == expected_set
