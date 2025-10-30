import pandas as pd

from paneles.io import read_panel_from_pdf
from paneles.model import AntigenPresence


def test_read_panel_from_pdf_extracts_panel_correctly():
    """
    Test that the PDF panel is parsed into a DataFrame
    with correct columns and a non-empty shape.
    """
    # Arrange
    pdf_path = "test_data/panel.pdf"
    expected_columns = [
        "D",
        "C",
        "E",
        "c",
        "e",
        "Cw",
        "K",
        "k",
        "Kpa",
        "Kpb",
        "Jsa",
        "Jsb",
        "Fya",
        "Fyb",
        "Jka",
        "Jkb",
        "Lea",
        "Leb",
        "P1",
        "M",
        "N",
        "S",
        "s",
        "Lua",
        "Lub",
        "Xga",
    ]
    expected_num_cols = len(expected_columns)

    # Act
    panel_df = read_panel_from_pdf(pdf_path)

    assert isinstance(panel_df, pd.DataFrame)
    assert list(panel_df.columns) == expected_columns
    assert panel_df.shape[1] == expected_num_cols
    assert panel_df.shape[0] == 11
    assert panel_df.iloc[0]["D"] == AntigenPresence.POS


def test_incorrect_row_numbers_pdf():
    pdf_path = "test_data/E06171.98X_V.01.pdf"
    expected_num_rows = 11

    panel_df = read_panel_from_pdf(pdf_path)
    assert panel_df.shape[0] == expected_num_rows


def test_incorrect_row_numbers_pdf2():
    pdf_path = "test_data/F06171.23X_V.01.pdf"
    expected_num_rows = 11

    panel_df = read_panel_from_pdf(pdf_path)
    assert panel_df.shape[0] == expected_num_rows


def test_incorrect_row_numbers_pdf3():
    pdf_path = "test_data/F0617107X2_V.02.pdf"
    expected_num_rows = 11

    panel_df = read_panel_from_pdf(pdf_path)
    assert panel_df.shape[0] == expected_num_rows
