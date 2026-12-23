"""Do long events (:long, stage F2) add information about grades?

Reads the per-pattern CSVs of grade_association.py (all students) and the F1 and F2 sequences, and writes
three comparisons. With --variant F2-P75, F2-P75 takes the place of F2 in all of them.

1. Share of patterns associated with grades (q < 0.05), with and without a :long event, within each
   activity and scenario. Pooling all patterns would be misleading, because the patterns with long
   events concentrate in the activities where most patterns are associated with grades.
2. For each type of long event, the r of each F2 pattern with the suffix against the r of the same
   pattern without it in F1, with the median of each activity and scenario as the paired observation.
   1 and 2 use the Wilcoxon signed-rank test.
3. Among the students who viewed an event type at least once (scenario 0 of F2), the grades of those with
   and without a long view, stratified by the number of views (1, 2, 3, 4-5, 6-9, 10-19, 20 or more).
   Students who view more often are more likely to have a long view, so the unstratified comparison mixes
   duration with frequency. The stratified test is the van Elteren test (Mann-Whitney U combined over
   strata with weights 1 / (N + 1)); strata with fewer than 5 students in either group are left out. The
   Benjamini-Hochberg q-values are computed over the activities, for each event type.

Usage:
    python scripts/stats/grade_association.py --all-students --variants F1 F2   # if the CSVs are missing
    python scripts/stats/long_events_grades.py                    # F2
    python scripts/stats/long_events_grades.py --variant F2-P75   # sensitivity to the percentile

Writes to outputs/stats/variants_all_students/ (with the suffix _F2-P75 in the names for that variant):
    long_share_tests.csv        comparison 1
    long_by_type_tests.csv      comparison 2, one row per event type
    long_stratified_tests.csv   comparison 3, one row per event type and activity
"""

import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control, mannwhitneyu, norm, rankdata, wilcoxon

sys.path.insert(0, "src")
from spm.pipeline import variant_dirs

OUT_DIR = "outputs/stats/variants_all_students"
ALPHA = 0.05
KEYS = ["course", "activity", "scenario"]
EVENT_TYPES = ["forum_vis", "resource_vis", "assignment_vis"]
STRATA_EDGES = [0, 1, 2, 3, 5, 9, 19, np.inf]
MIN_GROUP = 5


def rank_biserial(values, has):
    """r of Mann-Whitney U: positive when the students in `has` tend to have higher values."""
    n1, n0 = has.sum(), (~has).sum()
    return 2 * (rankdata(values)[has].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1


def van_elteren(values, has, strata, min_group=MIN_GROUP):
    """Stratified Mann-Whitney U. Returns the two-sided p, the weighted mean r and the students used."""
    values, has, strata = np.asarray(values, float), np.asarray(has, bool), np.asarray(strata)
    total = variance = 0.0
    rs, weights, used = [], [], 0
    for stratum in np.unique(strata):
        x, h = values[strata == stratum], has[strata == stratum]
        n1, n0, n = h.sum(), (~h).sum(), len(x)
        if min(n1, n0) < min_group:
            continue
        ranks, w = rankdata(x), 1 / (n + 1)
        total += w * (ranks[h].sum() - n1 * (n + 1) / 2)
        variance += w**2 * n1 * n0 / (n * (n - 1)) * ((ranks**2).sum() - n * (n + 1) ** 2 / 4)
        rs.append(rank_biserial(x, h))
        weights.append(n1 * n0 / (n + 1))
        used += n
    if variance == 0:
        return np.nan, np.nan, used
    return 2 * norm.sf(abs(total / np.sqrt(variance))), np.average(rs, weights=weights), used


def paired(x, y):
    diff = y - x
    return dict(n=len(diff), median_a=x.median(), median_b=y.median(), b_above=int((diff > 0).sum()),
                b_below=int((diff < 0).sum()), p=wilcoxon(x, y).pvalue)


def load(variant):
    d = pd.read_csv(f"{OUT_DIR}/grade_association_{variant}.csv", sep=";")
    d["sig"] = d.q < ALPHA
    return d


def share_tests(f2):
    share = f2.pivot_table(index=KEYS, columns=f2.pattern.str.contains(":long", regex=False),
                           values="sig", aggfunc="mean").dropna()
    return pd.DataFrame([dict(a="without :long", b="with :long", **paired(share[False], share[True]))])


def by_type_tests(f1, f2, variant="F2"):
    long = f2.assign(type=f2.pattern.str.extract(r"([a-z]+_[a-z]+)[A-Z_]*:long", expand=False)).dropna(subset=["type"])
    long["plain"] = long.pattern.str.replace(":long", "", regex=False)
    pairs = long.merge(f1[KEYS + ["pattern", "r"]].rename(columns={"pattern": "plain", "r": "r_plain"}),
                       on=KEYS + ["plain"])
    rows = []
    for event in EVENT_TYPES:
        medians = pairs[pairs.type == event].groupby(KEYS)[["r_plain", "r"]].median()
        rows.append(dict(type=event, patterns=int((long.type == event).sum()),
                         share_associated=long[long.type == event].sig.mean(),
                         a="F1, no suffix", b=f"{variant}, :long", **paired(medians.r_plain, medians.r)))
    return pd.DataFrame(rows)


def stratified_tests(variant="F2"):
    rows = []
    for path in sorted(glob.glob(f"{variant_dirs(variant)['sceneries']}/[0-9]*/[0-9]*/0-*.json")):
        course, activity = path.split(os.sep)[-3:-1]
        users = json.load(open(path))
        grades = np.array([float(u["grade"]) / float(u["max_grade"]) for u in users])
        events = [[e["event"] for session in u["events"] for e in session] for u in users]
        for event in EVENT_TYPES:
            views = np.array([sum(e in (event, f"{event}:long") for e in seq) for seq in events])
            long = np.array([f"{event}:long" in seq for seq in events])
            viewed = views > 0
            g, has = grades[viewed], long[viewed]
            strata = pd.cut(views[viewed], STRATA_EDGES, labels=False)
            p, r, used = van_elteren(g, has, strata)
            rows.append(dict(type=event, course=int(course), activity=int(activity), viewed=int(viewed.sum()),
                             long=int(has.sum()), grade_long=g[has].mean(), grade_other=g[~has].mean(),
                             r=rank_biserial(g, has), p=mannwhitneyu(g[has], g[~has]).pvalue,
                             stratified_n=used, stratified_r=r, stratified_p=p))
    d = pd.DataFrame(rows).sort_values(["type", "course", "activity"], ignore_index=True)
    d["stratified_q"] = d.groupby("type").stratified_p.transform(lambda p: false_discovery_control(p, method="bh"))
    return d


def main():
    parser = argparse.ArgumentParser(description="Grade association of the patterns and visits with long events.")
    parser.add_argument("--variant", choices=["F2", "F2-P75"], default="F2")
    variant = parser.parse_args().variant
    suffix = "" if variant == "F2" else f"_{variant}"
    f1, f2 = load("F1"), load(variant)
    for name, table in [("long_share_tests", share_tests(f2)), ("long_by_type_tests", by_type_tests(f1, f2, variant)),
                        ("long_stratified_tests", stratified_tests(variant))]:
        table.to_csv(f"{OUT_DIR}/{name}{suffix}.csv", sep=";", index=False)
        print(f"\n{OUT_DIR}/{name}{suffix}.csv\n{table.round(4).to_string(index=False)}")


if __name__ == "__main__":
    main()
