"""Merge general_info, top_k and total CSVs of every course/activity into outputs/results/merged/."""

import os
import sys

import pandas as pd

RESULTS_DIR = "outputs/results"
MERGED_DIR = os.path.join(RESULTS_DIR, "merged")
FILES = ["general_info.csv", "top_k.csv", "total.csv"]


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


def main():
    pairs = find_activities()
    if not pairs:
        print(f"Error: no course/activity found in {RESULTS_DIR}.")
        sys.exit(1)
    print(f"Activities found: {['%s/%s' % p for p in pairs]}")

    os.makedirs(MERGED_DIR, exist_ok=True)
    for filename in FILES:
        frames = []
        for course, activity in pairs:
            path = os.path.join(RESULTS_DIR, str(course), str(activity), filename)
            if not os.path.exists(path):
                print(f"[warning] {path} not found; skipping.")
                continue
            df = pd.read_csv(path, sep=";")
            df.insert(0, "course", course)
            df.insert(1, "activity", activity)
            frames.append(df)

        merged = pd.concat(frames, ignore_index=True)
        out_path = os.path.join(MERGED_DIR, filename)
        merged.to_csv(out_path, sep=";", index=False)
        print(f"{out_path}: {len(merged)} rows ({len(frames)} activities)")


if __name__ == "__main__":
    main()
