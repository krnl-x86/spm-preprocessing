"""Boxplots of sequence size per assignment for courses 2060 and 2065 (Fig. 2 of the paper).

Sequence size = number of events of each student in scenario 0-zero, read from
``outputs/sceneries/{course}/{activity}/0-zero.json``. Also prints the summary of each assignment.
"""
import json
import os

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from spm.pipeline import ASSIGNMENT_IDS

COURSES = {2060: ("boxplot_jobs.png", "#4c72b0"), 2065: ("boxplot_db.png", "#dd8452")}


def sequence_sizes(course, activity):
    with open(f"outputs/sceneries/{course}/{activity}/0-zero.json", encoding="utf-8") as f:
        users = json.load(f)
    return [sum(len(session) for session in user["events"]) for user in users]


def main():
    sns.set_theme(style="whitegrid")
    os.makedirs("outputs/figures", exist_ok=True)
    for course, (name, color) in COURSES.items():
        df = pd.concat(
            pd.DataFrame({"Sequence Size": sequence_sizes(course, a), "Assignment": f"Assignment {a}"})
            for a in range(1, len(ASSIGNMENT_IDS[course]) + 1)
        )
        print(course)
        print(df.groupby("Assignment")["Sequence Size"].describe().round(2).to_string())

        plt.figure(figsize=(8, 0.45 * df["Assignment"].nunique() + 0.4))
        sns.boxplot(data=df, x="Sequence Size", y="Assignment", color=color, fliersize=4, width=0.6)
        plt.xlabel("Sequence Size")
        plt.ylabel("")
        plt.savefig(f"outputs/figures/{name}", dpi=300, bbox_inches="tight")
        plt.close()
    print("Saved: outputs/figures/boxplot_jobs.png and outputs/figures/boxplot_db.png")


if __name__ == "__main__":
    main()
