import itertools
import math
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from typing import Optional, Sequence

from paneles.AntibodyPanel import AntibodyPanel
from paneles.PanelSimulator import simulate_panel_reactivity
from paneles.constants import (
    LISS_COLUMN,
    COLD_COLUMN,
    ENZYME_COLUMN,
    VARIABLE_EXPRESSION_ANTIGENS,
)
from paneles.model import TestResult, Results

POTENTIATED = 2
ASSAYS = (LISS_COLUMN, ENZYME_COLUMN, COLD_COLUMN)
POTENTIABLE = {ENZYME_COLUMN, COLD_COLUMN}


def _check_candidate_set(
    args: tuple[
        list[str],
        Results,
        AntibodyPanel,
    ],
) -> tuple[str, ...] | None:
    """
    Return the candidate antibody set as a tuple if its simulated reactivity matches the observed reactivity.
    Otherwise, return None.
    """
    candidate_antibodies, observed_reactivity, panel = args
    simulated_reactivity = simulate_panel_reactivity(panel, candidate_antibodies)

    match_successful = _reactivity_matches(observed_reactivity, simulated_reactivity)
    return tuple(candidate_antibodies) if match_successful else None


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
       - If the simulated value is 2 (potentiation), then:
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

            # Ignore 0 in LISS if we observe a potentiating effect in cold or Enzyme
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
    panel: AntibodyPanel, min_k: int = 1, max_k: Optional[int] = None, parallel=True
) -> list[tuple[str, ...]]:
    """
    Find the smallest antibody sets that, when simulated, exactly reproduce the observed LISS/Enzyme/Cold outcomes.

    Returns a list of tuples of antigen names.
    """
    candidate_antigens = tuple(panel.antigens_to_assess)
    max_k = max_k or len(panel.antigens_to_assess)
    with ProcessPoolExecutor() if parallel else nullcontext() as exe:
        mapper = exe.map if parallel else map

        for k in range(min_k, max_k + 1):
            candidate_sets = itertools.combinations(candidate_antigens, k)
            args_iter = ((c, panel.results, panel) for c in candidate_sets)

            valid_sets = list(filter(None, mapper(_check_candidate_set, args_iter)))
            if valid_sets:
                return valid_sets

    return []


def _refine_with_variable_expression(
    panel: AntibodyPanel,
    observed_results: dict[str, Sequence[TestResult]],
    min_k: int,
    max_k: int,
    parallel: bool = True,
) -> list[tuple[str, ...]]:
    available_antigens = set(panel.all_antigens_in_panel)
    expanded_candidate_pool = tuple(
        ant
        for ant in itertools.chain(
            panel.antigens_to_assess,
            VARIABLE_EXPRESSION_ANTIGENS,
        )
        if ant in available_antigens
    )

    lowest_mismatch_score = 3
    best_antibody_sets: list[tuple[str, ...]] = []

    with ProcessPoolExecutor() if parallel else nullcontext() as exe:
        mapper = exe.map if parallel else map

        for k in range(min_k, max_k + 1):
            args_iter = (
                (combo, observed_results, panel)
                for combo in itertools.combinations(expanded_candidate_pool, k)
            )

            for candidate_set, score in mapper(_score_antibody_set, args_iter):
                if score < lowest_mismatch_score:
                    lowest_mismatch_score, best_antibody_sets = score, [candidate_set]
                elif score == lowest_mismatch_score:
                    best_antibody_sets.append(candidate_set)

    if not best_antibody_sets or math.isinf(lowest_mismatch_score):
        return []

    min_len = min(len(c) for c in best_antibody_sets)
    return [c for c in best_antibody_sets if len(c) == min_len]
