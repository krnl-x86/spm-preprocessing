"""Grade association of every mined pattern, per variant, and paired comparison of the variants.

For each pattern of a base scenario it compares the normalized grades of the students whose sequence
contains the pattern with those of the students whose sequence does not (two-sided Mann-Whitney U),
with the rank-biserial correlation r as effect size and Benjamini-Hochberg q-values within each
activity and scenario. Every student in the sequences submitted the assignment. By default only
students with a grade above 0 are used; with --all-students the 2-4% of students per assignment who
scored 0 are also included, and the results go to a separate folder, so both analyses can be kept.

Usage:
    python scripts/stats/grade_association.py --variants F0 F1 F2 F2-P75   # one CSV per variant
    python scripts/stats/grade_association.py --summary                     # compare the CSVs
    python scripts/stats/grade_association.py --all-students --variants F0 F1 F2 --summary

Writes to outputs/stats/variants/ (grade above 0) or outputs/stats/variants_all_students/ (--all-students):
    grade_association_{variant}.csv   one row per pattern, activity and scenario
    grade_summary.csv                 per variant, activity and scenario: significant share, |r|
    grade_tests.csv                   paired Wilcoxon of the summary metrics for every pair of variants
    grade_by_long.csv                 F2 variants: significant share and |r| with and without :long
"""

import argparse
import glob
import itertools
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control, mannwhitneyu, wilcoxon

sys.path.insert(0, "src")
from spm.pipeline import variant_dirs
from spm.sceneries import BASE_SCENARIOS, VARIANTS

OUT_DIR = "outputs/stats/variants"
ALL_STUDENTS_DIR = "outputs/stats/variants_all_students"
ALPHA = 0.05


def contains(sequence, pattern):
    it = iter(sequence)
    return all(event in it for event in pattern)


def output_dir(all_students):
    return ALL_STUDENTS_DIR if all_students else OUT_DIR


def test_variant(variant, all_students=False):
    dirs = variant_dirs(variant)
    out = []
    for course_dir in sorted(glob.glob(f"{dirs['results']}/[0-9]*/[0-9]*")):
        course, activity = course_dir.split(os.sep)[-2:]
        for scenario in BASE_SCENARIOS:
            users = json.load(open(glob.glob(f"{dirs['sceneries']}/{course}/{activity}/{scenario}-*.json")[0]))
            if not all_students:
                users = [u for u in users if float(u["grade"]) > 0]
            seqs = [[[e["event"] for e in session] for session in u["events"]] for u in users]
            grades = np.array([float(u["grade"]) / float(u["max_grade"]) for u in users])
            patterns = pd.read_csv(glob.glob(f"{dirs['results']}/{course}/{activity}/csv/{scenario}-*.csv")[0], sep=";")
            rows = []
            for p in patterns.itertuples():
                pattern = p.sequence.split(">")
                has = np.array([any(contains(s, pattern) for s in u) for u in seqs])
                n1 = int(has.sum())
                if 0 < n1 < len(has):
                    u_stat, pv = mannwhitneyu(grades[has], grades[~has], alternative="two-sided")
                    r = 2 * u_stat / (n1 * (len(has) - n1)) - 1
                else:
                    pv, r = 1.0, 0.0
                rows.append(dict(variant=variant, course=int(course), activity=int(activity), scenario=scenario,
                                 pattern=p.sequence, size=len(pattern), s_support=p.s_support, students=n1,
                                 student_share=n1 / len(has), grade_in=grades[has].mean() if n1 else np.nan,
                                 grade_out=grades[~has].mean() if n1 < len(has) else np.nan, r=r, p=pv))
            df = pd.DataFrame(rows)
            df["q"] = false_discovery_control(df.p, method="bh")
            out.append(df)
        print(f"  {variant} {course}/{activity} done", flush=True)
    result = pd.concat(out, ignore_index=True)
    path = f"{output_dir(all_students)}/grade_association_{variant}.csv"
    result.to_csv(path, sep=";", index=False)
    print(f"{path}: {len(result)} patterns")


def summarize(out_dir=OUT_DIR):
    frames = [pd.read_csv(f, sep=";") for v in VARIANTS
              for f in glob.glob(f"{out_dir}/grade_association_{v}.csv")]
    d = pd.concat(frames, ignore_index=True)
    variants = [v for v in VARIANTS if v in set(d.variant)]
    d["sig"] = d.q < ALPHA
    d["abs_r"] = d.r.abs()
    d["long"] = d.pattern.str.contains(":long", regex=False)

    def stats(g):
        sig = g[g.sig]
        return pd.Series(dict(patterns=len(g), significant=int(g.sig.sum()), share=g.sig.mean(),
                              median_abs_r=sig.abs_r.median() if len(sig) else 0.0,
                              top10_abs_r=g.abs_r.nlargest(10).mean(), negative=int((sig.r < 0).sum())))

    summary = d.groupby(["variant", "course", "activity", "scenario"]).apply(stats, include_groups=False).reset_index()
    summary.to_csv(f"{out_dir}/grade_summary.csv", sep=";", index=False)

    wide = summary.pivot_table(index=["course", "activity", "scenario"], columns="variant",
                               values=["significant", "share", "median_abs_r", "top10_abs_r"])
    rows = []
    for metric in ["significant", "share", "median_abs_r", "top10_abs_r"]:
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
    tests = pd.DataFrame(rows)
    tests.to_csv(f"{out_dir}/grade_tests.csv", sep=";", index=False)

    long_variants = [v for v in variants if VARIANTS[v]["long"] is not None]
    by_long = (d[d.variant.isin(long_variants)].groupby(["variant", "long"]).apply(stats, include_groups=False)
               .reset_index())
    by_long.to_csv(f"{out_dir}/grade_by_long.csv", sep=";", index=False)

    overall = d.groupby("variant").apply(stats, include_groups=False).loc[variants]
    print(overall.round(3).to_string())
    print(by_long.round(3).to_string())
    print(f"\n{out_dir}: grade_summary.csv, grade_tests.csv, grade_by_long.csv")


def main():
    parser = argparse.ArgumentParser(description="Grade association of the mined patterns, per variant.")
    parser.add_argument("--variants", nargs="+", choices=list(VARIANTS), default=[])
    parser.add_argument("--all-students", action="store_true",
                        help=f"Also use students with grade 0 (reads and writes {ALL_STUDENTS_DIR}/)")
    parser.add_argument("--summary", action="store_true", help="Compare the per-variant CSVs already written")
    args = parser.parse_args()
    out_dir = output_dir(args.all_students)
    os.makedirs(out_dir, exist_ok=True)
    for variant in args.variants:
        test_variant(variant, all_students=args.all_students)
    if args.summary:
        summarize(out_dir)


if __name__ == "__main__":
    main()
