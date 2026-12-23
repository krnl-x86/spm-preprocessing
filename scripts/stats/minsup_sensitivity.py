"""How many patterns stage F0 yields with other minimum supports, in the 24 scenarios of every activity.

Mines the F0 sequences again with each minimum support and counts the patterns. Only the counts are
compared: the metrics of the patterns are not computed for the other values.

Writes to outputs/stats/sensitivity/:
    minsup_patterns.csv   one row per activity, scenario and minimum support
    minsup_summary.csv    one row per minimum support: median patterns and combinations without any pattern,
                          without and with Temporal Folding, the largest count in scenario 0, and the lowest
                          Spearman correlation, over the activities, between the scenarios' pattern counts
                          and those obtained with the reference support (8%)

Usage:
    python scripts/stats/minsup_sensitivity.py
    python scripts/stats/minsup_sensitivity.py --minsups 0.05 0.08 0.10 --jobs 2
"""

import argparse
import glob
import json
import os
import sys
from multiprocessing import Pool

import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, "src")
from spm.config import MINSUP
from spm.mining import prefix_mining
from spm.pipeline import variant_dirs
from spm.sceneries import SCENERY_DEFINITIONS

OUT_DIR = "outputs/stats/sensitivity"
MINSUPS = [0.05, 0.06, 0.08, 0.10, 0.12, 0.15, 0.20]
FOLDED = {i for i, s in enumerate(SCENERY_DEFINITIONS) if s["tf"]}


def count_patterns(job):
    path, course, activity, scenario, minsup = job
    with open(path) as f:
        sequences = [[e["event"] for e in session] for user in json.load(f) for session in user["events"]]
    by_length = prefix_mining(sequences, minsup)
    return dict(course=course, activity=activity, scenario=scenario, minsup=minsup, sequences=len(sequences),
                patterns=sum(len(p) for p in by_length), longest=len(by_length))


def build_jobs(minsups):
    jobs = []
    for path in glob.glob(f"{variant_dirs('F0')['sceneries']}/[0-9]*/[0-9]*/[0-9]*-*.json"):
        course, activity, name = path.split(os.sep)[-3:]
        jobs += [(path, int(course), int(activity), int(name.split("-")[0]), m) for m in minsups]
    return jobs


def summarize(d):
    counts = d.pivot_table(index=["course", "activity"], columns=["minsup", "scenario"], values="patterns")
    rows = []
    for minsup, g in d.groupby("minsup"):
        folded = g.scenario.isin(FOLDED)
        rho = [spearmanr(row[minsup], row[MINSUP]).statistic for _, row in counts.iterrows()]
        rows.append(dict(minsup=minsup, median_without_tf=g[~folded].patterns.median(),
                         median_with_tf=g[folded].patterns.median(),
                         empty_without_tf=int((g[~folded].patterns == 0).sum()),
                         empty_with_tf=int((g[folded].patterns == 0).sum()),
                         largest_scenario_0=g[g.scenario == 0].patterns.max(), min_spearman=min(rho)))
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Number of F0 patterns by minimum support.")
    parser.add_argument("--minsups", type=float, nargs="+", default=MINSUPS,
                        help="Minimum support fractions (the reference, 0.08, is always included)")
    parser.add_argument("--jobs", type=int, default=4, help="Parallel processes (default: 4)")
    args = parser.parse_args()
    jobs = build_jobs(sorted({*args.minsups, MINSUP}))
    if not jobs:
        sys.exit(f"No sequences in {variant_dirs('F0')['sceneries']}/; run `spm pipeline` first.")
    with Pool(args.jobs) as pool:
        d = pd.DataFrame(pool.map(count_patterns, jobs, chunksize=1))
    d = d.sort_values(["course", "activity", "scenario", "minsup"], ignore_index=True)
    summary = summarize(d)
    os.makedirs(OUT_DIR, exist_ok=True)
    d.to_csv(f"{OUT_DIR}/minsup_patterns.csv", sep=";", index=False)
    summary.to_csv(f"{OUT_DIR}/minsup_summary.csv", sep=";", index=False)
    print(summary.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
