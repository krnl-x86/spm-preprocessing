"""Zoom on Mean Time Span (Assignment 2, Roles and Salaries), in hours.

Writes the two panels at the size printed in the dissertation (0.7 of the text width, 300 dpi):
  (a) scenarios 0-11  -> mean_time_span_scenarios_0-11.png
  (b) scenarios 12-23 -> mean_time_span_scenarios_12-23.png
into outputs/figures/boxplots/{course}/{activity}/, from the ``avg_time_span`` column (seconds)
of outputs/results/{course}/{activity}/total.csv.
"""

import os

import matplotlib.pyplot as plt
import pandas as pd

COURSE, ACTIVITY = 2060, 2
PANELS = [(range(0, 12), "0-11"), (range(12, 24), "12-23")]
Y_LABEL = "Mean Time Span (hours)"
SECONDS_PER_HOUR = 3600
FIG_SIZE = (4.41, 3.0)  # inches
OUT_DIR = f"outputs/figures/boxplots/{COURSE}/{ACTIVITY}"


def main():
    plt.rcParams["font.size"] = 8
    df = pd.read_csv(f"outputs/results/{COURSE}/{ACTIVITY}/total.csv", sep=";")
    df["scenery"] = df["scenery"].astype(int)
    os.makedirs(OUT_DIR, exist_ok=True)

    for scenarios, tag in PANELS:
        scenarios = [s for s in scenarios if s in set(df["scenery"])]
        data = [df.loc[df["scenery"] == s, "avg_time_span"].dropna().values / SECONDS_PER_HOUR
                for s in scenarios]

        plt.figure(figsize=FIG_SIZE)
        box = plt.boxplot(data, patch_artist=True, widths=0.6,
                          tick_labels=[str(s) for s in scenarios],
                          flierprops=dict(markersize=3, markeredgewidth=0.6),
                          boxprops=dict(linewidth=0.8), whiskerprops=dict(linewidth=0.8),
                          capprops=dict(linewidth=0.8))
        for b in box["boxes"]:
            b.set_facecolor("lightblue")
        for m in box["medians"]:
            m.set_color("red")
            m.set_linewidth(1.6)
        plt.xlabel("Scenario")
        plt.ylabel(Y_LABEL)
        plt.grid(True, alpha=0.3)
        plt.tight_layout()

        out_file = os.path.join(OUT_DIR, f"mean_time_span_scenarios_{tag}.png")
        plt.savefig(out_file, dpi=300)
        plt.close()
        print(f"  {out_file}")


if __name__ == "__main__":
    main()
