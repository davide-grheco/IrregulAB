"""
run_analysis.py – Evaluation script for IrregulAB-Scanner
----------------------------------------------------
Reads raw panel data, runs the identification workflow, and produces
  • per-panel predictions
  • study-level agreement / accuracy metrics
  • bootstrap 95 % CIs
Saves two artefacts:
  1. results_df  – panel-level predictions + sanity columns
  2. metrics.json – study-level statistics for the manuscript tables
"""

import itertools
import json
from ast import literal_eval
from pathlib import Path
from typing import Sequence, Collection, Counter
import seaborn as sns

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FormatStrFormatter, MaxNLocator
from scipy.stats import binomtest
from sklearn.metrics import (
    cohen_kappa_score,
    matthews_corrcoef,
    recall_score,
    precision_score,
    fbeta_score,
    jaccard_score,
    roc_curve,
    auc,
)
import pandas as pd
from sklearn.preprocessing import MultiLabelBinarizer

from paneles.AntibodyPanel import AntibodyPanel
from paneles.constants import KNOWN_ANTIGENS
from paneles.liss_procedure import apply_discard_rules
from paneles.model import str_to_test_result, Cell, Results
from paneles.statistics import (
    confusion_counts,
    label_level_metrics,
    gwets_ac1,
    bootstrap_ci,
    per_panel_bootstrap_ci,
)
from paneles.antibody_set_finder import smallest_matching_antibody_sets
from paneles.panel_repository import get_panel_by_lot
from paneles.utils import is_combo_subset, series_to_set, has_full_coverage


def _to_builtin(x):
    """Recursively convert NumPy scalars → plain Python for JSON."""
    if isinstance(x, dict):
        return {k: _to_builtin(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_to_builtin(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    return x


def run_panel_rowwise(
    df: pd.DataFrame,
    liss_cols: list[str],
    enzyme_cols: list[str],
    cold_cols: list[str],
    max_k: int = 5,
    verbose: bool = True,
) -> list[dict]:
    """
    Execute the full AutoResolve-X workflow row-by-row.

    Returns
    -------
    records : list[dict]
        Each dict contains the panel-level outputs required by the manuscript
        (patient ID, date, software predictions, etc.).  Ready for
        `pd.DataFrame(records)`.
    """
    records: list[dict] = []

    for idx, row in df.iterrows():
        pid = row["Patient"]
        panel_id = str(row["Panel ID"]).replace("x", "1")

        df_panel = get_panel_by_lot(panel_id)
        if df_panel is None:
            if verbose:
                print(f"⚠  Panel '{panel_id}' not found – skipping patient {pid}")
            continue

        cells = Cell._df_to_cells(df_panel)
        liss = [str_to_test_result(row[c]) for c in liss_cols]
        enzyme = [str_to_test_result(row[c]) for c in enzyme_cols]
        cold = [str_to_test_result(row[c]) for c in cold_cols]
        tests = Results(liss, enzyme, cold)

        panel = AntibodyPanel(cells, tests)
        apply_discard_rules(panel)

        if not panel.all_results_negative():
            combos = smallest_matching_antibody_sets(panel, max_k=max_k)
        else:
            combos = []

        records.append(
            {
                "Patient ID": pid,
                "Date": row["Date"],
                "Panel ID": panel_id,
                "Original Result": row["Result"],
                "Predicted assess": ", ".join(panel.antigens_to_assess),
                "Predicted suspects": ", ".join(panel.get_suspect_antigens()),
                "Predicted unassessable": ", ".join(panel.unassessable_antigens),
                "Predicted discarded": ", ".join(panel.discarded),
                "Min valid combos": str(combos),
            }
        )

        if verbose:
            print(
                f"[{idx + 1:>3}/{len(df)}] Patient {pid} • panel {panel_id} – "
                f"{len(panel.antigens_to_assess)} assessable, "
                f"{len(panel.get_suspect_antigens())} suspects"
            )

    return records


def plot_antibody_sensitivity():
    with METRICS_JSON.open() as fh:
        data = json.load(fh)

    label_metrics = data["metrics"]["assess"]["label_metrics"]
    sens_dict = {
        label: (metrics["sens"] if metrics["sens"] is not None else float("nan"))
        for label, metrics in label_metrics.items()
    }

    df = pd.DataFrame.from_dict(
        sens_dict, orient="index", columns=["Sensitivity"]
    ).sort_values("Sensitivity", ascending=False)

    fig, ax = plt.subplots(figsize=(4, len(df) * 0.3 + 1))
    im = ax.imshow(df[["Sensitivity"]], cmap="RdYlGn_r", vmin=0, vmax=1)

    ax.set_xticks([0])
    ax.set_xticklabels(["Sensitivity"])
    ax.set_yticks(range(len(df)))
    ax.set_yticklabels(df.index)

    plt.title("Per‑antibody Sensitivity (green → red)")
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    plt.tight_layout()

    output_image_path = Path("outputs/antibody_sensitivity_heatmap.png")
    plt.savefig(output_image_path, dpi=300)


def violin_plot(data: Sequence, title: str, label: str):
    plt.figure(figsize=(8, 5))

    plt.violinplot(dataset=data)
    plt.title(title, fontsize=14)
    plt.xlabel(label)
    plt.tight_layout()
    return plt


def plot_user_workload(n_combos, output_path="outputs/violin_n_combos.png"):
    """
    Creates and saves a violin plot showing the distribution of number of minimal sets per panel.
    """
    plt = violin_plot(
        n_combos, "Distribution of Minimal Sets per Panel", "Number of minimal sets"
    )

    plt.savefig(output_path, dpi=300)
    plt.close()


def antibody_set_coverage_rate(
    truth_sets: Collection[set[str]],
    candidate_sets: Collection[Collection[Collection[str]]],
):
    """
    Fraction of panels whose candidate-set collection is a subset of the true antibody set.
    """
    hits: list[bool] = []
    for truth_set, predicted_sets in zip(truth_sets, candidate_sets):
        hits.append(is_combo_subset(truth_set, predicted_sets))

    return sum(hits) / len(hits)


def not_discarded_superset_rate(
    truth_sets: Collection[set[str]], pred_sets: Collection[set[str]]
):
    """
    Fraction of panels whose not-discarded antibody set (prediction) contains all the antibodies in the true set.
    """
    hits = [truth.issubset(pred) for truth, pred in zip(truth_sets, pred_sets)]
    return sum(hits) / len(hits)


def pick_best_combo(truth: set[str], combo_list) -> set[str]:
    """
    Return the combo that (a) fully covers *truth* and (b) has the fewest extras.
    Ties → shortest length → first encountered.  None found → empty set.
    """
    if not combo_list or (isinstance(combo_list, float) and np.isnan(combo_list)):
        return set()

    combos = combo_list if isinstance(combo_list, list) else eval(combo_list)
    valid = [set(c) for c in combos if truth.issubset(c)]
    if not valid:
        return set()

    best = min(valid, key=lambda s: (len(s - truth)))
    return best


def compute_metrics(truth_sets, pred_sets, beta=2):
    mlb = MultiLabelBinarizer(classes=KNOWN_ANTIGENS)
    mlb.fit([])
    y_true = mlb.transform(truth_sets)
    y_pred = mlb.transform(pred_sets)

    sens_list = [
        recall_score(t, p, pos_label=1, zero_division=1, labels=[0, 1])
        for t, p in zip(y_true, y_pred)
    ]
    spec_list = [
        recall_score(t, p, pos_label=0, zero_division=1, labels=[0, 1])
        for t, p in zip(y_true, y_pred)
    ]
    mcc_list = [matthews_corrcoef(t, p) for t, p in zip(y_true, y_pred)]

    ci_panel_mcc = per_panel_bootstrap_ci(mcc_list, stat_func=np.mean)
    ci_panel_sens = per_panel_bootstrap_ci(sens_list, stat_func=np.mean)
    ci_panel_spec = per_panel_bootstrap_ci(spec_list, stat_func=np.mean)

    recall = recall_score(y_true, y_pred, average="samples", zero_division=1)
    precision = precision_score(y_true, y_pred, average="samples", zero_division=1)
    fbeta = fbeta_score(y_true, y_pred, beta=beta, average="samples", zero_division=1)
    jaccard = jaccard_score(y_true, y_pred, average="samples", zero_division=1)
    #    panel_mcc = matthews_corrcoef(y_true, y_pred, average="samples", zero_division=1)

    fp = ((y_pred == 1) & (y_true == 0)).sum(axis=1)
    fn = ((y_pred == 0) & (y_true == 1)).sum(axis=1)
    surplus_per_panel = fp - fn

    panel_stats = {
        "avg_recall": recall,
        "avg_precision": precision,
        "avg_fbeta": fbeta,
        "avg_jaccard": jaccard,
        "avg_surplus_mean": float(np.mean(surplus_per_panel)),
        "avg_surplus_sd": (
            float(np.std(surplus_per_panel, ddof=1))
            if len(surplus_per_panel) > 1
            else 0.0
        ),
        "miss_rate": float((fn > 0).mean()),
        "extra_rate": float((fp > 0).mean()),
        "panel_mean_mcc": float(np.mean(mcc_list)),
        "panel_mean_sens": float(np.mean(sens_list)),
        "panel_mean_spec": float(np.mean(spec_list)),
    }

    y_true_flat = y_true.ravel()
    y_pred_flat = y_pred.ravel()
    agreement_metrics = {
        "avg_cohen_kappa": cohen_kappa_score(y_true_flat, y_pred_flat),
        "avg_ac1": gwets_ac1(y_true_flat, y_pred_flat),
        "avg_mcc": matthews_corrcoef(y_true_flat, y_pred_flat),
    }

    tp, fp, fn, tn = confusion_counts(truth_sets, pred_sets)
    label_stats = label_level_metrics(truth_sets, pred_sets)

    return {
        **panel_stats,
        **agreement_metrics,
        "avg_confusion_matrix": {"TP": tp, "FP": fp, "FN": fn, "TN": tn},
        "avg_ci": {
            "cohen_kappa": bootstrap_ci(y_true_flat, y_pred_flat, cohen_kappa_score),
            "ac1": bootstrap_ci(y_true_flat, y_pred_flat, gwets_ac1),
            "mcc": bootstrap_ci(y_true_flat, y_pred_flat, matthews_corrcoef),
            "panel_mean_mcc": ci_panel_mcc,
            "panel_mean_sens": ci_panel_sens,
            "panel_mean_spec": ci_panel_spec,
        },
        "label_metrics": label_stats,
    }


def panel_coverage_metrics(flags: Sequence[bool]) -> dict[str, float]:
    """
    Parameters
    ----------
    flags : iterable of bool
        True  → panel is correctly covered
        False → panel has at least one false-negative

    Returns
    -------
    dict with coverage, miss_rate, Wilson 95 % CI
    """
    flags = np.asarray(flags, dtype=bool)
    n = len(flags)
    hits = flags.sum()
    coverage = hits / n
    miss_rate = 1 - coverage

    # Wilson score interval
    ci_low, ci_high = binomtest(hits, n).proportion_ci(method="wilson")

    return {
        "correct_rate": coverage,
        "correct_rate_ci_low": ci_low,
        "correct_rate_ci_high": ci_high,
    }


OUT_DIR = Path("outputs")
DATA_PATH = Path("test_data/11C_data_liss.csv")
TEST_DATA_PATH = Path("test_data/11C_test.csv")
RESULTS_CSV = OUT_DIR / "11C_panel_results.csv"
METRICS_JSON = OUT_DIR / "11C_study_metrics.json"


LISS_COLS = [f"L{i}" for i in range(1, 12)]
ENZYME_COLS = [f"E{i}" for i in range(1, 12)]
COLD_COLS = [f"C{i}" for i in range(1, 12)]
TRUE_SET_COL = "true_set"
PRED_SET_COL = "pred_set"

if __name__ == "__main__":
    train = pd.read_csv(DATA_PATH)
    train = train[train["Discarded"] != "SI"].copy()
    train["split"] = "train"

    test = pd.read_csv(TEST_DATA_PATH)
    test = test[test["Discarded"] != "SI"].copy()
    test["split"] = "test"

    df_raw = pd.concat([train, test], ignore_index=True)

    records = run_panel_rowwise(
        df_raw,
        liss_cols=LISS_COLS,
        enzyme_cols=ENZYME_COLS,
        cold_cols=COLD_COLS,
        max_k=5,
        verbose=True,
    )

    df = pd.DataFrame(records)

    df[TRUE_SET_COL] = series_to_set(df["Original Result"])
    df[PRED_SET_COL] = series_to_set(df["Predicted assess"])
    df["combo_list"] = df["Min valid combos"].map(literal_eval)
    df["n_combos"] = df["combo_list"].str.len().fillna(0).astype(int)
    df.drop(
        columns=["Original Result", "Predicted assess", "Min valid combos"],
        inplace=True,
    )
    df["split"] = df_raw["split"].values

    truth = df[TRUE_SET_COL]
    assess = df[PRED_SET_COL]

    df["best_combo_set"] = df.apply(
        lambda r: pick_best_combo(r[TRUE_SET_COL], r["combo_list"]), axis=1
    )

    df["off_target"] = (assess - truth).str.len()
    df["combo_subset_ok"] = df.apply(
        lambda row: is_combo_subset(
            true_set=row[TRUE_SET_COL], combo_list=row["combo_list"]
        ),
        axis=1,
    )
    df["coverage_ok"] = df.apply(
        lambda row: has_full_coverage(
            true_set=row[TRUE_SET_COL], assess_set=row[PRED_SET_COL]
        ),
        axis=1,
    )

    truth_sets = df[TRUE_SET_COL].tolist()
    assess_pred_sets = df[PRED_SET_COL].tolist()
    best_combo_sets = df["best_combo_set"].tolist()
    combination_sets = df["combo_list"].tolist()
    sas_count_stats = {
        "mean": float(df["n_combos"].mean()),
        "median": float(df["n_combos"].median()),
        "min": int(df["n_combos"].min()),
        "max": int(df["n_combos"].max()),
        "prop_single": (df["n_combos"] == 1).mean(),  # ideal case
    }

    ral_size = df[PRED_SET_COL].apply(len)  # length of each retained list

    ral_count_stats = {
        "mean": float(ral_size.mean()),
        "median": float(ral_size.median()),
        "min": int(ral_size.min()),
        "max": int(ral_size.max()),
        "prop_single": (ral_size == 1).mean(),
    }

    off_target = [
        len(pred_set - true_set)
        for pred_set, true_set in zip(df[PRED_SET_COL], df[TRUE_SET_COL])
    ]

    ral_off_target_stats = {
        "mean": float(np.mean(off_target)),
        "median": float(np.median(off_target)),
        "min": int(np.min(off_target)),
        "max": int(np.max(off_target)),
    }

    combo_success_rate = (df["best_combo_set"].str.len() > 0).mean()

    correct_not_discarded = [
        truth.issubset(pred) for truth, pred in zip(truth_sets, assess_pred_sets)
    ]
    correct_antibody_combination_sets = []
    for truth_set, predicted_sets in zip(truth_sets, combination_sets):
        correct_antibody_combination_sets.append(
            is_combo_subset(truth_set, predicted_sets)
        )

    overall_assess = panel_coverage_metrics(correct_not_discarded)
    overall_combo = panel_coverage_metrics(correct_antibody_combination_sets)

    metrics_assess = compute_metrics(truth_sets, assess_pred_sets)
    metrics_combo = compute_metrics(truth_sets, best_combo_sets)

    predicted_coverage_rate = not_discarded_superset_rate(truth_sets, assess_pred_sets)
    combinations_coverage_rate = antibody_set_coverage_rate(
        truth_sets, combination_sets
    )

    study_metrics = {
        "n_panels": len(df),
        "ral_count_stats": ral_count_stats,
        "ral_off_target_stats": ral_off_target_stats,
        "combo_count_stats": sas_count_stats,
        "metrics": {
            "prediction_coverage": overall_assess,
            "combinations_coverage": overall_combo,
            "assess": metrics_assess,
            "best_combo": metrics_combo,
        },
    }

    print("\n==== RULE CHECKS ====")
    print(f"Combo ⊆ assess      : {combinations_coverage_rate:.1%} ")
    print(f"Truth ⊆ assess      : {predicted_coverage_rate:.1%} ")

    print("\n==== OFF-TARGET SUMMARY ====")
    print(f"Mean off-target antigens  : {df['off_target'].mean():.2f}")
    print(f"Median off-target antigens: {df['off_target'].median()}")
    print(f"Max off-target antigens   : {df['off_target'].max()}")

    df.to_csv(RESULTS_CSV, index=False)
    with open(METRICS_JSON, "w", encoding="utf-8") as fh:
        json.dump(_to_builtin(study_metrics), fh, indent=2)

    print("✔ analysis complete")
    print(f"  → Panel-level results: {RESULTS_CSV}")
    print(f"  → Study-level metrics: {METRICS_JSON}")

    ### PLOTTING
    sns.set_theme(
        context="paper",
        style="whitegrid",
        palette="pastel",
        font="DejaVu Sans",
    )

    VIOLIN_KWARGS = {
        "inner": "quartile",
        "cut": 0,
    }

    STRIP_KWARGS = {
        "color": "black",
        "size": 2.5,
        "jitter": True,
        "alpha": 0.5,
    }

    plot_antibody_sensitivity()
    plot_user_workload(df["n_combos"])

    # --------------------------- 1 · ROC CURVES ---------------------------------
    mlb = MultiLabelBinarizer(classes=KNOWN_ANTIGENS)
    mlb.fit([])
    y_true = mlb.transform(df[TRUE_SET_COL])
    y_pred = mlb.transform(df[PRED_SET_COL])
    antigens = mlb.classes_
    print(f"All antigens used in ROC Curve: {antigens}")
    fig1, ax = plt.subplots(figsize=(6, 6))

    for i, ag in enumerate(antigens):
        fpr, tpr, _ = roc_curve(y_true[:, i], y_pred[:, i])
        roc_auc = auc(fpr, tpr)
        sns.lineplot(x=fpr, y=tpr, ax=ax, lw=3, label=f"{ag} (AUC {roc_auc:.2f})")

    # 45-degree baseline
    ax.plot([0, 1], [0, 1], ls="--", lw=2, color="grey")
    ax.set(
        xlabel="False-positive rate",
        ylabel="True-positive rate",
        title="Per-antibody ROC curves",
    )
    ax.legend(fontsize=6, ncol=2, frameon=False)
    fig1.tight_layout()
    fig1.savefig(OUT_DIR / "antibody_roc_curves.png", dpi=300)

    # --------------------------- 1 · PER-ANTIBODY HEAT-MAP -----------------------
    mlb = MultiLabelBinarizer(classes=KNOWN_ANTIGENS).fit([])
    y_true = mlb.transform(df[TRUE_SET_COL])
    y_pred = mlb.transform(df[PRED_SET_COL])
    antigens = mlb.classes_

    metrics = []
    prevalence = y_true.sum(axis=0)

    for i, ag in enumerate(antigens):
        tp = ((y_true[:, i] == 1) & (y_pred[:, i] == 1)).sum()
        fn = ((y_true[:, i] == 1) & (y_pred[:, i] == 0)).sum()
        fp = ((y_true[:, i] == 0) & (y_pred[:, i] == 1)).sum()
        tn = ((y_true[:, i] == 0) & (y_pred[:, i] == 0)).sum()

        sens = tp / (tp + fn) if tp + fn else np.nan
        spec = tn / (tn + fp) if tn + fp else np.nan
        mcc = matthews_corrcoef(y_true[:, i], y_pred[:, i])

        metrics.append([ag, sens, spec, mcc, prevalence[i]])

    # build dataframe & sort by prevalence (most data first)
    cols = ["Antibody", "Sensitivity", "Specificity", "MCC", "N"]
    met_df = (
        pd.DataFrame(metrics, columns=cols)
        .sort_values("N", ascending=False)
        .set_index("Antibody")
    )

    # mask = True only for the N column → those cells stay white
    mask = np.zeros_like(met_df, dtype=bool)
    mask[:, met_df.columns.get_loc("N")] = True

    fig, ax = plt.subplots(figsize=(7, 6))
    hm = sns.heatmap(
        met_df,
        mask=mask,
        vmin=0,
        vmax=1,
        cmap=sns.color_palette("Spectral", as_cmap=True),
        annot=True,
        fmt=".2f",
        linewidths=0,
        cbar_kws=dict(label="Performance"),
        ax=ax,
    )
    n_col = met_df.columns.get_loc("N")
    x_left = n_col  # left edge of the N column
    x_right = n_col + 1  # right edge
    hm.add_patch(
        plt.Rectangle(
            (x_left, 0), 1, len(met_df), fill=True, color="white", ec="none", zorder=2
        )
    )
    # overwrite the white 'N' cells with integer counts
    for y, (idx, row) in enumerate(met_df.iterrows()):
        count = int(row["N"])
        ax.text(
            x=n_col + 0.5,  # centre of the N column
            y=y + 0.5,  # centre of the row
            s=str(count),
            ha="center",
            va="center",
            fontsize=8,
            color="black",
        )

    ax.set_title("Per-antibody performance (RAL)")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "antibody_heatmap.png", dpi=300)

    # ---------------- 2 · Off‑target vs Panel‑size SCATTER ----------------------
    panel_sizes = df["true_set"].str.len()
    off_targets = df["off_target"]

    fig, ax = plt.subplots(figsize=(6, 4))

    sns.scatterplot(
        x=panel_sizes,
        y=off_targets,
        s=45,  # marker size
        alpha=0.7,
        edgecolor="none",
        ax=ax,
    )
    sns.regplot(
        x=panel_sizes,
        y=off_targets,
        scatter=False,
        lowess=True,
        color="grey",
        ax=ax,
    )

    ax.set(
        xlabel="True panel size |truth set|",
        ylabel="Off-target",
        title="Off-target vs. Panel size",
    )
    fig.tight_layout()
    fig.savefig(OUT_DIR / "offtarget_vs_panelsize.png", dpi=300)

    # 3️⃣  Plot: FN vs panel size
    fn = (df[TRUE_SET_COL] - df[PRED_SET_COL]).str.len()
    size = df[TRUE_SET_COL].str.len()

    fig, ax = plt.subplots(figsize=(6, 4))

    sns.scatterplot(
        x=size,
        y=fn,
        s=45,
        edgecolor="none",
        alpha=0.75,
        ax=ax,
    )

    # optional lowess trend line
    sns.regplot(
        x=size,
        y=fn,
        scatter=False,
        lowess=True,
        color="grey",
        ax=ax,
        line_kws={"lw": 1},
    )

    ax.set(
        xlabel="Antibodies to be identified (panel size)",
        ylabel="False-negative count",
        title="False-negatives vs. panel size",
    )
    ax.xaxis.set_major_formatter(FormatStrFormatter("%d"))
    ax.yaxis.set_major_formatter(FormatStrFormatter("%d"))

    fig.tight_layout()
    fig.savefig(OUT_DIR / "fn_vs_panel_size.png", dpi=300)

    # ----------- 4 · BOOTSTRAP DISTRIBUTION OF COHEN’S KAPPA --------------------
    y_true_flat = y_true.ravel()
    y_pred_flat = y_pred.ravel()
    n = len(y_true_flat)
    n_boot = 1000
    rng = np.random.default_rng(0)

    bootstrap_kappa = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        bootstrap_kappa.append(cohen_kappa_score(y_true_flat[idx], y_pred_flat[idx]))

    fig, ax = plt.subplots(figsize=(4, 4))

    sns.violinplot(data=bootstrap_kappa, ax=ax, **VIOLIN_KWARGS)
    ax.set(
        xticks=[0],
        xticklabels=["Cohen’s κ"],
        ylabel="κ value",
        title=f"Bootstrap distribution of Cohen’s κ (n={n_boot})",
    )
    fig.tight_layout()
    fig.savefig(OUT_DIR / "bootstrap_kappa_violin.png", dpi=300)

    fig, axes = plt.subplots(2, 2, figsize=(11, 9))
    (ax_antigen, ax_cross_predlen, ax_cross_ncombo, ax_combo) = axes.flatten()
    ax_antigen.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax_combo.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax_cross_predlen.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax_cross_ncombo.yaxis.set_major_locator(MaxNLocator(integer=True))

    df["pred_len"] = df[PRED_SET_COL].str.len()

    palette_bool = {
        False: sns.color_palette("colorblind")[0],
        True: sns.color_palette("colorblind")[1],
    }

    sns.stripplot(
        data=df,
        x="coverage_ok",
        y="pred_len",
        ax=ax_antigen,
        palette=palette_bool,
        legend=False,
        hue="coverage_ok",
        size=4,
        jitter=0.3,
    )

    ax_antigen.set(
        xlabel="RAL correctness",
        ylabel="Antibodies per RAL (count)",
        xticklabels=["Incorrect", "Correct"],
        title="Size of RAL vs. RAL correctness",
    )

    sns.stripplot(
        data=df,
        x="combo_subset_ok",
        y="n_combos",
        ax=ax_combo,
        palette=palette_bool,
        legend=False,
        hue="combo_subset_ok",
        size=4,
        jitter=0.3,
    )
    ax_combo.set(
        xlabel="SAS correctness",
        ylabel="SAS count",
        xticklabels=["Incorrect", "Correct"],
        title="Number of SASs vs. SAS correctness",
    )

    # -- C · predicted-antigen count when combo **fails/succeeds** ------------
    sns.stripplot(
        data=df,
        x="combo_subset_ok",  # flip axis key
        y="pred_len",
        ax=ax_cross_predlen,
        palette=palette_bool,
        legend=False,
        hue="combo_subset_ok",
        size=4,
        jitter=0.3,
    )
    ax_cross_predlen.set(
        xlabel="SAS correctness",
        ylabel="Antibodies per RAL (count)",
        xticklabels=["Incorrect", "Correct"],
        title="RAL size vs. SAS correctness",
    )

    # -- D · combo count when antigen-list **fails/succeeds** ------------------
    sns.stripplot(
        data=df,
        x="coverage_ok",  # flip axis key
        y="n_combos",
        ax=ax_cross_ncombo,
        palette=palette_bool,
        legend=False,
        hue="coverage_ok",
        size=4,
        jitter=0.3,
    )
    ax_cross_ncombo.set(
        xlabel="RAL correctness",
        ylabel="SAS count",
        xticklabels=["Incorrect", "Correct"],
        title="SAS count vs. RAL correctness",
    )

    fig.suptitle("Workload vs. Correctness for RAL and SAS", fontsize=14)
    fig.tight_layout(w_pad=2.5, h_pad=2.5)
    fig.savefig(OUT_DIR / "overview_fourpanel.png", dpi=300)

    # Plot MCC, Specificity and Sensitivity per panel
    y_true = mlb.transform(df["true_set"])
    y_pred = mlb.transform(df["pred_set"])
    y_combo = mlb.transform(df["best_combo_set"])
    mcc_scores = [matthews_corrcoef(y_t, y_p) for y_t, y_p in zip(y_true, y_pred)]
    sensitivity = [
        recall_score(y_t, y_p, pos_label=1, zero_division=1, labels=[0, 1])
        for y_t, y_p in zip(y_true, y_pred)
    ]
    specificity = [
        recall_score(y_t, y_p, pos_label=0, zero_division=1, labels=[0, 1])
        for y_t, y_p in zip(y_true, y_pred)
    ]
    mcc_scores_combo = [
        matthews_corrcoef(y_t, y_p) for y_t, y_p in zip(y_true, y_combo)
    ]
    sensitivity_combo = [
        recall_score(y_t, y_p, pos_label=1, zero_division=1, labels=[0, 1])
        for y_t, y_p in zip(y_true, y_combo)
    ]
    specificity_combo = [
        recall_score(y_t, y_p, pos_label=0, zero_division=1, labels=[0, 1])
        for y_t, y_p in zip(y_true, y_combo)
    ]

    metrics = [
        ("MCC", mcc_scores, mcc_scores_combo),
        ("Sensitivity", sensitivity, sensitivity_combo),
        ("Specificity", specificity, specificity_combo),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(14, 5), sharey="row")

    for col, (name, ral_vec, sas_vec) in enumerate(metrics):
        # --- RAL row -----------------------------------------------------------
        ax_ral = axes[0, col]
        sns.violinplot(y=ral_vec, ax=ax_ral, **VIOLIN_KWARGS)
        sns.stripplot(y=ral_vec, ax=ax_ral, **STRIP_KWARGS)
        ax_ral.set(
            title=f"{name}",
            ylabel="RAL" if col == 0 else "",
            xlabel="",
        )

        # --- SAS row -----------------------------------------------------------
        ax_sas = axes[1, col]
        sns.violinplot(y=sas_vec, ax=ax_sas, **VIOLIN_KWARGS)
        sns.stripplot(y=sas_vec, ax=ax_sas, **STRIP_KWARGS)
        ax_sas.set(
            title="",
            ylabel="SAS" if col == 0 else "",
            xlabel="",
        )

    # overall aesthetics
    fig.suptitle("Per-panel quality metrics for RAL (top) and SAS (bottom)")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "violin_panel_metrics.png", dpi=300)

    # Histogram: Number of antibodies per patient
    antibodies_per_patient = df["true_set"].apply(len)
    df["n_antibodies"] = df[TRUE_SET_COL].apply(len)

    # Histogram: Frequency of each antibody in the dataset
    all_antibodies = list(itertools.chain.from_iterable(df["true_set"]))
    antibody_counts = Counter(all_antibodies)
    antibody_df = pd.DataFrame.from_dict(
        antibody_counts, orient="index", columns=["count"]
    ).reset_index()
    antibody_df.columns = ["antibody", "count"]

    # Plotting
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    bins = range(0, df["n_antibodies"].max() + 2)

    # Histogram 1: Number of antibodies per patient
    sns.histplot(
        data=df,
        x="n_antibodies",
        bins=bins,
        multiple="dodge",
        hue="split",
        palette={
            "train": sns.color_palette("colorblind")[0],
            "test": sns.color_palette("colorblind")[1],
        },
        edgecolor="black",
        ax=axes[0],
    )
    axes[0].set(
        title="Number of Antibodies per Patient",
        xlabel="Number of Antibodies",
        ylabel="Number of patients",
    )
    axes[0].xaxis.set_major_locator(MaxNLocator(integer=True))
    axes[0].legend_.remove()
    bin_centers = [b + 0.5 for b in bins[:-1]]
    axes[0].set_xticks(bin_centers)
    axes[0].set_xticklabels(range(0, df["n_antibodies"].max() + 1))

    ab_counts = (
        df[[TRUE_SET_COL, "split"]]
        .explode(TRUE_SET_COL, ignore_index=True)
        .groupby(["split", TRUE_SET_COL])
        .size()
        .reset_index(name="count")
        .rename(columns={TRUE_SET_COL: "antibody"})
    )

    order = (
        ab_counts.groupby("antibody")["count"].sum().sort_values(ascending=False).index
    )
    # Histogram 2: Frequency of each antibody
    sns.barplot(
        data=ab_counts,
        x="count",
        y="antibody",
        hue="split",
        order=order,
        palette={
            "train": sns.color_palette("colorblind")[0],
            "test": sns.color_palette("colorblind")[1],
        },
        edgecolor="black",
        ax=axes[1],
    )
    axes[1].set(
        title="Frequency of each Antibody",
        xlabel="Count",
        ylabel="Antibody",
    )
    axes[1].legend(title="Dataset")

    plt.tight_layout()
    fig.savefig(OUT_DIR / "antibody_counts.png", dpi=300)
