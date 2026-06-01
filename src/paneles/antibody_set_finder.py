import itertools
from typing import Optional

from paneles.AntibodyPanel import AntibodyPanel
from paneles.PanelSimulator import simulate_panel_reactivity
from paneles.constants import (
    LISS_COLUMN,
    COLD_COLUMN,
    ENZYME_COLUMN,
    POTENTIATED,
)
from paneles.model import Results

def _check_candidate_set(
    args: tuple[list[str], Results, AntibodyPanel],
) -> tuple[str, ...] | None:
    candidate_antibodies, observed_reactivity, panel = args
    simulated_reactivity = simulate_panel_reactivity(panel, candidate_antibodies)
    return tuple(candidate_antibodies) if _reactivity_matches(observed_reactivity, simulated_reactivity) else None


def _reactivity_matches(
    observed_reactivity: Results,
    simulated_reactivity: Results,
) -> bool:
    """
    Return True if simulated and observed reactivity match under domain rules.

    Rules:
    1. Ignore undecidable rows (where either observed or simulated value is None).
    2. For each valid row in every assay:
       - The simulated and observed values must agree in terms of positivity.
    3. For potentiable assays (Enzyme and Cold only):
       - If the simulated value is POTENTIATED (2), then:
         • If LISS < 4, observed must be strictly greater than LISS.
         • If LISS == 4, observed must also be exactly 4.
       - If LISS is undecidable, skip the check for that row.
    """
    if len(observed_reactivity) == 0:
        return True

    if len(observed_reactivity) != len(simulated_reactivity):
        raise ValueError("Observed and simulated have different lengths")

    for obs_assay, sim_assay, assay in zip(
        observed_reactivity,
        simulated_reactivity,
        [LISS_COLUMN, ENZYME_COLUMN, COLD_COLUMN],
    ):
        for i in range(len(obs_assay)):
            obs_result = obs_assay[i]
            sim_result = sim_assay[i]
            liss = observed_reactivity.liss[i]

            if obs_result.not_tested() or sim_result.not_tested():
                continue

            relax_liss_check = (
                assay == LISS_COLUMN
                and (
                    observed_reactivity.enzyme[i].is_positive()
                    and simulated_reactivity.enzyme[i] == POTENTIATED
                )
                or (
                    observed_reactivity.cold[i].is_positive()
                    and simulated_reactivity.cold[i] == POTENTIATED
                )
            )

            if (
                not relax_liss_check
                and obs_result.is_positive() != sim_result.is_positive()
            ):
                return False

            if sim_result.value == POTENTIATED:
                if liss.not_tested():
                    continue
                if obs_result < liss:
                    return False
                if liss.is_maximum() and not obs_result.is_maximum():
                    return False

    return True


def smallest_matching_antibody_sets(
    panel: AntibodyPanel, min_k: int = 1, max_k: Optional[int] = None,
) -> list[tuple[str, ...]]:
    """
    Find the smallest antibody sets that, when simulated, exactly reproduce
    the observed LISS/Enzyme/Cold outcomes.

    Returns a list of tuples of antigen names.
    """
    candidate_antigens = tuple(panel.antigens_to_assess)
    max_k = max_k or len(panel.antigens_to_assess)

    for k in range(min_k, max_k + 1):
        args_iter = ((list(c), panel.results, panel) for c in itertools.combinations(candidate_antigens, k))
        valid_sets = [result for result in map(_check_candidate_set, args_iter) if result is not None]
        if valid_sets:
            return valid_sets

    return []
