from io import StringIO

import pandas as pd
import pytest
from returns.maybe import Maybe

from paneles.AntibodyPanel import AntibodyPanel
from paneles.PanelSimulator import simulate_panel_reactivity


def read_panel(antigens):
    antigen_table = StringIO(antigens)
    df = pd.read_csv(antigen_table, sep=" ")
    return df


test_data = [  # Panel, Active Antigens, Expected results (Liss, Enzyme, Cold)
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
        ["D", "C"],
        [
            [1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0],
            [1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0],
            [1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0],
        ],
    ],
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
        ["E", "N"],
        [
            [1, 0, 1, 1, 0, 0, 0, 1, 1, 0, 0],
            [0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0],
            [1, 0, 1, 1, 0, 0, 0, 1, 1, 0, 0],
        ],
    ],
]

test_ids = [",".join(item[-2]) if item[-2] else "None" for item in test_data]


@pytest.mark.parametrize(
    "table_text, active_antigens, reactions", test_data, ids=test_ids
)
def test_simulate_panel_reactivity(table_text, active_antigens, reactions):
    df = read_panel(table_text)
    panel = AntibodyPanel.from_dataframe(df)

    results = simulate_panel_reactivity(panel, active_antigens)

    expected_liss, expected_enzyme, expected_cold = reactions

    assert [int(bool(m.value)) for m in results.liss] == expected_liss
    assert [int(bool(m.value)) for m in results.enzyme] == expected_enzyme
    assert [int(bool(m.value)) for m in results.cold] == expected_cold


def maybe_to_int(maybe: Maybe[bool]) -> int:
    value = maybe.value_or(None)
    if value is None:
        return -1
    return 1 if value else 0
