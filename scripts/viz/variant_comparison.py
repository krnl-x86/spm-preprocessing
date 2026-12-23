"""Figures comparing the variants (F0, F1, F2, F2-P75), from the CSVs in outputs/stats/variants/.

Run after stats/variant_tests.py and stats/grade_association.py --summary. Writes to
outputs/figures/variants/:
    patterns_vs_f0.png      mean number of patterns per scenario, as a share of F0
    filter_vs_f0.png        the same for the F1 filter at the P5, P10 and P15, scenarios without and with Spell
    jaccard_by_scenario.png mean Jaccard distance per scenario (avg_jaccard_distance, as in the Method)
    long_marks.png          share of events marked :long per action, P90 and P75
    grade_significance.png  share of grade-significant patterns per variant, with and without :long

The grade figure reads outputs/stats/variants/ (students with grade above 0) by default, or
outputs/stats/variants_all_students/ with --all-students (run grade_association.py with the same flag).

Usage:
    python scripts/viz/variant_comparison.py
    python scripts/viz/variant_comparison.py --all-students
"""

import argparse
import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

STATS_DIR = "outputs/stats/variants"
ALL_STUDENTS_DIR = "outputs/stats/variants_all_students"
OUT_DIR = "outputs/figures/variants"
COLORS = {"F0": "#9aa1a9", "F1": "#2a78d6", "F2": "#eb6834", "F2-P75": "#1baf7a"}
LABELS = {"F0": "F0", "F1": "F1", "F2": "F2 (P90)", "F2-P75": "F2 (P75)"}
FILTER_COLORS = {"F1-P5": "#86b6ec", "F1": COLORS["F1"], "F1-P15": "#0f3a70"}
FILTER_LABELS = {"F1-P5": "F1-P5", "F1": "F1 (P10)", "F1-P15": "F1-P15"}
SPELL_SCENARIOS = [8, 9, 10, 11, 22, 23]


def grouped_bars(ax, categories, series, values, width=0.8, colors=COLORS, labels=LABELS):
    step = width / len(series)
    x = np.arange(len(categories))
    for i, name in enumerate(series):
        ax.bar(x - width / 2 + step * (i + 0.5), [values[name][c] for c in categories], step * 0.92,
               color=colors[name], label=labels[name])
    ax.set_xticks(x, [str(c) for c in categories])
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e7ea", linewidth=0.8)
    ax.set_axisbelow(True)


def save(fig, name):
    path = os.path.join(OUT_DIR, name)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)
    print(f"  {path}")


def filter_figure(mean, scenarios):
    groups = {"Without Spell": [s for s in scenarios if s not in SPELL_SCENARIOS],
              "With Spell": [s for s in scenarios if s in SPELL_SCENARIOS]}
    order = sum(groups.values(), [])
    rel = {v: {s: mean.loc[(v, s), "patterns"] / mean.loc[("F0", s), "patterns"] * 100 for s in order}
           for v in FILTER_COLORS}
    fig, ax = plt.subplots(figsize=(10, 4))
    grouped_bars(ax, order, list(rel), rel, colors=FILTER_COLORS, labels=FILTER_LABELS)
    ax.axhline(100, color=COLORS["F0"], linestyle="--", linewidth=1, label="F0")
    ax.axvline(len(groups["Without Spell"]) - 0.5, color="#c4c9cf", linewidth=1)
    start = 0
    for name, members in groups.items():
        ax.text(start + (len(members) - 1) / 2, 105, name, ha="center", fontsize=11)
        start += len(members)
    ax.set_ylim(0, 114)
    ax.set_xlabel("Scenario")
    ax.set_ylabel("Patterns (% of F0)")
    ax.legend(frameon=False, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    save(fig, "filter_vs_f0.png")


def main():
    parser = argparse.ArgumentParser(description="Figures comparing the variants.")
    parser.add_argument("--all-students", action="store_true",
                        help=f"Grade figure from {ALL_STUDENTS_DIR}/ (students with grade 0 included)")
    args = parser.parse_args()
    grade_dir = ALL_STUDENTS_DIR if args.all_students else STATS_DIR
    os.makedirs(OUT_DIR, exist_ok=True)
    metrics = pd.read_csv(f"{STATS_DIR}/variant_metrics.csv", sep=";")
    variants = [v for v in COLORS if v in set(metrics.variant)]
    scenarios = sorted(metrics.scenario.unique())
    mean = metrics.groupby(["variant", "scenario"])[["patterns", "jaccard"]].mean()

    fig, ax = plt.subplots(figsize=(10, 4))
    rel = {v: {s: mean.loc[(v, s), "patterns"] / mean.loc[("F0", s), "patterns"] * 100 for s in scenarios}
           for v in variants if v != "F0"}
    grouped_bars(ax, scenarios, list(rel), rel)
    ax.axhline(100, color=COLORS["F0"], linestyle="--", linewidth=1, label="F0")
    ax.set_xlabel("Scenario")
    ax.set_ylabel("Patterns (% of F0)")
    ax.legend(frameon=False, ncol=4)
    save(fig, "patterns_vs_f0.png")

    if set(FILTER_COLORS) <= set(metrics.variant):
        filter_figure(mean, scenarios)

    fig, ax = plt.subplots(figsize=(6, 5.5))
    for i, s in enumerate(scenarios):
        vals = [mean.loc[(v, s), "jaccard"] for v in variants]
        ax.plot([min(vals), max(vals)], [i, i], color="#d5d9de", linewidth=2, zorder=1)
        for v, val in zip(variants, vals):
            ax.scatter(val, i, s=40, color=COLORS[v], edgecolor="white", linewidth=1, zorder=2,
                       label=LABELS[v] if i == 0 else None)
    ax.set_yticks(range(len(scenarios)), [f"scenario {s}" for s in scenarios])
    ax.invert_yaxis()
    ax.set_xlabel("Mean Jaccard Distance (%)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#e5e7ea", linewidth=0.8)
    ax.legend(frameon=False, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    save(fig, "jaccard_by_scenario.png")

    marks = pd.read_csv(f"{STATS_DIR}/long_marks.csv", sep=";")
    long_variants = [v for v in variants if v in set(marks.variant)]
    actions = (marks[marks.variant == long_variants[-1]].sort_values("long_pct_of_kept", ascending=False).action.tolist())
    vals = {v: marks[marks.variant == v].set_index("action").long_pct_of_kept.to_dict() for v in long_variants}
    fig, ax = plt.subplots(figsize=(9, 4))
    grouped_bars(ax, actions, long_variants, vals)
    ax.set_xticks(range(len(actions)), actions, rotation=30, ha="right")
    ax.set_ylabel("Events marked :long (%)")
    ax.legend(frameon=False)
    save(fig, "long_marks.png")

    by_long_path = f"{grade_dir}/grade_by_long.csv"
    summary_path = f"{grade_dir}/grade_summary.csv"
    if os.path.exists(by_long_path) and os.path.exists(summary_path):
        summary = pd.read_csv(summary_path, sep=";")
        by_long = pd.read_csv(by_long_path, sep=";")
        overall = summary.groupby("variant")[["significant", "patterns"]].sum()
        groups = [(LABELS[v], overall.loc[v, "significant"] / overall.loc[v, "patterns"] * 100, COLORS[v], None)
                  for v in variants]
        for v in long_variants:
            for has_long, hatch in ((True, None), (False, "//")):
                row = by_long[(by_long.variant == v) & (by_long.long == has_long)].iloc[0]
                groups.append((f"{LABELS[v]}\n{'with' if has_long else 'without'} :long", row.share * 100,
                               COLORS[v], hatch))
        fig, ax = plt.subplots(figsize=(10, 4))
        for i, (label, value, color, hatch) in enumerate(groups):
            ax.bar(i, value, 0.7, color=color, hatch=hatch, edgecolor="white" if hatch else color)
            ax.text(i, value + 0.8, f"{value:.0f}%", ha="center", fontsize=9)
        ax.set_xticks(range(len(groups)), [g[0] for g in groups], fontsize=9)
        ax.set_ylabel("Grade-significant patterns (%)")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e5e7ea", linewidth=0.8)
        ax.set_axisbelow(True)
        save(fig, "grade_significance.png")
    else:
        flag = " --all-students" if args.all_students else ""
        print(f"[warning] {grade_dir}/grade_summary.csv or grade_by_long.csv not found; "
              f"run stats/grade_association.py{flag} --summary")


if __name__ == "__main__":
    main()
