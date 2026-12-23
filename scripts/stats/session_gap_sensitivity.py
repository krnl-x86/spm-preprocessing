"""How many sessions Temporal Folding yields with other session gaps, in every activity.

Folds the sequences of scenario 0 of stage F0 with each gap and compares the number of sessions with that
of the reference gap (60 minutes). It also reports the share of the quiz attempts directly followed by a
submission that each gap would separate from it.

Writes to outputs/stats/sensitivity/:
    session_gap.csv   one row per activity and gap

Usage:
    python scripts/stats/session_gap_sensitivity.py
    python scripts/stats/session_gap_sensitivity.py --gaps 30 60 120
"""

import argparse
import glob
import json
import os
import sys

import pandas as pd

sys.path.insert(0, "src")
from spm.pipeline import variant_dirs
from spm.simplification import temporal_folding

OUT_DIR = "outputs/stats/sensitivity"
GAPS = [30, 45, 60, 90, 120]
REFERENCE = 60


def measure(sequences, gap):
    attempts = [b["time"] - a["time"] for seq in sequences for a, b in zip(seq, seq[1:])
                if (a["event"], b["event"]) == ("assignment_try", "assignment_sub")]
    return dict(gap_minutes=gap, students=len(sequences),
                sessions=sum(len(temporal_folding(seq, gap * 60)) for seq in sequences),
                attempts_split_pct=100 * sum(t > gap * 60 for t in attempts) / len(attempts))


def main():
    parser = argparse.ArgumentParser(description="Number of sessions by session gap.")
    parser.add_argument("--gaps", type=int, nargs="+", default=GAPS,
                        help="Session gaps in minutes (the reference, 60, is always included)")
    args = parser.parse_args()
    rows = []
    for path in sorted(glob.glob(f"{variant_dirs('F0')['sceneries']}/[0-9]*/[0-9]*/0-*.json")):
        course, activity = path.split(os.sep)[-3:-1]
        with open(path) as f:
            sequences = [[e for session in user["events"] for e in session] for user in json.load(f)]
        measured = [measure(sequences, gap) for gap in sorted({*args.gaps, REFERENCE})]
        reference = next(m["sessions"] for m in measured if m["gap_minutes"] == REFERENCE)
        rows += [dict(course=int(course), activity=int(activity), **m,
                      change_pct=100 * (m["sessions"] / reference - 1)) for m in measured]
    if not rows:
        sys.exit(f"No sequences in {variant_dirs('F0')['sceneries']}/; run `spm pipeline` first.")
    d = pd.DataFrame(rows)
    os.makedirs(OUT_DIR, exist_ok=True)
    d.to_csv(f"{OUT_DIR}/session_gap.csv", sep=";", index=False)
    print(d.groupby("gap_minutes")[["change_pct", "attempts_split_pct"]].agg(["min", "max"]).round(1).to_string())


if __name__ == "__main__":
    main()
