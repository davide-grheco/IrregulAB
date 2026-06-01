from typing import Iterable

from paneles.AntibodyPanel import AntibodyPanel
from paneles.constants import ENZYME_POTENTIABLE, ENZYME_DESTROYABLE, COLD_POTENTIABLE
from paneles.utils import is_valid_reaction_result
from paneles.utils import indices_where_zero, indices_matching


def apply_discard_rules(panel: AntibodyPanel):
    """
    Apply the full three-phase discard workflow to panel.

    The routine runs the LISS, enzyme and cold rules in sequence,
    but only if the corresponding reaction table is present and
    formally valid.  Each phase may mutate the `discarded`,
    `suspect`, or `unassessable` fields of panel.

    Raises
    ------
    ValueError
        If any of the reaction matrices have incompatible shapes.
    """
    mark_unassessable_antigens(panel)

    if is_valid_reaction_result(panel.get_liss()):
        apply_liss_rules(panel)

    if is_valid_reaction_result(panel.get_enzyme()):
        apply_enzyme_rules(panel)

    if is_valid_reaction_result(panel.get_cold()):
        apply_cold_rules(panel)


def union_antigens_over_rows(
    indices: Iterable[int],
    antigen_set: Iterable[str],
    panel: AntibodyPanel,
    consider_dosis_effect: bool,
) -> set[str]:
    """
    Collect the union of *antigen_set* over all donor rows in *indices*.

    Each antigen is reported at most once, even if present in multiple rows.
    """
    return {
        antigen
        for idx in indices
        for antigen in panel.antigens_present_in_donor(
            donor_id=idx,
            antigens_to_evaluate=antigen_set,
            ignore_dose_effect=not consider_dosis_effect,
        )
    }


def mark_unassessable_antigens(panel: AntibodyPanel) -> None:
    """
    Flag antigens that can never inform the identification task.

    Two situations are marked as *unassessable*
    1. The antigen is missing from **every** donor (not tested).
    2. The antigen is present in **all** donors (ubiquitous).

    The panel object is modified in place.
    """
    not_tested = panel.antigens_not_tested()
    panel.mark_unassessable_antigens(not_tested)
    all_positives = panel.antigens_present_in_all()
    panel.mark_unassessable_antigens(all_positives)


def apply_liss_rules(panel: AntibodyPanel) -> None:
    """
    Discard antigens that are non-reactive in every LISS row.

    The rule honours dose filtering and never touches antigens
    already marked unassessable.
    """
    to_discard = union_antigens_over_rows(
        indices_where_zero(panel.get_liss()),
        panel.antigens_to_assess,
        panel,
        consider_dosis_effect=True,
    )
    panel.discard_antigens(to_discard)


def find_potentiated_indices(assay_rows, liss_rows):
    """Return indices where assay > liss (potentiation)."""
    return indices_matching(lambda a, l: a > l, assay_rows, liss_rows)


def apply_enzyme_rules(panel: AntibodyPanel):
    """
    Apply enzyme-phase decision rules and update *panel* in place.

    Logic
    -----
    * **Rule 1** Discard non-reactive antigens that are *not* enzyme-destroyable.
    * **Rule 2** Restore (undiscard) and flag as *suspect* any antigen whose
      enzyme reaction is stronger than its LISS reaction
      (enzyme-potentiated).
    * **Rule 3** Flag as *suspect* antigens that are enzyme-destroyed
      (enzyme = 0 ⋂ LISS > 0).

    All three rules respect the dose-effect mask where applicable.

    Raises
    ------
    ValueError
        If enzyme and LISS matrices have different shapes.
    """
    enzyme_rows = panel.get_enzyme()
    liss_rows = panel.get_liss()

    discarded = union_antigens_over_rows(
        indices_where_zero(enzyme_rows),
        set(panel.all_antigens_in_panel) - set(ENZYME_DESTROYABLE),
        panel,
        consider_dosis_effect=True,
    )
    undiscarded = union_antigens_over_rows(
        find_potentiated_indices(enzyme_rows, liss_rows),
        ENZYME_POTENTIABLE,
        panel,
        consider_dosis_effect=True,
    )

    plausibles = union_antigens_over_rows(
        indices_matching(
            lambda enz, liss: enz == 0 and liss > 0, enzyme_rows, liss_rows
        ),
        ENZYME_DESTROYABLE,
        panel,
        consider_dosis_effect=False,
    )

    panel.discard_antigens(discarded)
    panel.undiscard_antigens(undiscarded - discarded)
    panel.suspect_antigen(undiscarded)
    panel.suspect_antigen(plausibles)


def apply_cold_rules(panel: AntibodyPanel):
    """
    Apply cold-phase decision rules and mutate *panel* accordingly.

    Summary of actions
    ------------------
    * Discard antigens with uniformly zero cold reactions.
    * Apply the cold potentiation rule (analogous to enzyme Rule 2).
    * Add potentiated antigens to the *suspect* set.

    The procedure leaves antigens previously discarded by other
    phases untouched unless specifically restored here.

    Raises
    ------
    ValueError
        If cold and LISS matrices differ in shape.
    """
    cold_rows = panel.get_cold()
    liss_rows = panel.get_liss()

    to_discard = union_antigens_over_rows(
        indices_where_zero(cold_rows),
        panel.antigens_to_assess,
        panel,
        consider_dosis_effect=True,
    )

    discarded = union_antigens_over_rows(
        indices_where_zero(cold_rows),
        COLD_POTENTIABLE,
        panel,
        consider_dosis_effect=True,
    )

    undiscarded = union_antigens_over_rows(
        find_potentiated_indices(cold_rows, liss_rows),
        COLD_POTENTIABLE,
        panel,
        consider_dosis_effect=False,
    )

    panel.discard_antigens(to_discard)
    panel.discard_antigens(discarded)
    panel.undiscard_antigens(undiscarded - discarded)
    panel.suspect_antigen(undiscarded)
