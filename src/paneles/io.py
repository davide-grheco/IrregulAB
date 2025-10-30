from typing import Iterable, Sequence

import pandas as pd
import tabula

from paneles.constants import KNOWN_ANTIGENS, COLD_COLUMN, LISS_COLUMN, ENZYME_COLUMN
from paneles.model import TestResult, AntigenPresence

ERR_NO_ANTIGEN_DATA = "No valid antigen data found in the PDF."


def read_panel_list(
    table: list[list[str]],
    antigens: Sequence[str],
    liss: Sequence[int] | None = None,
    enzyme: Sequence[int] | None = None,
    cold: Sequence[int] | None = None,
) -> pd.DataFrame:
    """
    Read panel data from a list of lists, with flexible antigen columns.
    """
    unknown = [a for a in antigens if a not in KNOWN_ANTIGENS]
    if unknown:
        raise ValueError(f"Unknown antigen columns: {unknown}")

    n_rows = len(table)
    df: pd.DataFrame = pd.DataFrame(table, columns=antigens)

    for seq, col in (
        (liss, LISS_COLUMN),
        (enzyme, ENZYME_COLUMN),
        (cold, COLD_COLUMN),
    ):
        if seq is not None and len(seq) == n_rows:
            df[col] = [TestResult(r) for r in seq]

    return df


def is_valid_reaction_result(liss):
    return liss is not None and all(v is not None for v in liss)


ALLOWED_VALUES = {"+", "0", "nt", "+w"}


def find_antigen_header_in_sequence(
    sequence: Iterable[str], known_antigens: Iterable[str], min_count: int = 5
) -> list[str]:
    """Return list of values in `sequence` that match known antigens, if count is sufficient."""
    header = [
        str(cell).strip() for cell in sequence if str(cell).strip() in known_antigens
    ]
    return header if len(header) >= min_count else []


def find_valid_columns(
    table: pd.DataFrame, known_antigens: Iterable[str], min_count: int = 5
) -> list[str]:
    """Return list of column names in table that match known antigens."""
    return find_antigen_header_in_sequence(table.columns, known_antigens, min_count)


def find_header_in_rows(
    table: pd.DataFrame, known_antigens: Iterable[str], min_count: int = 5
):
    """Scan the first few rows for antigen headers. Returns (header, data_rows) or (None, None)."""
    for i in range(min(min_count, len(table))):
        row = table.iloc[i].fillna("").astype(str).str.strip()
        found_columns = find_antigen_header_in_sequence(row, known_antigens, min_count)
        if found_columns:
            data_rows = table.iloc[i + 1 :].reset_index(drop=True)
            return found_columns, data_rows
    return None, None


def normalize_cell(val):
    """
    Convert a single cell to a canonical string:

    Used to avoid 0 being converted to 0.0 and thus failing equality.
      - If NaN or empty, return ""
      - If it can be parsed as a float and is integer-valued, return "0", "1", etc.
      - If it can be parsed as a float but not integer-valued, return "5.5", "3.14", etc.
      - Otherwise, return str(val).strip()
    """
    if pd.isna(val) or val == "":
        return ""
    try:
        f = float(val)
    except (ValueError, TypeError):
        return str(val).strip()
    else:
        if f.is_integer():
            return str(int(f))
        else:
            return str(f)


def extract_panel_dataframe(
    data_rows: pd.DataFrame, found_columns: list[str], allowed_values: set[str]
) -> pd.DataFrame:
    """
    Extracts valid panel rows and returns a DataFrame.
    Only rows with valid values for all columns are included.
    """
    rows = (
        [
            AntigenPresence.from_value(val)
            for val in map(normalize_cell, row)
            if val in allowed_values
        ]
        for row in data_rows.itertuples(index=False, name=None)
    )

    valid_rows = (r for r in rows if len(r) == len(found_columns))

    return pd.DataFrame(valid_rows, columns=found_columns)


def read_panel_from_pdf(path: str) -> pd.DataFrame:
    tables = tabula.read_pdf(
        path,
        pages="all",
        multiple_tables=True,
        lattice=True,
        guess=True,
        silent=True,
        force_subprocess=True,
    )

    if not tables:
        raise ValueError("No tables found in PDF.")

    for table in tables:
        if not isinstance(table, pd.DataFrame):
            continue

        found_columns = find_valid_columns(table, KNOWN_ANTIGENS)
        if found_columns:
            data_rows = table.copy()
            break
        else:
            found_columns, data_rows = find_header_in_rows(table, KNOWN_ANTIGENS)
            if found_columns:
                break
    else:
        raise ValueError("No valid antigen panel table found in the PDF.")

    panel_df = extract_panel_dataframe(data_rows, found_columns, ALLOWED_VALUES)

    if panel_df.empty:
        raise ValueError(ERR_NO_ANTIGEN_DATA)

    return panel_df
