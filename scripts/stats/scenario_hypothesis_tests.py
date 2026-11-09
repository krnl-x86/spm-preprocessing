"""Test whether the scenarios differ, for one course/activity.

Scenario groups are unbalanced and non-normal, so besides one-way ANOVA this runs
Levene (Brown-Forsythe), Welch's ANOVA and Kruskal-Wallis, effect sizes, and
pairwise Tamhane's T2 and Dunn (Holm) post-hoc tests.

Reads outputs/results/{course}/{activity}/total.csv and writes to
outputs/stats/{course}/{activity}/:
    omnibus_{course}a{activity}.csv          one row per variable
    {course}_activity{activity}_posthoc.csv  every scenario pair of both post-hoc tests;
                                             pairs a test could not evaluate have empty p_value
``--legacy`` also writes the older p-value matrices and significant-pairs file.

Usage:
    python scripts/stats/scenario_hypothesis_tests.py -c 2065 -a 1
"""

import argparse
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats
import scikit_posthocs as sp

sys.path.insert(0, "src")
from spm.config import COURSE as CFG_COURSE, ACTIVITY as CFG_ACTIVITY

# The six variables shown in the paper's boxplots.
VARIABLES = [
    "sequence_size",
    "avg_time_span",
    "i_support",
    "s_support",
    "grade_avg",
    "jaccard_distance",
]


def cohen_label(eta2):
    """Cohen's thresholds for eta^2."""
    if np.isnan(eta2):
        return "na"
    if eta2 < 0.01:
        return "trivial"
    if eta2 < 0.06:
        return "small"
    if eta2 < 0.14:
        return "medium"
    return "large"


def anova_effect_sizes(groups):
    """Return ``(eta^2, omega^2)``."""
    all_vals = np.concatenate(groups)
    n = all_vals.size
    k = len(groups)
    grand_mean = all_vals.mean()
    ss_between = sum(g.size * (g.mean() - grand_mean) ** 2 for g in groups)
    ss_total = ((all_vals - grand_mean) ** 2).sum()
    ss_within = ss_total - ss_between
    df_between = k - 1
    df_within = n - k
    if ss_total == 0 or df_within <= 0:
        return float("nan"), float("nan")
    ms_within = ss_within / df_within
    eta2 = ss_between / ss_total
    omega2 = (ss_between - df_between * ms_within) / (ss_total + ms_within)
    return eta2, omega2


def welch_anova(groups):
    """Welch's ANOVA; groups with zero variance are left out."""
    usable = [g for g in groups if g.size >= 2 and g.var(ddof=1) > 0]
    k = len(usable)
    if k < 2:
        return float("nan"), float("nan"), float("nan"), k
    n_i = np.array([g.size for g in usable], dtype=float)
    mean_i = np.array([g.mean() for g in usable])
    var_i = np.array([g.var(ddof=1) for g in usable])
    w_i = n_i / var_i
    sum_w = w_i.sum()
    grand = (w_i * mean_i).sum() / sum_w
    num = (w_i * (mean_i - grand) ** 2).sum() / (k - 1)
    tmp = (((1 - w_i / sum_w) ** 2) / (n_i - 1)).sum()
    denom = 1 + (2 * (k - 2) / (k**2 - 1)) * tmp
    f_stat = num / denom
    df1 = k - 1
    df2 = (k**2 - 1) / (3 * tmp)
    p = stats.f.sf(f_stat, df1, df2)
    return f_stat, p, df2, k


def kruskal_effect_sizes(h, n, k):
    """Return ``(eta^2_H, epsilon^2)``."""
    if n <= k:
        return float("nan"), float("nan")
    eta2_h = (h - k + 1) / (n - k)
    epsilon2 = h * (n + 1) / (n**2 - 1)
    return eta2_h, epsilon2


def pairs_from_matrix(matrix, var, test_name, alpha):
    """Every pair (a < b) of a p-value matrix.

    Pairs without a p-value are kept with empty ``p_value``/``significant``; this
    happens, e.g., in Tamhane's T2 between two zero-variance scenarios.
    """
    labels = sorted(matrix.columns)
    rows = []
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            p = matrix.loc[a, b]
            evaluated = pd.notna(p)
            rows.append(
                {
                    "variable": var,
                    "test": test_name,
                    "scenery_a": a,
                    "scenery_b": b,
                    "p_value": round(float(p), 6) if evaluated else float("nan"),
                    "significant": bool(p < alpha) if evaluated else None,
                }
            )
    return rows


def undefined_pairs(labels, var, test_name):
    """All pairs with no p-value, for when a test fails on a variable."""
    ordered = sorted(labels)
    return [
        {
            "variable": var,
            "test": test_name,
            "scenery_a": a,
            "scenery_b": b,
            "p_value": float("nan"),
            "significant": None,
        }
        for i, a in enumerate(ordered)
        for b in ordered[i + 1:]
    ]


def analyze_variable(df, var, sceneries, alpha, posthoc_dir, legacy=False):
    """Return ``(omnibus_summary, posthoc_pairs)`` for one variable."""
    groups, labels = [], []
    for s in sceneries:
        vals = df.loc[df["scenery"] == s, var].dropna().to_numpy(dtype=float)
        if vals.size >= 2:  # a group needs >= 2 values to have a variance
            groups.append(vals)
            labels.append(s)

    n = int(sum(g.size for g in groups))
    k = len(groups)
    summary = {
        "variable": var,
        "n": n,
        "k_sceneries": k,
        "n_min": int(min(g.size for g in groups)) if groups else 0,
        "n_max": int(max(g.size for g in groups)) if groups else 0,
    }

    if k < 2:
        print(f"  [warning] '{var}': not enough scenarios (k={k}); skipping.")
        summary.update({c: float("nan") for c in (
            "levene_p", "anova_F", "anova_p", "welch_F", "welch_p",
            "kruskal_H", "kruskal_p", "eta2", "omega2", "eta2_H", "epsilon2")})
        summary["effect_label"] = "na"
        return summary, []

    levene_stat, levene_p = stats.levene(*groups, center="median")  # Brown-Forsythe
    anova_F, anova_p = stats.f_oneway(*groups)
    welch_F, welch_p, _welch_df2, _welch_k = welch_anova(groups)
    kruskal_H, kruskal_p = stats.kruskal(*groups)

    eta2, omega2 = anova_effect_sizes(groups)
    eta2_H, epsilon2 = kruskal_effect_sizes(kruskal_H, n, k)

    summary.update({
        "levene_p": round(levene_p, 6),
        "anova_F": round(anova_F, 4), "anova_p": round(anova_p, 6),
        "welch_F": round(welch_F, 4), "welch_p": round(welch_p, 6),
        "kruskal_H": round(kruskal_H, 4), "kruskal_p": round(kruskal_p, 6),
        "eta2": round(eta2, 4), "omega2": round(omega2, 4),
        "eta2_H": round(eta2_H, 4), "epsilon2": round(epsilon2, 4),
        "effect_label": cohen_label(eta2_H),
    })

    long_df = pd.concat(
        [pd.DataFrame({"scenery": lab, var: g}) for lab, g in zip(labels, groups)],
        ignore_index=True,
    )
    pairs = []
    if legacy:
        os.makedirs(posthoc_dir, exist_ok=True)

    try:
        # Tamhane's T2 stands in for Games-Howell, which scikit-posthocs lacks here.
        t2 = sp.posthoc_tamhane(long_df, val_col=var, group_col="scenery")
        if legacy:
            t2.to_csv(os.path.join(posthoc_dir, f"tamhane_{var}.csv"), sep=";")
        pairs += pairs_from_matrix(t2, var, "tamhane_t2", alpha)
    except Exception as e:  # tiny groups or variances can make the test fail
        print(f"  [warning] Tamhane T2 failed for '{var}': {e}")
        pairs += undefined_pairs(labels, var, "tamhane_t2")

    try:
        dunn = sp.posthoc_dunn(long_df, val_col=var, group_col="scenery", p_adjust="holm")
        if legacy:
            dunn.to_csv(os.path.join(posthoc_dir, f"dunn_{var}.csv"), sep=";")
        pairs += pairs_from_matrix(dunn, var, "dunn_holm", alpha)
    except Exception as e:
        print(f"  [warning] Dunn failed for '{var}': {e}")
        pairs += undefined_pairs(labels, var, "dunn_holm")

    return summary, pairs


def run_tests(course, activity, min_n=2, alpha=0.05, legacy=False):
    """Run all tests, write the CSVs and return ``(omnibus_df, posthoc_df)``."""
    csv_path = f"outputs/results/{course}/{activity}/total.csv"
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"{csv_path} not found. Run the pipeline for this activity first."
        )

    print(f"Reading {csv_path} ...")
    df = pd.read_csv(csv_path, sep=";")
    df["scenery"] = pd.to_numeric(df["scenery"], errors="coerce").astype("Int64")

    counts = df.groupby("scenery").size()
    kept = sorted(int(s) for s, c in counts.items() if c >= min_n)
    dropped = sorted(int(s) for s, c in counts.items() if c < min_n)
    if dropped:
        print(f"Scenarios skipped (n < {min_n}): {dropped}")
    small = sorted(int(s) for s, c in counts.items() if s in kept and c < 15)
    if small:
        print(f"[note] scenarios with n < 15 (low power): {small}")
    print(f"Scenarios analysed ({len(kept)}): {kept}")

    out_dir = f"outputs/stats/{course}/{activity}"
    posthoc_dir = os.path.join(out_dir, "posthoc")
    os.makedirs(out_dir, exist_ok=True)

    summaries, all_pairs = [], []
    for var in VARIABLES:
        if var not in df.columns:
            print(f"  [warning] column '{var}' missing; skipping.")
            continue
        print(f"\n== {var} ==")
        summary, pairs = analyze_variable(df, var, kept, alpha, posthoc_dir,
                                          legacy=legacy)
        summaries.append(summary)
        all_pairs.extend(pairs)
        n_sig = sum(1 for p in pairs if p["significant"])
        print(f"  ANOVA p={summary['anova_p']}  Welch p={summary['welch_p']}  "
              f"Kruskal p={summary['kruskal_p']}  eta2_H={summary['eta2_H']} "
              f"({summary['effect_label']})  significant pairs={n_sig}/{len(pairs)}")

    omnibus_df = pd.DataFrame(summaries)
    omnibus_file = os.path.join(out_dir, f"omnibus_{course}a{activity}.csv")
    omnibus_df.to_csv(omnibus_file, sep=";", index=False)

    posthoc_df = pd.DataFrame(all_pairs)
    posthoc_file = os.path.join(out_dir, f"{course}_activity{activity}_posthoc.csv")
    posthoc_df.to_csv(posthoc_file, sep=";", index=False)

    print("\n" + "=" * 70)
    print(omnibus_df.to_string(index=False))
    print("=" * 70)
    n_sig = sum(1 for p in all_pairs if p["significant"])
    n_undef = sum(1 for p in all_pairs if p["significant"] is None)
    print(f"\nOmnibus summary: {omnibus_file}")
    print(f"Post-hoc pairs:  {posthoc_file}  ({len(all_pairs)} rows, "
          f"{n_sig} significant, {n_undef} without p-value)")

    if legacy:
        sig_df = posthoc_df[posthoc_df["significant"].eq(True)].drop(columns=["significant"])
        sig_file = os.path.join(out_dir, f"significant_pairs_{course}a{activity}.csv")
        sig_df.to_csv(sig_file, sep=";", index=False)
        print(f"[legacy] Significant pairs: {sig_file}  ({len(sig_df)} rows)")
        print(f"[legacy] Post-hoc matrices: {posthoc_dir}/")

    return omnibus_df, posthoc_df


def main():
    parser = argparse.ArgumentParser(description="Hypothesis tests across scenarios.")
    parser.add_argument("-c", "--course", type=int, default=CFG_COURSE)
    parser.add_argument("-a", "--activity", type=int, default=CFG_ACTIVITY)
    parser.add_argument("--min-n", type=int, default=2,
                        help="minimum patterns per scenario to include it (default: 2)")
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--legacy", action="store_true",
                        help="also write the older p-value matrices and significant pairs")
    args = parser.parse_args()

    try:
        run_tests(args.course, args.activity, min_n=args.min_n, alpha=args.alpha,
                  legacy=args.legacy)
    except FileNotFoundError as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
