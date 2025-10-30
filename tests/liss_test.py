from io import StringIO

import pandas as pd
import pytest

from paneles.AntibodyPanel import AntibodyPanel
from paneles.liss_procedure import apply_liss_rules, mark_unassessable_antigens


def read_panel(antigens, liss):
    antigen_table = StringIO(antigens)
    df = pd.read_csv(antigen_table, sep=" ")
    liss_table = pd.Series(liss)
    df["LISS"] = liss_table
    return df


test_data = [  # Panel, LISS, Expected Antigens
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
        [0, 0, 4, 0, 4, 0, 0, 0, 0, 0, 0],
        ["E"],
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
        [4, 4, 4, 0, 0, 0, 0, 4, 0, 0, 0],
        ["D", "Cw", "E", "C"],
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
        [0, 4, 0, 0, 0, 4, 0, 0, 0, 0, 0],
        ["K"],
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
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [],
    ],
    [
        """D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
+ + + + + + + + + + + + + + + + + + + + + + + + + 0
+ + + + + + + + + + + + + + + + + + + 0 + + + + + +
+ + + + + + + + + + + + + + + + + + + + + + + + + +
+ + + + + + + + + + + + + + + + + + + + + + + + + +
+ + + + + + + + + + + + + + + + + + + + + + + + + +
+ + + + + + + + + + + + + + + + + + + + + + + + + +
+ + + + + + + + + + + + + + + + + + + + + + + + + +
+ + + + + + + + + + + + + + + + + + + + + + + + + +
+ + + + + + + + + + + + + + + + + + + + + + + + + +
+ + + + + + + + + + + + + + + + + + + + + + + + + +
+ + + + + + + + + + + + + + + + + + + + + + + + + +""",
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        ["M"],
    ],
]

test_ids = [",".join(item[-1]) if item[-1] else "None" for item in test_data]


@pytest.mark.parametrize(
    "table_text, reactions, expected_antigens", test_data, ids=test_ids
)
def test_liss_parametrize(table_text, reactions, expected_antigens):
    df = read_panel(table_text, reactions)

    panel = AntibodyPanel.from_dataframe(df)

    mark_unassessable_antigens(panel)
    apply_liss_rules(panel)

    assert set(panel.antigens_to_assess) == set(expected_antigens)
