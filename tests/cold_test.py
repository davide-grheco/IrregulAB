from io import StringIO

import pandas as pd
import pytest

from paneles.AntibodyPanel import AntibodyPanel
from paneles.constants import LISS_COLUMN, ENZYME_COLUMN, COLD_COLUMN
from paneles.liss_procedure import (
    apply_liss_rules,
    apply_enzyme_rules,
    apply_cold_rules,
    mark_unassessable_antigens,
)


def read_panel(antigens, liss, enzyme, cold):
    antigen_table = StringIO(antigens)
    df = pd.read_csv(antigen_table, sep=" ")
    liss_table = pd.Series(liss)
    df[LISS_COLUMN] = liss_table
    df[ENZYME_COLUMN] = pd.Series(enzyme)
    df[COLD_COLUMN] = pd.Series(cold)
    return df


test_data = [  # Panel, LISS, Enzyme, Cold, Not discarded, Suspected Antigens
    [
        """D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
+ + 0 0 + + 0 + 0 + nt nt + 0 + 0 0 + + 0 + + + 0 + 0
+ + 0 0 + 0 + + 0 + nt nt 0 + 0 + 0 + + + 0 + + 0 + 0
+ 0 + + 0 0 0 + 0 + nt nt + 0 + 0 0 + 0 + + + 0 0 + +
0 + 0 + + 0 0 + 0 + nt nt 0 + + + + 0 0 0 + 0 + 0 + 0
0 0 + + + 0 0 + 0 + nt nt 0 + 0 + 0 + + + 0 0 + 0 + +
0 0 0 + + 0 + 0 0 + nt nt + 0 + 0 0 + + + 0 + + 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + 0 + + 0 0 + 0 + 0 0 + +
+ 0 0 + + 0 0 + 0 + nt nt 0 0 + + 0 + + 0 + 0 + 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + + 0 0 0 0 0 + 0 + + + +
0 0 0 + + 0 0 + 0 + nt nt + 0 0 + 0 0 + + 0 + 0 0 + +
0 0 0 + + 0 0 + + + nt nt + 0 + + 0 + + + 0 + + 0 + 0""",
        [0, 3, 3, 0, 3, 3, 3, 0, 0, 3, 3],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 4, 4, 0, 4, 4, 4, 0, 0, 4, 4],
        ["M", "S"],
        ["M", "S"],
    ],
    [
        """D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
+ + 0 0 + + 0 + 0 + nt nt + 0 + 0 0 + + 0 + + + 0 + 0
+ + 0 0 + 0 + + 0 + nt nt 0 + 0 + 0 + + + 0 + + 0 + 0
+ 0 + + 0 0 0 + 0 + nt nt + 0 + 0 0 + 0 + + + 0 0 + +
0 + 0 + + 0 0 + 0 + nt nt 0 + + + + 0 0 0 + 0 + 0 + 0
0 0 + + + 0 0 + 0 + nt nt 0 + 0 + 0 + + + 0 0 + 0 + +
0 0 0 + + 0 + 0 0 + nt nt + 0 + 0 0 + + + 0 + + 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + 0 + + 0 0 + 0 + 0 0 + +
+ 0 0 + + 0 0 + 0 + nt nt 0 0 + + 0 + + 0 + 0 + 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + + 0 0 0 0 0 + 0 + + + +
0 0 0 + + 0 0 + 0 + nt nt + 0 0 + 0 0 + + 0 + 0 0 + +
0 0 0 + + 0 0 + + + nt nt + 0 + + 0 + + + 0 + + 0 + 0""",
        [0, 2, 0, 0, 0, 2, 0, 0, 0, 0, 0],
        [0, 4, 0, 0, 0, 4, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [],
        [],
    ],
    [
        """D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
+ + 0 0 + + 0 + 0 + nt nt + 0 + 0 0 + + 0 + + + 0 + 0
+ + 0 0 + 0 + + 0 + nt nt 0 + 0 + 0 + + + 0 + + 0 + 0
+ 0 + + 0 0 0 + 0 + nt nt + 0 + 0 0 + 0 + + + 0 0 + +
0 + 0 + + 0 0 + 0 + nt nt 0 + + + + 0 0 0 + 0 + 0 + 0
0 0 + + + 0 0 + 0 + nt nt 0 + 0 + 0 + + + 0 0 + 0 + +
0 0 0 + + 0 + 0 0 + nt nt + 0 + 0 0 + + + 0 + + 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + 0 + + 0 0 + 0 + 0 0 + +
+ 0 0 + + 0 0 + 0 + nt nt 0 0 + + 0 + + 0 + 0 + 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + + 0 0 0 0 0 + 0 + + + +
0 0 0 + + 0 0 + 0 + nt nt + 0 0 + 0 0 + + 0 + 0 0 + +
0 0 0 + + 0 0 + + + nt nt + 0 + + 0 + + + 0 + + 0 + 0""",
        [],
        [0, 4, 0, 0, 0, 4, 0, 0, 0, 0, 0],
        [0, 4, 0, 0, 0, 4, 0, 0, 0, 0, 0],
        ["K"],
        [],
    ],
    [
        """D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
+ + 0 0 + + 0 + 0 + nt nt + 0 0 + + 0 + + + + + 0 + +
+ + 0 0 + 0 + + 0 + nt nt 0 + + 0 0 + + + 0 + 0 0 + +
+ 0 + + 0 0 0 + 0 + nt nt + 0 0 + 0 0 + + 0 0 + 0 + +
0 + 0 + + 0 0 + 0 + nt nt 0 + + + 0 + 0 0 + 0 + 0 + +
0 0 + + + 0 0 + 0 + nt nt + + + 0 0 + 0 + 0 + + 0 + +
0 0 0 + + 0 + + 0 + nt nt + 0 0 + 0 + + + + 0 + 0 + 0
0 0 0 + + 0 0 + 0 + nt nt 0 + 0 + 0 0 0 0 + 0 + + + +
+ 0 0 + + 0 0 + 0 + nt nt 0 0 + 0 0 + + + + 0 + 0 + +
0 0 0 + + 0 0 + 0 + nt nt + 0 + 0 0 0 + + 0 + 0 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + + 0 + 0 0 + + + 0 + + +
0 0 0 + + 0 0 + + + nt nt + + + + 0 + + 0 + 0 + 0 + +""",
        [],
        [],
        [0, 1, 1, 0, 1, 0, 0, 0, 1, 0, 0],
        ["M", "E"],
        [],
    ],
]


test_ids = [", ".join(item[-1]) if item[-1] else "None" for item in test_data]


@pytest.mark.parametrize(
    "table_text, reactions, enzyme, cold, undiscarded, expected_antigens",
    test_data,
    ids=test_ids,
)
def test_cold_procedure(
    table_text, reactions, enzyme, cold, undiscarded, expected_antigens
):
    df = read_panel(table_text, reactions, enzyme, cold)

    panel = AntibodyPanel.from_dataframe(df)

    mark_unassessable_antigens(panel)
    apply_liss_rules(panel)
    apply_enzyme_rules(panel)
    apply_cold_rules(panel)

    assert set(panel.antigens_to_assess) == set(undiscarded)
    assert set(panel.get_suspect_antigens()) == set(expected_antigens)
