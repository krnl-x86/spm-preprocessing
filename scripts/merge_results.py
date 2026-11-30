"""Merge general_info, top_k and total CSVs of every variant and course/activity into outputs/results/merged/.

Each merged CSV starts with ``variant``, ``course`` and ``activity`` columns. Variants whose results
folder does not exist (see ``spm.sceneries.VARIANTS``) are skipped; ``--variants`` picks some of them.

Usage:
    python scripts/merge_results.py
    python scripts/merge_results.py --variants F0 F1
"""

import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, "src")
from spm.pipeline import variant_dirs
from spm.sceneries import VARIANTS

MERGED_DIR = os.path.join("outputs", "results", "merged")
FILES = ["general_info.csv", "top_k.csv", "total.csv"]


def find_activities(results_dir):
    pairs = []
    for course in sorted(os.listdir(results_dir)):
        course_dir = os.path.join(results_dir, course)
        if not course.isdigit() or not os.path.isdir(course_dir):
            continue
        for activity in sorted(os.listdir(course_dir)):
            if activity.isdigit() and os.path.isdir(os.path.join(course_dir, activity)):
                pairs.append((int(course), int(activity)))
    return pairs


def main():
    parser = argparse.ArgumentParser(description="Merge the results of every variant and activity.")
    parser.add_argument("--variants", nargs="+", choices=list(VARIANTS), default=list(VARIANTS))
    args = parser.parse_args()

    found = {}
    for variant in args.variants:
        results_dir = variant_dirs(variant)["results"]
        if os.path.isdir(results_dir) and find_activities(results_dir):
            found[variant] = (results_dir, find_activities(results_dir))
            print(f"{variant}: {['%s/%s' % p for p in found[variant][1]]}")
        else:
            print(f"[warning] {variant}: no results in {results_dir}; skipping.")
    if not found:
        print("Error: no results found.")
        sys.exit(1)

    os.makedirs(MERGED_DIR, exist_ok=True)
    for filename in FILES:
        frames = []
        for variant, (results_dir, pairs) in found.items():
            for course, activity in pairs:
                path = os.path.join(results_dir, str(course), str(activity), filename)
                if not os.path.exists(path):
                    print(f"[warning] {path} not found; skipping.")
                    continue
                df = pd.read_csv(path, sep=";")
                df.insert(0, "variant", variant)
                df.insert(1, "course", course)
                df.insert(2, "activity", activity)
                frames.append(df)

        merged = pd.concat(frames, ignore_index=True)
        out_path = os.path.join(MERGED_DIR, filename)
        merged.to_csv(out_path, sep=";", index=False)
        print(f"{out_path}: {len(merged)} rows ({len(frames)} variant/activity pairs)")


if __name__ == "__main__":
    main()
