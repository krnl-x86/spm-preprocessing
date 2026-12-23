"""Collect the paper's supplementary material into outputs/supplementary/.

Run after merge_results.py, viz/combined_patterns_boxplots.py, stats/scenario_hypothesis_tests.py and,
for the variant comparison, stats/variant_tests.py, stats/scenario_groups.py,
stats/grade_association.py --summary (with and without --all-students) and viz/variant_comparison.py.
Missing inputs are reported, not fatal.
"""

import os
import shutil
import sys

RESULTS_DIR = "outputs/results"
MERGED_DIR = os.path.join(RESULTS_DIR, "merged")
FIGURES_DIR = "outputs/figures/boxplots"
STATS_DIR = "outputs/stats"
VARIANT_STATS_DIR = os.path.join(STATS_DIR, "variants")
ALL_STUDENTS_STATS_DIR = os.path.join(STATS_DIR, "variants_all_students")
VARIANT_FIGURES_DIR = "outputs/figures/variants"
NOTEBOOK_HTML = "notebooks/scenario_hypothesis_tests.html"
OUT_DIR = "outputs/supplementary"

MERGED_FILES = ["general_info.csv", "top_k.csv", "total.csv"]
VARIANT_FILES = ["variant_metrics.csv", "variant_tests.csv", "long_marks.csv", "grade_summary.csv",
                 "grade_tests.csv", "grade_by_long.csv", "scenario_group_medians.csv",
                 "scenario_group_tests.csv", "scenario_medians.csv"]
ALL_STUDENTS_FILES = ["grade_summary.csv", "grade_tests.csv", "grade_by_long.csv"]
VARIANT_FIGURES = ["patterns_vs_f0.png", "jaccard_by_scenario.png", "long_marks.png", "grade_significance.png"]


def find_activities():
    pairs = []
    for course in sorted(os.listdir(RESULTS_DIR)):
        course_dir = os.path.join(RESULTS_DIR, course)
        if not course.isdigit() or not os.path.isdir(course_dir):
            continue
        for activity in sorted(os.listdir(course_dir)):
            if activity.isdigit() and os.path.isdir(os.path.join(course_dir, activity)):
                pairs.append((int(course), int(activity)))
    return pairs


def copy(src, dst, missing):
    if not os.path.exists(src):
        missing.append(src)
        return False
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    print(f"  {src} -> {dst}")
    return True


def main():
    pairs = find_activities()
    if not pairs:
        print(f"Error: no course/activity found in {RESULTS_DIR}.")
        sys.exit(1)

    missing = []

    print("== Merged CSVs ==")
    for filename in MERGED_FILES:
        copy(os.path.join(MERGED_DIR, filename),
             os.path.join(OUT_DIR, "csv", filename), missing)

    print("== Figures per course/activity ==")
    for course, activity in pairs:
        fig_dir = os.path.join(FIGURES_DIR, str(course), str(activity))
        prefix = f"{course}_activity{activity}"
        copy(os.path.join(fig_dir, f"patterns_bars_{course}a{activity}.png"),
             os.path.join(OUT_DIR, "figures", f"{prefix}_patterns_histogram.png"),
             missing)
        copy(os.path.join(fig_dir, f"boxplots_grid_{course}a{activity}.png"),
             os.path.join(OUT_DIR, "figures", f"{prefix}_metrics_boxplots.png"),
             missing)

    print("== Hypothesis tests ==")
    for course, activity in pairs:
        src_dir = os.path.join(STATS_DIR, str(course), str(activity))
        dst_dir = os.path.join(OUT_DIR, "stats", f"{course}_activity{activity}")
        copy(os.path.join(src_dir, f"omnibus_{course}a{activity}.csv"),
             os.path.join(dst_dir, "omnibus.csv"), missing)
        copy(os.path.join(src_dir, f"{course}_activity{activity}_posthoc.csv"),
             os.path.join(dst_dir, "posthoc.csv"), missing)

    print("== Variant comparison ==")
    for filename in VARIANT_FILES:
        copy(os.path.join(VARIANT_STATS_DIR, filename),
             os.path.join(OUT_DIR, "variants", filename), missing)
    for filename in ALL_STUDENTS_FILES:
        copy(os.path.join(ALL_STUDENTS_STATS_DIR, filename),
             os.path.join(OUT_DIR, "variants", "all_students", filename), missing)
    for filename in VARIANT_FIGURES:
        copy(os.path.join(VARIANT_FIGURES_DIR, filename),
             os.path.join(OUT_DIR, "variants", "figures", filename), missing)

    print("== Notebook ==")
    copy(NOTEBOOK_HTML,
         os.path.join(OUT_DIR, "notebook", os.path.basename(NOTEBOOK_HTML)),
         missing)

    if missing:
        print("\n[warning] not found (generate them and run again):")
        for path in missing:
            print(f"  - {path}")
    total = sum(len(files) for _, _, files in os.walk(OUT_DIR))
    print(f"\nSupplementary material in {OUT_DIR}: {total} files.")


if __name__ == "__main__":
    main()
