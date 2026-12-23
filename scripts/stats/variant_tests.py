"""Compare the variants (F0, F1, F2, F2-P75) on the 12 base scenarios of every course/activity.

For each variant, activity and base scenario it collects the structural metrics of general_info.csv,
including the Jaccard distance as defined in the dissertation's Method (each pattern's mean distance to
the other patterns of the same size, averaged over the patterns: avg_jaccard_distance, not the all-pairs
jaccard_diversity), the means over the patterns of I-Support, I-Support / Support, Mean Time Span (hours)
and Mean Grade (% of the maximum grade), the share of patterns with :long, how many patterns of F0 and F1 are kept, and the Kendall tau of
F0's 20 most frequent patterns. Every pair of variants is then compared with a paired Wilcoxon test
over the activity x scenario pairs, with the rank-biserial correlation as effect size.

Writes to outputs/stats/variants/:
    variant_metrics.csv   one row per variant, activity and scenario
    variant_tests.csv     one row per metric and pair of variants
    long_marks.csv        :long threshold and share of marked events per action (scenario 0)

Usage:
    python scripts/stats/variant_tests.py
"""

import glob
import itertools
import os
import sys

import pandas as pd
from scipy.stats import kendalltau, wilcoxon

sys.path.insert(0, "src")
from spm.pipeline import variant_dirs
from spm.sceneries import BASE_SCENARIOS, VARIANTS

OUT_DIR = "outputs/stats/variants"
METRICS = ["patterns", "seq_len", "pat_len", "jaccard", "support_pct", "isupport", "isupport_ratio",
           "time_span_h", "grade_pct", "long_share", "kept_from_F0", "kept_from_F1", "top20_tau_F0"]
TESTED = ["patterns", "seq_len", "pat_len", "jaccard", "support_pct", "isupport", "isupport_ratio",
          "time_span_h", "grade_pct", "kept_from_F0", "top20_tau_F0"]


def first_number(value):
    """``"5.57 (+- 1.71)"`` -> 5.57."""
    return float(str(value).split()[0])


def load_patterns(results_dir, course, activity, scenario):
    path = glob.glob(f"{results_dir}/{course}/{activity}/csv/{scenario}-*.csv")[0]
    return pd.read_csv(path, sep=";").set_index("sequence")


def activities():
    root = variant_dirs("F1")["results"]
    return sorted(tuple(p.split(os.sep)[-2:]) for p in glob.glob(f"{root}/*/*") if os.path.isdir(p))


def collect(variants):
    rows = []
    for course, activity in activities():
        info = {v: pd.read_csv(f"{variant_dirs(v)['results']}/{course}/{activity}/general_info.csv", sep=";")
                .set_index("scenery") for v in variants}
        for scenario in BASE_SCENARIOS:
            pats = {v: load_patterns(variant_dirs(v)["results"], course, activity, scenario) for v in variants}
            top20 = list(pats["F0"].sort_values("s_support", ascending=False).index[:20])
            for v in variants:
                g, idx, pt = info[v].loc[scenario], set(pats[v].index), pats[v]
                support = pt.s_support
                rows.append(dict(
                    variant=v, course=int(course), activity=int(activity), scenario=scenario,
                    patterns=len(idx), seq_len=first_number(g.average_sequence_length),
                    pat_len=first_number(g.average_pattern_length), jaccard=first_number(g.avg_jaccard_distance),
                    support_pct=g.s_support_percentage, time_span=g.time_span_in_days,
                    isupport=pt.i_support.mean(), isupport_ratio=(pt.i_support / pt.s_support).mean(),
                    time_span_h=pt.avg_time_span.mean() / 3600, grade_pct=100 * (pt.grade_avg / pt.max_grade).mean(),
                    long_share=sum(":long" in p for p in idx) / len(idx) * 100,
                    kept_from_F0=len(idx & set(pats["F0"].index)) / len(pats["F0"]) * 100,
                    kept_from_F1=len(idx & set(pats["F1"].index)) / len(pats["F1"]) * 100,
                    top20_tau_F0=kendalltau(pats["F0"].loc[top20, "s_support"],
                                            [support.get(p, 0) for p in top20]).statistic,
                ))
    return pd.DataFrame(rows)


def paired_tests(metrics, variants, tested):
    wide = metrics.pivot_table(index=["course", "activity", "scenario"], columns="variant", values=tested)
    rows = []
    for metric in tested:
        for a, b in itertools.combinations(variants, 2):
            x, y = wide[metric][a], wide[metric][b]
            diff = y - x
            nonzero = diff[diff != 0]
            p = wilcoxon(x, y).pvalue if len(nonzero) else 1.0
            ranks = nonzero.abs().rank()
            rb = (ranks[nonzero > 0].sum() - ranks[nonzero < 0].sum()) / ranks.sum() if len(nonzero) else 0.0
            rows.append(dict(metric=metric, a=a, b=b, n=len(diff), median_a=x.median(), median_b=y.median(),
                             median_diff=diff.median(), b_above=int((diff > 0).sum()),
                             b_below=int((diff < 0).sum()), p=p, rank_biserial=rb))
    return pd.DataFrame(rows)


def long_marks(variants):
    rows = []
    for v in variants:
        if VARIANTS[v]["long"] is None:
            continue
        stats = pd.concat([pd.read_csv(f, sep=";")
                           for f in glob.glob(f"{variant_dirs(v)['sceneries']}/*/*/filter_stats.csv")])
        zero = stats[stats.scenery == "0-zero"]
        g = zero.groupby("action")
        df = g[["events", "removed", "long"]].sum()
        df["long_pct_of_kept"] = df.long / (df.events - df.removed) * 100
        df["median_threshold_s"] = g.long_threshold_s.median()
        rows.append(df.reset_index().assign(variant=v, emptied_users_max=stats.emptied_users.max()))
    return pd.concat(rows, ignore_index=True)


def main():
    variants = [v for v in VARIANTS if os.path.isdir(variant_dirs(v)["results"])]
    print(f"Variants: {variants}")
    os.makedirs(OUT_DIR, exist_ok=True)
    metrics = collect(variants)
    metrics.to_csv(f"{OUT_DIR}/variant_metrics.csv", sep=";", index=False)
    tests = paired_tests(metrics, variants, TESTED)
    tests.to_csv(f"{OUT_DIR}/variant_tests.csv", sep=";", index=False)
    marks = long_marks(variants)
    marks.to_csv(f"{OUT_DIR}/long_marks.csv", sep=";", index=False)

    same_span = metrics.pivot_table(index=["course", "activity", "scenario"], columns="variant", values="time_span")
    print("time span equal to F0:", {v: bool((same_span[v] == same_span["F0"]).all()) for v in variants})
    print(metrics.groupby("variant")[METRICS].median().round(2).to_string())
    print(f"\n{OUT_DIR}: variant_metrics.csv ({len(metrics)} rows), variant_tests.csv ({len(tests)} rows), "
          f"long_marks.csv ({len(marks)} rows)")


if __name__ == "__main__":
    main()
