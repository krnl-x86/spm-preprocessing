"""Compare the variants within groups of base scenarios: no MSP or TF, MSP, and TF.

The 12 base scenarios form three groups of four, by whether they use Multilevel Sequential Patterns
(MSP) or Temporal Folding (TF); no base scenario uses both. Each group holds the same four combinations
of CHCE and Spell (neither, CHCE only, Spell only, both), so a difference between groups comes from
MSP or TF and not from an unequal share of the other strategies:

    no MSP or TF   0 (none)   7 (CHCE)   11 (Spell)   10 (CHCE + Spell)
    MSP            4          3          9            8
    TF            19         18          23           22

For each variant, activity and scenario it summarizes the mined patterns: number of patterns, mean
pattern size, mean Support (% of the students), mean I-Support / Support, mean Jaccard distance (each
pattern's mean distance to the other patterns of the same size, the avg_jaccard_distance of
general_info.csv) and the share of patterns with a :long event. For each group it then takes the median
over its activity x scenario combinations (7 activities x 4 scenarios = 28) and compares consecutive
variants with a paired Wilcoxon signed-rank test, with the rank-biserial correlation as effect size.

It also writes the median of each scenario over the activities, because a group can mix scenarios that
change in opposite directions.

Usage:
    python scripts/stats/scenario_groups.py                         # F0 -> F1 -> F2
    python scripts/stats/scenario_groups.py --variants F1 F2 F2-P75

Writes to outputs/stats/variants/:
    scenario_group_metrics.csv   one row per variant, activity and scenario, with its group
    scenario_group_medians.csv   median per group and variant
    scenario_group_tests.csv     Wilcoxon between consecutive variants, per group and metric
    scenario_medians.csv         median per scenario and variant
"""

import argparse
import glob
import os
import sys

import pandas as pd
from scipy.stats import wilcoxon

sys.path.insert(0, "src")
from spm.pipeline import variant_dirs
from spm.sceneries import BASE_SCENARIOS, SCENERY_DEFINITIONS, VARIANTS

OUT_DIR = "outputs/stats/variants"
METRICS = ["patterns", "pattern_size", "support_pct", "isupport_ratio", "jaccard", "long_share"]
GROUP_ORDER = ["no MSP or TF", "MSP", "TF"]


def group_of(scenario):
    definition = SCENERY_DEFINITIONS[scenario]
    if definition["multilevel"] and definition["tf"]:
        return "MSP and TF"
    if definition["multilevel"]:
        return "MSP"
    if definition["tf"]:
        return "TF"
    return "no MSP or TF"


def first_number(value):
    return float(str(value).split()[0])


def collect(variant):
    results = variant_dirs(variant)["results"]
    rows = []
    for activity_dir in sorted(glob.glob(f"{results}/[0-9]*/[0-9]*")):
        course, activity = activity_dir.split(os.sep)[-2:]
        patterns = pd.read_csv(f"{activity_dir}/total.csv", sep=";")
        info = pd.read_csv(f"{activity_dir}/general_info.csv", sep=";").set_index("scenery")
        for scenario in BASE_SCENARIOS:
            p = patterns[patterns.scenery == scenario]
            if p.empty or scenario not in info.index:
                continue
            rows.append(dict(variant=variant, course=int(course), activity=int(activity), scenario=scenario,
                             group=group_of(scenario), patterns=len(p), pattern_size=p.sequence_size.mean(),
                             support_pct=float(info.loc[scenario, "s_support_percentage"]),
                             isupport_ratio=(p.i_support / p.s_support).mean(),
                             jaccard=first_number(info.loc[scenario, "avg_jaccard_distance"]),
                             long_share=100 * p.sequence.str.contains(":long", regex=False).mean()))
    if not rows:
        print(f"[warning] no results for {variant} in {results}")
    return rows


def paired_test(x, y):
    diff = (y - x).dropna()
    nonzero = diff[diff != 0]
    if len(nonzero) < 5:
        return dict(n=len(diff), b_above=int((diff > 0).sum()), b_below=int((diff < 0).sum()),
                    p=float("nan"), rank_biserial=float("nan"))
    ranks = nonzero.abs().rank()
    rb = (ranks[nonzero > 0].sum() - ranks[nonzero < 0].sum()) / ranks.sum()
    return dict(n=len(diff), b_above=int((diff > 0).sum()), b_below=int((diff < 0).sum()),
                p=wilcoxon(nonzero).pvalue, rank_biserial=rb)


def main():
    parser = argparse.ArgumentParser(description="Compare variants within groups of base scenarios.")
    parser.add_argument("--variants", nargs="+", choices=list(VARIANTS), default=["F0", "F1", "F2"],
                        help="Variants in order; each one is tested against the previous one")
    args = parser.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)

    data = pd.DataFrame([row for v in args.variants for row in collect(v)])
    data.to_csv(f"{OUT_DIR}/scenario_group_metrics.csv", sep=";", index=False)

    medians = data.groupby(["group", "variant"])[METRICS].median()
    medians["combinations"] = data.groupby(["group", "variant"]).size()
    medians = medians.reindex(pd.MultiIndex.from_product([GROUP_ORDER, args.variants],
                                                         names=["group", "variant"])).dropna(how="all")
    medians.reset_index().to_csv(f"{OUT_DIR}/scenario_group_medians.csv", sep=";", index=False)

    keys = ["course", "activity", "scenario"]
    rows = []
    for a, b in zip(args.variants, args.variants[1:]):
        x = data[data.variant == a].set_index(keys)
        y = data[data.variant == b].set_index(keys)
        common = x.index.intersection(y.index)
        for group in GROUP_ORDER:
            idx = [k for k in common if group_of(k[2]) == group]
            for metric in METRICS:
                xs, ys = x.loc[idx, metric], y.loc[idx, metric]
                rows.append(dict(group=group, metric=metric, a=a, b=b, median_a=xs.median(), median_b=ys.median(),
                                 **paired_test(xs, ys)))
    tests = pd.DataFrame(rows)
    tests.to_csv(f"{OUT_DIR}/scenario_group_tests.csv", sep=";", index=False)

    per_scenario = data.groupby(["scenario", "group", "variant"])[METRICS].median().reset_index()
    per_scenario.to_csv(f"{OUT_DIR}/scenario_medians.csv", sep=";", index=False)

    with pd.option_context("display.width", 160):
        print(medians.round(2).to_string())
        print()
        print(tests.assign(p=tests.p.map(lambda v: f"{v:.3g}"))
              [["group", "metric", "a", "b", "median_a", "median_b", "b_above", "b_below", "p", "rank_biserial"]]
              .round(2).to_string(index=False))
    print(f"\n{OUT_DIR}: scenario_group_metrics.csv, scenario_group_medians.csv, "
          "scenario_group_tests.csv, scenario_medians.csv")


if __name__ == "__main__":
    main()
