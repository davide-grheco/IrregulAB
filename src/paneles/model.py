import math
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Iterable, Iterator

import pandas as pd

from paneles.constants import (
    LISS_COLUMN,
    ENZYME_COLUMN,
    COLD_COLUMN,
    KNOWN_ANTIGENS,
    MAX_TEST_RESULT,
)


class AntigenPresence(IntEnum):
    POS = 1
    NEG = 0
    NT = -1

    @classmethod
    def from_value(cls, value) -> "AntigenPresence":
        """Robustly convert any reasonable input to an AntigenPresence enum."""
        # Handle missing values as 'Not Tested'
        if value is None or value is pd.NA:
            return cls.NT
        if isinstance(value, float) and math.isnan(value):
            return cls.NT
        if isinstance(value, int):
            return cls(value)

        try:
            normalized = str(value).strip().lower()
        except Exception:
            raise ValueError(f"Cannot interpret antigen presence: {value!r}")

        if normalized in {"+", "+w", "+ w", "pos", "positive", 1, "1"}:
            return cls.POS
        elif normalized in {"0", "-", "neg", "negative", 0}:
            return cls.NEG
        elif normalized in {"nt", "", -1, "-1"}:
            return cls.NT

        raise ValueError(f"Invalid antigen presence value: {value!r}")


@dataclass(frozen=True)
class Cell:
    antigens: dict[str, AntigenPresence]

    def __post_init__(self) -> None:
        antigens = self.antigens or {}
        unknown = set(antigens) - set(KNOWN_ANTIGENS)
        if unknown:
            raise ValueError(
                f"Unknown antigen(s) for Cell: {', '.join(sorted(unknown))}"
            )

    def _df_to_cells(df: pd.DataFrame) -> list["Cell"]:
        method_cols = {LISS_COLUMN, ENZYME_COLUMN, COLD_COLUMN}
        antigen_cols = [c for c in df.columns if c not in method_cols]

        cells: list[Cell] = []
        for _, row in df.iterrows():
            antigens = {c: AntigenPresence.from_value(row[c]) for c in antigen_cols}
            cells.append(Cell(antigens=antigens))
        return cells


@dataclass(frozen=True)
class TestResult:
    value: int | None

    def __post_init__(self) -> None:
        if isinstance(self.value, TestResult):
            object.__setattr__(self, "value", self.value.value)

        if self.value is pd.NA or (
            isinstance(self.value, float) and math.isnan(self.value)
        ):
            object.__setattr__(self, "value", None)
            return

        if isinstance(self.value, float):
            if self.value.is_integer():
                object.__setattr__(self, "value", int(self.value))
            else:
                raise ValueError(f"Cannot use non-integer float {self.value}")

        if self.value is not None and not (0 <= self.value <= MAX_TEST_RESULT):
            raise ValueError(
                f"Test result value must be between 0 and {MAX_TEST_RESULT}, or None for 'Not Tested'."
            )

    def is_positive(self) -> bool:
        return self > 0

    def not_tested(self) -> bool:
        return self.value is None

    def is_maximum(self) -> bool:
        return self == MAX_TEST_RESULT

    def __eq__(self, other: Any) -> bool:
        ev = self.value
        ov = other.value if isinstance(other, TestResult) else other
        if not isinstance(ov, (int, float)) and ov is not None:
            return NotImplemented
        if ev is None or ov is None:
            return False
        return ev == ov

    def __lt__(self, other: Any) -> bool:
        ev = self.value
        ov = other.value if isinstance(other, TestResult) else other
        if not isinstance(ov, (int, float)) and ov is not None:
            return NotImplemented
        if ev is None or ov is None:
            return False
        return ev < ov

    def __gt__(self, other: Any) -> bool:
        ev = self.value
        ov = other.value if isinstance(other, TestResult) else other
        if not isinstance(ov, (int, float)) and ov is not None:
            return NotImplemented
        if ev is None or ov is None:
            return False
        return ev > ov

    def __le__(self, other: Any) -> bool:
        return self < other or self == other

    def __ge__(self, other: Any) -> bool:
        return self > other or self == other


@dataclass(slots=True, frozen=True)
class Results:
    """Technique outcome vectors (same length, never Optional)."""

    liss: list[TestResult] = field(repr=False)
    enzyme: list[TestResult] = field(repr=False)
    cold: list[TestResult] = field(repr=False)

    @classmethod
    def from_iterables(
        cls,
        liss: Iterable[TestResult | None],
        enzyme: Iterable[TestResult | None],
        cold: Iterable[TestResult | None],
    ) -> "Results":
        """Convert raw values / Nones into proper `TestResult` objects."""
        l = [tr if isinstance(tr, TestResult) else TestResult(tr) for tr in liss]
        e = [tr if isinstance(tr, TestResult) else TestResult(tr) for tr in enzyme]
        c = [tr if isinstance(tr, TestResult) else TestResult(tr) for tr in cold]
        return cls(l, e, c)

    @classmethod
    def from_mapping(cls, m: "dict[str, Iterable[TestResult | None]]") -> "Results":
        try:
            return cls.from_iterables(m[LISS_COLUMN], m[ENZYME_COLUMN], m[COLD_COLUMN])
        except KeyError as e:
            raise KeyError(f"Missing assay {e.args[0]!r} in mapping") from e

    def __post_init__(self) -> None:
        n = len(self.liss)
        if any(len(v) != n for v in (self.enzyme, self.cold)):
            raise ValueError("Technique vectors must all have the same length")

    def __len__(self) -> int:  # allows `len(results)`
        return max(len(self.liss), len(self.enzyme), len(self.cold))

    def __iter__(self) -> Iterator[list[TestResult]]:
        return iter([self.liss, self.enzyme, self.cold])


@dataclass(frozen=True)
class Liss:
    results: list[TestResult]


@dataclass(frozen=True)
class Cold:
    results: list[TestResult]


@dataclass(frozen=True)
class Enzyme:
    results: list[TestResult]


# TestResult - Value 0 - 4 / Not tested#
#
# Liss -> list TestResult
# Cold -> list TestResult
# Enzyme -> list TestResult
#
# Cell -> list AntigenPresence
# Panel -> list Antigens, Cell, Liss, Cold, Enzyme


def str_to_test_result(value) -> TestResult:
    if value is None or value is pd.NA:
        return TestResult(None)
    if isinstance(value, float) and math.isnan(value):
        return TestResult(None)
    if isinstance(value, float) or isinstance(value, int):
        return TestResult(value)

    try:
        normalized = str(value).strip().lower()
    except Exception:
        raise ValueError(f"Cannot interpret test result: {value!r}")

    if normalized in {"", "nt", "na"}:
        return TestResult(None)

    if normalized in {"+", "+/-"}:
        return TestResult(1)

    try:
        num = float(normalized)
        return TestResult(num)
    except ValueError:
        raise ValueError(f"Unrecognized test result input: {value!r}")
