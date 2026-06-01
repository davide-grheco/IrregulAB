from typing import Iterable

from paneles.AntibodyPanel import AntibodyPanel
from paneles.constants import (
    ENZYME_DESTROYABLE,
    ENZYME_POTENTIABLE,
    COLD_POTENTIABLE,
    LISS_COLUMN,
    ENZYME_COLUMN,
    COLD_COLUMN,
    POTENTIATED,
)
from paneles.model import TestResult, Results

NEGATIVE = 0
POSITIVE = 1

ASSAY_RULES: dict[str, tuple[set[str], set[str]]] = {
    LISS_COLUMN: (set(), set()),
    ENZYME_COLUMN: (set(ENZYME_DESTROYABLE), set(ENZYME_POTENTIABLE)),
    COLD_COLUMN: (set(), set(COLD_POTENTIABLE)),
}


def simulate_panel_reactivity(
    panel: AntibodyPanel, active_antibodies: Iterable[str]
) -> Results:
    """
    Forward-model the serological pattern that a set of *active_antibodies*
    would generate on an `AntibodyPanel`.

    The routine loops over every donor row and, for each assay
    (LISS, enzyme, cold), computes a synthetic `TestResult` according to
    three domain rules:

    1. **Baseline reactivity** –
       if the donor expresses an active antigen, the signal is
       **1** (`POSITIVE`).

    2. **Potentiation / destruction** –
       in enzyme or cold columns the signal is **2** (`POTENTIATED`)
       when the antigen belongs to the assay’s“potentiable” list, or suppressed altogether when the antigen
       is in the “destroyable” set.

    3. **Dose effect** –
       when the donor is homozygous (*dose effect detected*), the assay
       outcome is *undecidable* and recorded as `TestResult(None)`.

    A donor row that remains uninfluenced by any active antigen yields a
    **0** (`NEGATIVE`) result.

    Raises
    ------
    ValueError
        If *active_antibodies* contains names unknown to `panel`.
    """
    active_set = set(active_antibodies)

    results: dict[str, list[TestResult]] = {assay: [] for assay in ASSAY_RULES}

    for donor_id, _cell in enumerate(panel.cells):
        for assay in ASSAY_RULES:
            strength = _assay_strength(panel, donor_id, assay, active_set)
            results[assay].append(TestResult(strength))

    results = Results.from_mapping(results)

    return results


def _assay_strength(
    panel: AntibodyPanel,
    donor_id: int,
    assay: str,
    active: set[str],
) -> int | None:
    """
    Net reactivity for *one donor × one assay*.

    Undecidable (`None`) is returned **only if every expressed active
    antigen is homozygous** (dose effect). A single heterozygous
    positive overrides the undecidable outcome.

    Logic
    -----
    • Scan all active antigens (minus assay-specific *destroyable* set).
    • Track three flags while scanning:
        * any_pos           – saw at least one expressed antigen
        * any_pos_no_dose   – saw an expressed antigen *without* dose effect
        * any_potentiated   – saw a potentiable expressed antigen
    • Decide at end:
        - no positives                 ➜ NEGATIVE (0)
        - any_pos and not any_pos_no_dose ➜ None (undecidable)
        - potentiated present          ➜ POTENTIATED (2)
        - else                         ➜ POSITIVE (4)
    """
    destroyable, potentiable = ASSAY_RULES[assay]
    candidates = active if destroyable is None else active - destroyable

    expressed = list(
        ag
        for ag in candidates
        if panel.expresses_antigen(donor_id, ag, ignore_dose_effect=True)
    )

    if not expressed:
        return NEGATIVE

    any_pos_no_dose = any(not panel.has_dosis_effect(donor_id, ag) for ag in expressed)
    any_potentiated = any(ag in potentiable for ag in expressed)

    if not any_pos_no_dose:
        return None
    return POTENTIATED if any_potentiated else POSITIVE
