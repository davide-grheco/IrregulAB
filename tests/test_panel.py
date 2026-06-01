import pytest

from paneles.io import read_panel_list
from paneles.AntibodyPanel import AntibodyPanel
from paneles.liss_procedure import (
    apply_discard_rules,
    apply_liss_rules,
    apply_enzyme_rules,
    mark_unassessable_antigens,
)

# Non-dosis-pair antigens to keep dose-effect logic out of basic tests.
ANTIGENS = ["D", "K", "k", "Lua", "Lub"]


def make_panel(rows, liss=None, enzyme=None, cold=None):
    n = len(rows)
    liss = liss or [None] * n
    enzyme = enzyme or [None] * n
    cold = cold or [None] * n
    return AntibodyPanel.from_dataframe(read_panel_list(rows, ANTIGENS, liss, enzyme, cold))


class TestAntibodyPanel:
    def test_basic_construction(self):
        panel = make_panel(
            [["+", "+", "0", "0", "0"],
             ["0", "0", "+", "0", "0"]],
            liss=[2, 0],
        )
        assert len(panel.cells) == 2
        assert frozenset(ANTIGENS) == panel.all_antigens_in_panel

    def test_antigens_to_assess_excludes_discarded(self):
        panel = make_panel([["+", "+", "0", "0", "0"]], liss=[2])
        panel.discard_antigens(["D"])
        assert "D" not in panel.antigens_to_assess

    def test_antigens_to_assess_excludes_unassessable(self):
        panel = make_panel([["+", "+", "0", "0", "0"]], liss=[2])
        panel.mark_unassessable_antigens(["K"])
        assert "K" not in panel.antigens_to_assess

    def test_undiscard_restores_antigen(self):
        panel = make_panel([["+", "+", "0", "0", "0"]], liss=[2])
        panel.discard_antigens(["D"])
        panel.undiscard_antigens(["D"])
        assert "D" in panel.antigens_to_assess

    def test_all_results_negative_true(self):
        panel = make_panel(
            [["+", "+", "0", "0", "0"],
             ["0", "0", "+", "0", "0"]],
            liss=[0, 0],
        )
        assert panel.all_results_negative()

    def test_all_results_negative_false(self):
        panel = make_panel(
            [["+", "+", "0", "0", "0"],
             ["0", "0", "+", "0", "0"]],
            liss=[2, 0],
        )
        assert not panel.all_results_negative()

    def test_all_results_negative_when_no_liss(self):
        panel = make_panel([["+", "+", "0", "0", "0"]])
        assert panel.all_results_negative()

    def test_mismatched_cell_antigen_sets_raises(self):
        from paneles.io import read_panel_list
        import pandas as pd
        from paneles.model import AntigenPresence
        from paneles.model import Cell, TestResult, Results

        cell_a = Cell(antigens={"D": AntigenPresence.POS, "K": AntigenPresence.NEG})
        cell_b = Cell(antigens={"D": AntigenPresence.POS, "k": AntigenPresence.NEG})
        results = Results.from_iterables([1, 0], [None, None], [None, None])
        with pytest.raises(ValueError):
            AntibodyPanel([cell_a, cell_b], results)


class TestLissRules:
    def test_antigen_in_negative_row_is_discarded(self):
        # D only in LISS=0 row → discarded; K only in LISS=2 row → kept
        panel = make_panel(
            [["0", "+", "0", "0", "0"],   # K+, LISS=2
             ["+", "0", "0", "0", "0"]],  # D+, LISS=0
            liss=[2, 0],
        )
        apply_liss_rules(panel)
        assert "D" in panel.discarded
        assert "K" not in panel.discarded

    def test_antigen_only_in_positive_rows_not_discarded(self):
        panel = make_panel(
            [["0", "+", "0", "0", "0"],   # K+, LISS=2
             ["0", "+", "0", "0", "0"]],  # K+, LISS=2
            liss=[2, 2],
        )
        apply_liss_rules(panel)
        assert "K" not in panel.discarded

    def test_mark_unassessable_ubiquitous_antigen(self):
        # D present in ALL rows → unassessable
        panel = make_panel(
            [["+", "+", "0", "0", "0"],
             ["+", "0", "+", "0", "0"]],
            liss=[2, 0],
        )
        mark_unassessable_antigens(panel)
        assert "D" in panel.unassessable_antigens

    def test_mark_unassessable_never_tested_antigen(self):
        # Lub is nt in all rows → unassessable
        panel = make_panel(
            [["+", "+", "0", "0", "nt"],
             ["+", "0", "+", "0", "nt"]],
            liss=[2, 0],
        )
        mark_unassessable_antigens(panel)
        assert "Lub" in panel.unassessable_antigens

    def test_full_discard_rules_no_liss(self):
        # No LISS provided → liss rules skipped, nothing discarded by liss
        panel = make_panel(
            [["+", "+", "0", "0", "0"],
             ["0", "0", "+", "0", "0"]],
        )
        apply_discard_rules(panel)
        assert len(panel.discarded) == 0


