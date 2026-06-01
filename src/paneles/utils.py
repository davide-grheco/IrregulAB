from typing import Iterable, Any, Callable


def indices_equal_to(seq: Iterable[Any], value: Any) -> Iterable[int]:
    """
    Yield indices where elements in `seq` are equal to `value`.
    """
    return (idx for idx, val in enumerate(seq) if val == value)


def indices_where_zero(seq: Iterable[Any]) -> Iterable[int]:
    """
    Yield indices where elements in `seq` are equal to `value`.
    """
    return indices_equal_to(seq, 0)


def indices_matching(
    predicate: Callable[[Any, Any], bool], rows_a: Iterable[Any], rows_b: Iterable[Any]
) -> Iterable[int]:
    """
    Yield indices where `predicate(a, b)` holds for pairs of (a, b) from zipped rows.
    """
    return (idx for idx, (a, b) in enumerate(zip(rows_a, rows_b)) if predicate(a, b))


def is_combo_subset(true_set: set[str], combo_list: Iterable[Iterable[str]]) -> bool:
    """
    Check that each non-empty combination is a subset of the true set.
    If the true_set is empty, combo_list must also be empty or contain only empty combos.
    """
    if not true_set:
        return all(not combo for combo in combo_list)

    if not combo_list:
        return False

    return any(combo and set(combo).issubset(true_set) for combo in combo_list)


def has_full_coverage(true_set: set[str], assess_set: set[str]) -> bool:
    """
    Check that all elements in the true set are present in the assess set.
    """
    return true_set.issubset(assess_set)


def is_valid_reaction_result(results) -> bool:
    """Return True if results is a non-empty sequence with no None values."""
    return results is not None and all(v is not None for v in results)
