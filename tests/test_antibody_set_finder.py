from io import StringIO

import pandas as pd
import pytest

from paneles.AntibodyPanel import AntibodyPanel
from paneles.constants import LISS_COLUMN, ENZYME_COLUMN, COLD_COLUMN
from paneles.antibody_set_finder import smallest_matching_antibody_sets


def read_panel(antigens: str, results) -> pd.DataFrame:
    """
    Given a space‐separated table of '+'/'0' values with a header line of antigen names,
    return a DataFrame of 0/1 (integer) values.
    """
    antigen_table = StringIO(antigens)
    df = pd.read_csv(antigen_table, sep=" ")
    try:
        liss_vals, enzyme_vals, cold_vals = results
    except ValueError:
        raise ValueError(
            "Expected `results` to be an iterable of three iterables "
            "(liss_vals, enzyme_vals, cold_vals), each of length = number of rows."
        )

        # 3) Build a DataFrame of the results, aligning the index to df_antigens
    results_df = pd.DataFrame(
        {
            LISS_COLUMN: liss_vals,
            ENZYME_COLUMN: enzyme_vals,
            COLD_COLUMN: cold_vals,
        },
        index=df.index,
    )

    # 4) Concatenate antigen‐presence columns and result columns side by side
    combined = pd.concat([df, results_df], axis=1)
    return combined


test_data = [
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
0 0 0 + + 0 0 + + + 0 + + 0 + + + 0 + + 0 0
""",
        [
            [1, 0, 1, 1, 1, 0, 0, 1, 1, 0, 0],
            [0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0],
            [1, 0, 1, 1, 1, 0, 0, 1, 1, 0, 0],
        ],
        [("E", "N")],
    ],
    [
        """D C E c e Cw K k Kpa Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Xga
+ + nt 0 + + 0 + 0 + 0 + 0 0 + + 0 + + + 0 0
+ + 0 0 + 0 + + 0 0 + 0 + 0 + + + 0 + + 0 0
+ 0 + + 0 0 0 + 0 + 0 + 0 0 + 0 + + + 0 0 +
0 + 0 + + 0 0 + 0 0 + + + + 0 0 0 + 0 + 0 0
0 0 + + + 0 0 + 0 0 + 0 + 0 + + + 0 0 + 0 nt
0 0 0 + + 0 + 0 0 + 0 + 0 0 + + + 0 + + 0 +
0 0 0 + + 0 0 + 0 0 + 0 + + 0 0 + 0 + 0 0 +
+ 0 0 + + 0 0 + 0 0 0 + + 0 + + 0 + 0 + 0 +
0 0 0 + + 0 0 + 0 0 + + 0 0 0 0 0 + 0 + + +
0 0 0 + + 0 0 + 0 + 0 0 + 0 0 + + 0 + 0 0 +
0 0 0 + + 0 0 + + + 0 + + 0 + + + 0 + + 0 0
""",
        [
            [1, 0, 1, 1, 1, 0, 0, 1, 1, 0, 0],
            [0, 0, 1, 0, 1, 0, 0, 0, 0, 0, 0],
            [1, 0, 1, 1, 1, 0, 0, 1, 1, 0, 0],
        ],
        [("E", "N")],
    ],
    # Test dosis effect evaluation
    [
        """D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
+ + 0 0 + + 0 + 0 + nt nt + 0 0 + 0 + + + 0 0 + 0 + +
+ + 0 0 + 0 + + 0 + nt nt 0 + + 0 0 + + 0 + 0 + 0 + +
+ 0 + + 0 0 0 + 0 + nt nt + 0 + + 0 0 0 0 + + 0 0 + +
0 + 0 + + 0 0 + 0 + nt nt + + + + + 0 + 0 + 0 + 0 + +
0 0 + + + 0 0 + 0 + nt nt + + + + + 0 0 0 + + + 0 + +
0 0 0 + + 0 + + 0 + nt nt 0 + 0 + 0 + + + + + 0 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + + + 0 + 0 0 + 0 + + + +
+ 0 0 + + 0 0 + 0 + nt nt 0 0 + + + 0 + + 0 0 + 0 + +
0 0 0 + + 0 0 + 0 + nt nt + 0 + 0 + 0 0 + 0 + + 0 + +
0 0 0 + + 0 0 + 0 + nt nt + 0 0 + 0 0 + + 0 + 0 0 + +
0 0 0 + + 0 0 + + + nt nt 0 + + 0 + 0 + + 0 + 0 0 + +""",
        [
            [0, 4, 4, 0, 0, 4, 0, 0, 0, 0, 0],
            [0, 4, 4, 0, 0, 4, 0, 0, 0, 0, 0],
            [0, 4, 4, 0, 0, 4, 0, 0, 0, 0, 0],
        ],
        [("E", "K")],
    ],
    # Test cold enhanced
    [
        """D C E c e Cw K k Kpa Kpb Jsa Jsb Fya Fyb Jka Jkb Lea Leb P1 M N S s Lua Lub Xga
+ + 0 0 + + 0 + 0 + nt nt + 0 0 + 0 + + + 0 0 + 0 + +
+ + 0 0 + 0 + + 0 + nt nt 0 + + 0 0 + + 0 + 0 + 0 + +
+ 0 + + 0 0 0 + 0 + nt nt + 0 + + 0 0 0 0 + + 0 0 + +
0 + 0 + + 0 0 + 0 + nt nt + + + + + 0 + 0 + 0 + 0 + +
0 0 + + + 0 0 + 0 + nt nt + + + + + 0 0 0 + + + 0 + +
0 0 0 + + 0 + + 0 + nt nt 0 + 0 + 0 + + + + + 0 0 + +
0 0 0 + + 0 0 + 0 + nt nt 0 + + + 0 + 0 0 + 0 + + + +
+ 0 0 + + 0 0 + 0 + nt nt 0 0 + + + 0 + + 0 0 + 0 + +
0 0 0 + + 0 0 + 0 + nt nt + 0 + 0 + 0 0 + 0 + + 0 + +
0 0 0 + + 0 0 + 0 + nt nt + 0 0 + 0 0 + + 0 + 0 0 + +
0 0 0 + + 0 0 + + + nt nt 0 + + 0 + 0 + + 0 + 0 0 + +""",
        [
            [1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0],
            [3, 3, 3, 0, 0, 0, 0, 3, 0, 0, 0],
            [1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0],
        ],
        [("D")],
    ],
]

test_ids = [f"expected={expected_combos}" for _, _, expected_combos in test_data]


@pytest.mark.parametrize(
    "table_text, results, expected_combos",
    test_data,
    ids=test_ids,
)
def test_find_minimum_combinations(table_text, results, expected_combos):
    df_raw = read_panel(table_text, results)

    panel = AntibodyPanel.from_dataframe(df_raw)

    combos = smallest_matching_antibody_sets(panel, min_k=1, max_k=3)

    actual_set = {frozenset(c) for c in combos}
    expected_set = {frozenset(c) for c in expected_combos}

    assert actual_set == expected_set
