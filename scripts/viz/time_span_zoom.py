"""Fig. 4 of the paper: zoom on Mean Time Span (Assignment 2, Roles and Salaries).

Writes the two panels, in the style of the individual boxplots (10x6 in, 300 dpi):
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
Y_LABEL = "Mean Time Span (s)"
OUT_DIR = f"outputs/figures/boxplots/{COURSE}/{ACTIVITY}"


def main():
    plt.rcParams["font.size"] = 10
    df = pd.read_csv(f"outputs/results/{COURSE}/{ACTIVITY}/total.csv", sep=";")
    df["scenery"] = df["scenery"].astype(int)
    os.makedirs(OUT_DIR, exist_ok=True)

    for scenarios, tag in PANELS:
        scenarios = [s for s in scenarios if s in set(df["scenery"])]
        data = [df.loc[df["scenery"] == s, "avg_time_span"].dropna().values
                for s in scenarios]

        plt.figure(figsize=(10, 6))
        box = plt.boxplot(data, patch_artist=True,
                          tick_labels=[str(s) for s in scenarios])
        for b in box["boxes"]:
            b.set_facecolor("lightblue")
        for m in box["medians"]:
            m.set_color("red")
            m.set_linewidth(2)
        plt.xlabel("Scenario")
        plt.ylabel(Y_LABEL)
        plt.grid(True, alpha=0.3)
        plt.tight_layout()

        out_file = os.path.join(OUT_DIR, f"mean_time_span_scenarios_{tag}.png")
        plt.savefig(out_file, dpi=300, bbox_inches="tight")
        plt.close()
        print(f"  {out_file}")


if __name__ == "__main__":
    main()
