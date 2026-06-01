import pytest

from paneles.io import read_panel_list
from paneles.constants import LISS_COLUMN, ENZYME_COLUMN, COLD_COLUMN

ANTIGENS = ["D", "K", "k"]


class TestReadPanelList:
    def test_basic_dataframe_shape(self):
        df = read_panel_list([["+", "0", "+"], ["0", "+", "0"]], ANTIGENS, liss=[2, 0])
        assert list(df.columns[:3]) == ANTIGENS
        assert LISS_COLUMN in df.columns
        assert len(df) == 2

    def test_no_reaction_columns_when_not_provided(self):
        df = read_panel_list([["+", "0", "+"]], ANTIGENS)
        assert LISS_COLUMN not in df.columns
        assert ENZYME_COLUMN not in df.columns
        assert COLD_COLUMN not in df.columns

    def test_unknown_antigen_raises(self):
        with pytest.raises(ValueError, match="Unknown antigen"):
            read_panel_list([["+", "0"]], ["D", "UNKNOWN"])

    def test_liss_length_mismatch_silently_skipped(self):
        # Mismatched length → column not added
        df = read_panel_list([["+", "0", "+"]], ANTIGENS, liss=[1, 2])
        assert LISS_COLUMN not in df.columns

    def test_multiple_reaction_columns(self):
        df = read_panel_list(
            [["+", "0", "+"], ["0", "+", "0"]],
            ANTIGENS,
            liss=[2, 0],
            enzyme=[3, 0],
            cold=[None, None],
        )
        assert LISS_COLUMN in df.columns
        assert ENZYME_COLUMN in df.columns
        assert COLD_COLUMN in df.columns
