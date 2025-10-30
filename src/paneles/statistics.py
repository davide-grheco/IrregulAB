import math
from typing import Sequence

import numpy as np
from scipy.stats import bootstrap
from sklearn.metrics import (
    multilabel_confusion_matrix,
    confusion_matrix,
)


def _build_indicator_matrices(
    truth_sets: list[set[str]],
    pred_sets: list[set[str]],
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """
    Convert lists of label sets → binary indicator matrices suitable for
    scikit-learn's multilabel metrics with `average="samples"`.

    Returns
    -------
    y_true, y_pred : ndarray shape (n_panels, n_labels)
    labels         : list[str]  (vocabulary order)
    """
    vocab = sorted(
        {ant for panel in truth_sets for ant in panel}.union(
            {ant for panel in pred_sets for ant in panel}
        )
    )
    if not vocab:
        return (
            np.zeros((len(truth_sets), 0), dtype=int),
            np.zeros((len(pred_sets), 0), dtype=int),
            [],
        )

    idx = {lab: i for i, lab in enumerate(vocab)}
    n_panels, n_labels = len(truth_sets), len(vocab)
    y_true = np.zeros((n_panels, n_labels), dtype=int)
    y_pred = np.zeros((n_panels, n_labels), dtype=int)

    for row, (tru, pred) in enumerate(zip(truth_sets, pred_sets)):
        for lab in tru:
            y_true[row, idx[lab]] = 1
        for lab in pred:
            y_pred[row, idx[lab]] = 1

    return y_true, y_pred, vocab


def panel_level_metrics(
    truth_sets: list[set[str]],
    pred_sets: list[set[str]],
    *,
    beta: float = 2.0,
) -> dict[str, float]:
    """
    Completeness & parsimony metrics, averaged over panels.

    • recall   = TP / (TP + FN)   … “coverage”  (should be very high)
    • precision= TP / (TP + FP)   … “on-target” (penalises extra calls)
    • fbeta    = harmonic mean with recall emphasised (β > 1 → recall-heavy)
    • jaccard  = |∩| / |∪|        … symmetric similarity (0–1)
    • surplus  = (# extras) per panel  … positive if over-calling, negative if under
    • miss_rate= fraction of panels with at least one FN
    """

    tps, fps, fns, recalls, precisions, fbetas, jaccards, surpluses = (
        [] for _ in range(8)
    )

    for tru, pred in zip(truth_sets, pred_sets):
        tru = set(tru)
        pred = set(pred)

        tp = len(tru & pred)
        fp = len(pred - tru)
        fn = len(tru - pred)

        recall = 1.0 if tp + fn == 0 else tp / (tp + fn)
        precision = 1.0 if tp + fp == 0 else tp / (tp + fp)

        denom = (beta**2) * precision + recall
        fbeta = 0.0 if denom == 0 else (1 + beta**2) * precision * recall / denom

        union = tru | pred
        jacc = 1.0 if not union else tp / len(union)

        surplus = fp - fn

        tps.append(tp)
        fps.append(fp)
        fns.append(fn)
        recalls.append(recall)
        precisions.append(precision)
        fbetas.append(fbeta)
        jaccards.append(jacc)
        surpluses.append(surplus)

    mean = lambda xs: float(np.mean(xs)) if xs else math.nan
    sd = lambda xs: float(np.std(xs, ddof=1)) if len(xs) > 1 else 0.0

    return {
        "recall": mean(recalls),
        "precision": mean(precisions),
        "fbeta": mean(fbetas),
        "jaccard": mean(jaccards),
        "surplus_mean": mean(surpluses),
        "surplus_sd": sd(surpluses),
        "miss_rate": sum(fn > 0 for fn in fns) / len(fns),
        "extra_rate": sum(fp > 0 for fp in fps) / len(fps),
    }


def confusion_counts(
    truth_sets: Sequence[set[str]],
    pred_sets: Sequence[set[str]],
) -> tuple[int, int, int, int]:
    y_true, y_pred, _ = _build_indicator_matrices(truth_sets, pred_sets)
    mcm = multilabel_confusion_matrix(y_true, y_pred)
    tn, fp, fn, tp = mcm.sum(axis=0).ravel()
    return int(tp), int(fp), int(fn), int(tn)


def label_level_metrics(
    truth_sets: Sequence[set[str]],
    pred_sets: Sequence[set[str]],
) -> dict[str, dict[str, float]]:
    vocab = sorted(
        {a for s in truth_sets for a in s}.union({a for s in pred_sets for a in s})
    )
    out: dict[str, dict[str, float]] = {}

    for lab in vocab:
        y_true = [lab in s for s in truth_sets]
        y_pred = [lab in s for s in pred_sets]

        tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()

        sens = tp / (tp + fn) if tp + fn else float("nan")
        spec = tn / (tn + fp) if tn + fp else float("nan")
        ppv = tp / (tp + fp) if tp + fp else float("nan")
        npv = tn / (tn + fn) if tn + fn else float("nan")

        out[lab] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "sens": sens,
            "spec": spec,
            "ppv": ppv,
            "npv": npv,
        }

    return out


def bootstrap_ci(y_true, y_pred, stat_func, confidence_level=0.95, n_resamples=1000):
    res = bootstrap(
        data=(y_true, y_pred),
        statistic=stat_func,
        confidence_level=confidence_level,
        n_resamples=n_resamples,
        method="percentile",
        paired=True,
    )

    return res.confidence_interval.low, res.confidence_interval.high


def per_panel_bootstrap_ci(
    values, stat_func=np.mean, confidence_level=0.95, n_resamples=10_000, rng=None
):
    """
    Bootstrap CI for a single-series statistic.

    Parameters
    ----------
    values : array-like
        1-D list/array of metric values (e.g. per-panel MCC).
    stat_func : callable, default np.mean
        Statistic to bootstrap (must accept a 1-D array and return scalar).
    confidence_level : float, default 0.95
    n_resamples : int, default 10_000
    rng : np.random.Generator | None
        Optional generator for reproducibility.

    Returns
    -------
    low, high : float
        Lower and upper bounds of the (1-α) percentile CI.
    """
    values = np.asarray(values)
    res = bootstrap(
        data=(values,),
        statistic=lambda x: stat_func(x, axis=-1),
        confidence_level=confidence_level,
        n_resamples=n_resamples,
        method="percentile",
        random_state=rng,
    )
    return float(res.confidence_interval.low), float(res.confidence_interval.high)


def gwets_ac1(
    y_true: Sequence[int | bool],
    y_pred: Sequence[int | bool],
) -> float:
    """
    Closed-form Gwet’s AC1 for **binary** data (0/1 or False/True).

    AC1 = (P_o – P_e) / (1 – P_e),  where
      P_o = observed agreement
      P_e = 2·p̄·(1 – p̄) and p̄ = (prevalence_true + prevalence_pred) / 2
    """
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)

    po = (y_true == y_pred).mean()
    pbar = (y_true.mean() + y_pred.mean()) / 2.0
    pe = 2 * pbar * (1 - pbar)

    return np.nan if np.isclose(1 - pe, 0) else (po - pe) / (1 - pe)
