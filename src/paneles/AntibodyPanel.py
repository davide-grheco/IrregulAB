from __future__ import annotations

import itertools
from typing import Iterable, Sequence

import pandas as pd

from paneles.constants import (
    DOSIS_PAIRS,
    LISS_COLUMN,
    ENZYME_COLUMN,
    COLD_COLUMN,
)
from paneles.model import (
    AntigenPresence,
    TestResult,
    Cell,
    Results,
)


class AntibodyPanel:
    def __init__(
        self,
        cells: list[Cell],
        results: Results,
        identification_number: str | None = None,
    ):
        if len(cells) != len(results):
            raise ValueError("Cells and result vectors are not aligned in length")

        if not cells:
            raise ValueError("Panel needs at least one cell")

        self._validate_cells(cells)

        self.all_antigens_in_panel: frozenset[str] = frozenset(cells[0].antigens)
        self.cells = cells
        self.results = results
        self.identification_number = identification_number

        self.unassessable_antigens: set[str] = set()
        self.discarded: set[str] = set()
        self.negative: set[str] = set()
        self.suspected: set[str] = set()

    @staticmethod
    def _validate_cells(cells) -> None:
        """Validates that in a list of cells all of them have the same antigens."""
        reference: frozenset[str] = frozenset(cells[0].antigens)
        for idx, c in enumerate(cells, start=1):
            curr = frozenset(c.antigens)
            if curr != reference:
                diff = reference.symmetric_difference(curr)
                raise ValueError(
                    f"Cell #{idx} has a different antigen set: {sorted(diff)}"
                )

    @classmethod
    def from_dataframe(
        cls, df: pd.DataFrame, identification_number: str | None = None
    ) -> "AntibodyPanel":
        method_cols = {LISS_COLUMN, ENZYME_COLUMN, COLD_COLUMN}
        antigen_cols = [c for c in df.columns if c not in method_cols]
        cells: list[Cell] = []
        liss: list[TestResult] = []
        enzyme: list[TestResult] = []
        cold: list[TestResult] = []

        for _, row in df.iterrows():
            cells.append(
                Cell(
                    antigens={
                        c: AntigenPresence.from_value(row[c]) for c in antigen_cols
                    }
                )
            )
            liss.append(
                TestResult(row[LISS_COLUMN]) if LISS_COLUMN in row else TestResult(None)
            )
            enzyme.append(
                TestResult(row[ENZYME_COLUMN])
                if ENZYME_COLUMN in row
                else TestResult(None)
            )
            cold.append(
                TestResult(row[COLD_COLUMN]) if COLD_COLUMN in row else TestResult(None)
            )
        results = Results.from_iterables(liss, enzyme, cold)
        return cls(cells, results, identification_number=identification_number)

    def _validate_antigen_names(self, names: Iterable[str]) -> None:
        """Raise if any supplied antigen is unknown to this panel."""
        unknown = set(names) - self.all_antigens_in_panel
        if unknown:
            raise ValueError(f"Unknown antigen(s): {', '.join(sorted(unknown))}")

    def discard_antigens(self, antigens: Iterable[str]) -> None:
        """Exclude antigens from further analysis."""
        self._validate_antigen_names(antigens)
        self.discarded.update(antigens)

    def undiscard_antigens(self, antigens: Iterable[str]) -> None:
        """Re-include previously discarded antigens."""
        self.discarded.difference_update(antigens)

    def mark_negative_antigens(self, antigens: Iterable[str]) -> None:
        """Register antigens that are serologically NEG in the patient."""
        self._validate_antigen_names(antigens)
        self.negative.difference_update(antigens)

    def suspect_antigen(self, antigen: str | Iterable[str]):
        """Mark antigens as positively identified (The antibody is present)."""
        self._validate_antigen_names(antigen)
        self.suspected.update(antigen)

    def get_suspect_antigens(self):
        return self.suspected - self.discarded

    def mark_unassessable_antigens(self, antigens: list[str]):
        """Mark antigens as unassessable (cannot be ruled in or out)."""
        self._validate_antigen_names(antigens)
        self.unassessable_antigens.update(antigens)

    @property
    def antigens_to_assess(self) -> list[str]:
        """
        Returns the list of antigens that are neither discarded nor unassessable.
        Always recomputed from current state.
        """
        excluded = self.discarded | self.unassessable_antigens | self.negative
        return [ag for ag in self.all_antigens_in_panel if ag not in excluded]

    def expresses_antigen(
        self,
        donor_id: int,
        antigen: str,
        ignore_dose_effect: bool = True,
    ) -> bool:
        """
        Return True if the donor expresses the given antigen, considering dose effect.

        A positive reaction is filtered out when all the following hold:
        1. ``ignore_dose_effect`` is *True* (default).
        2. *antigen* belongs to a known homozygous-dose pair (see ``DOSIS_PAIRS``).
        3. The paired antigen in that donor row is **POS** or **NT**, indicating likely homozygosity.
        In every other situation a POS reading is accepted.

        Raises
        ------
        IndexError
            If *donor_id* is outside ``range(len(self.cells))``.
        ValueError
            If *antigen* is not part of the panel’s antigen universe.
        """
        if not (0 <= donor_id < len(self.cells)):
            raise IndexError(f"donor_id={donor_id} is out of bounds")
        self._validate_antigen_names([antigen])

        cell = self.cells[donor_id]
        is_pos = cell.antigens.get(antigen, AntigenPresence.NT) is AntigenPresence.POS
        if not is_pos:
            return False

        if not ignore_dose_effect and self.has_dosis_effect(donor_id, antigen):
            return False

        return True

    def antigens_present_in_donor(
        self,
        donor_id: int,
        antigens_to_evaluate: Iterable[str] | None = None,
        ignore_dose_effect: bool = True,
    ) -> list[str]:
        """
        Return a list of antigens present (POS) in the specified donor.

        If *antigens_to_evaluate* is None, the full antigen universe of the panel is scanned.
        Dose filtering follows the same semantics as ``expresses_antigen``.

        Raises
        ------
        IndexError
            When *donor_id* is out of bounds.
        ValueError
            If *antigens_to_evaluate* contains unknown names.
        """
        antigens_to_evaluate = antigens_to_evaluate or self.all_antigens_in_panel
        self._validate_antigen_names(antigens_to_evaluate)

        return [
            ag
            for ag in antigens_to_evaluate
            if self.expresses_antigen(
                donor_id, ag, ignore_dose_effect=ignore_dose_effect
            )
        ]

    def get_antigen_matrix(self, antigens: Iterable[str] | None = None) -> pd.DataFrame:
        """
        Return a DataFrame of antigen presence for all cells (n_cells × n_antigens).
        Each entry is an AntigenPresence enum.
        """
        antigens = antigens or self.antigens_to_assess
        return pd.DataFrame(
            [
                [c.antigens.get(a, AntigenPresence.NT) for a in antigens]
                for c in self.cells
            ],
            columns=antigens,
        )

    def has_dosis_effect(self, cell_idx: int, antigen: str) -> bool:
        """
        Return True if the donor is likely heterozygous for the given antigen.
        True  → antigen is POS and the paired antigen is NT or POS.
        False → all other cases (including unpaired antigens).
        """
        self._validate_antigen_names([antigen])
        cell = self.cells[cell_idx]

        pair = next(
            (b if antigen == a else a for a, b in DOSIS_PAIRS if antigen in (a, b)),
            None,
        )
        val = cell.antigens.get(antigen, AntigenPresence.NT)
        pair_val = cell.antigens.get(pair, AntigenPresence.NT) if pair else None

        return val is AntigenPresence.POS and pair_val in {
            AntigenPresence.POS,
            AntigenPresence.NT,
        }

    def get_liss(self) -> Sequence[TestResult]:
        """Return LISS column."""
        return self.results.liss

    def get_enzyme(self) -> Sequence[TestResult]:
        """Return ENZYME column."""
        return self.results.enzyme

    def get_cold(self) -> Sequence[TestResult]:
        """Return COLD column."""
        return self.results.cold

    def all_results_negative(self) -> bool:
        all_results = itertools.chain(
            self.get_liss(), self.get_enzyme(), self.get_cold()
        )
        filtered = [tr for tr in all_results if tr.value is not None]
        if not filtered:
            return True
        return all(tr == 0 for tr in filtered)

    def antigens_present_in_all(self) -> list[str]:
        """
        Antigens that are present (POS) in every cell of the panel.
        """
        return [
            ag
            for ag in self.all_antigens_in_panel
            if all(c.antigens.get(ag) is AntigenPresence.POS for c in self.cells)
        ]

    def antigens_not_tested(self) -> list[str]:
        """
        Return list of antigens that are 'nt' (not tested) in all donors.
        """
        return [
            ag
            for ag in self.all_antigens_in_panel
            if all(c.antigens.get(ag) is AntigenPresence.NT for c in self.cells)
        ]
