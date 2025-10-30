from io import StringIO

import pandas as pd
import pytest

from paneles.AntibodyPanel import AntibodyPanel
from paneles.constants import LISS_COLUMN, ENZYME_COLUMN
from paneles.liss_procedure import (
    apply_liss_rules,
    apply_enzyme_rules,
    mark_unassessable_antigens,
)


def read_panel(antigens, liss, enzyme):
    antigen_table = StringIO(antigens)
    df = pd.read_csv(antigen_table, sep=" ")
    liss_table = pd.Series(liss)
    df[LISS_COLUMN] = liss_table
    df[ENZYME_COLUMN] = pd.Series(enzyme)
    return df


test_data = [  # Panel, LISS, Enzyme, Not discarded, Suspected Antigens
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
        [0, 4, 4, 0, 4, 4, 4, 0, 0, 4, 4],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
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
        ["K"],
        [],
    ],
]

test_ids = [",".join(item[-1]) if item[-1] else "None" for item in test_data]


@pytest.mark.parametrize(
    "table_text, reactions, enzyme, undiscarded, expected_antigens",
    test_data,
    ids=test_ids,
)
def test_enzyme_parametrize(
    table_text, reactions, enzyme, undiscarded, expected_antigens
):
    df = read_panel(table_text, reactions, enzyme)

    panel = AntibodyPanel.from_dataframe(df)

    mark_unassessable_antigens(panel)
    apply_liss_rules(panel)
    apply_enzyme_rules(panel)

    assert set(panel.antigens_to_assess) == set(undiscarded)
    assert set(panel.get_suspect_antigens()) == set(expected_antigens)
