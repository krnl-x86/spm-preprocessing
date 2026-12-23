"""Pattern counts per scenario and metric boxplots of stage F0.

Writes one stacked PNG with panels (a)-(d) for the pairs in PAIRS (paper), plus, for every
course/activity in outputs/results, separate bar and boxplot PNGs (supplementary material) and
patterns_boxplots_{course}a{activity}.png (dissertation): the counts over the page width and the six
metrics in two columns. The latter is drawn at its printed size, so the fonts keep their size.
"""

import os
import json
import sys

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

sys.path.insert(0, "src")
from spm.config import SCENERIES_NAMES as sceneries_names

SOURCE = "mining"  # "mining" reads mining_results/; "sceneries" reads results/.../json

# (course, activity) pairs, stacked top to bottom.
PAIRS = [(2060, 2), (2065, 1)]

FIG_WIDTH = 18.0  # inches
TAG_FONTSIZE = 16  # panel tags (a)-(d)

# Bar panel sizes, scaled for the 18-inch-wide figure.
BARS_HEIGHT = 1.8
BARS_ANNOT_FONTSIZE = 14
BARS_LABEL_FONTSIZE = 17
BARS_TICK_FONTSIZE = 14
BARS_YHEADROOM = 1.35  # headroom so the tallest bar's label stays inside the axes

BOX_HEIGHT = 13.0

# Same order and labels as viz/analysis.py.
VARIABLES = [
    "sequence_size",
    "avg_time_span",
    "i_support",
    "s_support",
    "grade_avg",
    "jaccard_distance",
]


# Dissertation figure, in inches: \textwidth (16 cm) by at most 0.85\textheight (21 cm).
PAGE_SIZE = (6.3, 8.2)
PAGE_FONTS = {"font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8}
SECONDS_PER_HOUR = 3600
UNITS = {
    "sequence_size": "events",
    "avg_time_span": "hours",
    "i_support": "occurrences",
    "s_support": "sequences",
    "grade_avg": "max. 2",
    "jaccard_distance": "%",
}


def count_patterns(filepath):
    if not os.path.exists(filepath):
        print(f"[warning] file not found: {filepath}")
        return 0
    with open(filepath, encoding="utf-8") as f:
        data = json.load(f)
    total = 0
    for key, value in data.items():
        if key.endswith("_sequences"):
            total += len(value.get("sequences", []))
    return total


def pattern_path(source, course, act, name):
    if source == "mining":
        return os.path.join(
            f"outputs/mining_results/{course}", str(act), f"{name}_mining.json"
        )
    return os.path.join(
        f"outputs/results/{course}", str(act), "json", f"{name}.json"
    )


def prettify(title):
    title = title.replace("_", " ").title()
    title = title.replace("Avg Time Span", "Mean Time Span")
    title = title.replace("I Support", "I-Support")
    title = title.replace("S Support", "Support")
    title = title.replace("Grade Avg", "Mean Grades")
    title = title.replace("Sequence Size", "Pattern Size")
    return title


def draw_bars(ax, sceneries, counts):
    x = np.arange(len(sceneries))
    bars = ax.bar(x, counts, color="#4c72b0", edgecolor="white", width=0.7)
    max_count = max(counts) if counts else 1
    for bar, count in zip(bars, counts):
        if count > 0:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + max_count * 0.02,
                str(count),
                ha="center",
                va="bottom",
                fontsize=BARS_ANNOT_FONTSIZE,
            )
    ax.set_xticks(x)
    ax.set_xticklabels([str(s) for s in sceneries], fontsize=BARS_TICK_FONTSIZE)
    ax.set_xlabel("Scenario", fontsize=BARS_LABEL_FONTSIZE)
    ax.tick_params(axis="y", labelsize=BARS_TICK_FONTSIZE)
    ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=3, integer=True))
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.margins(x=0.01)
    ax.set_ylim(top=max_count * BARS_YHEADROOM)


def draw_boxplots(axes, df, sceneries):
    for ax, var in zip(axes.flat, VARIABLES):
        data_by_scenery = [
            df[df["scenery"] == s][var].dropna().values for s in sceneries
        ]
        box = ax.boxplot(
            data_by_scenery,
            patch_artist=True,
            tick_labels=[str(s) for s in sceneries],
        )
        for b in box["boxes"]:
            b.set_facecolor("lightblue")
        for m in box["medians"]:
            m.set_color("red")
            m.set_linewidth(2)
        ax.set_title(prettify(var), fontweight="bold")
        ax.set_xlabel("Scenario")
        ax.set_ylabel("Value")
        if var == "jaccard_distance":
            ax.yaxis.set_major_formatter(
                ticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
            )
        ax.grid(True, alpha=0.3)


def load_activity(course, activity, number_to_name):
    csv_path = f"outputs/results/{course}/{activity}/total.csv"
    print(f"Reading {csv_path} ...")
    df = pd.read_csv(csv_path, sep=";")
    df = df[df["scenery"].isin(list(number_to_name))]

    sceneries = sorted(df["scenery"].unique())
    if len(sceneries) == 0:
        print(f"\nError: no scenario found for {course}/{activity}.")
        sys.exit(1)
    print(f"Scenarios: {sceneries}")

    counts = [
        count_patterns(pattern_path(SOURCE, course, activity, number_to_name[s]))
        for s in sceneries
    ]
    return df, sceneries, counts


def find_activities():
    results_dir = "outputs/results"
    pairs = []
    for course in sorted(os.listdir(results_dir)):
        course_dir = os.path.join(results_dir, course)
        if not course.isdigit() or not os.path.isdir(course_dir):
            continue
        for activity in sorted(os.listdir(course_dir)):
            if activity.isdigit() and os.path.isdir(os.path.join(course_dir, activity)):
                pairs.append((int(course), int(activity)))
    return pairs


def save_individual(course, activity, number_to_name):
    df, sceneries, counts = load_activity(course, activity, number_to_name)
    out_dir = f"outputs/figures/boxplots/{course}/{activity}"
    os.makedirs(out_dir, exist_ok=True)

    fig = plt.figure(figsize=(FIG_WIDTH, BARS_HEIGHT), layout="constrained")
    draw_bars(fig.subplots(), sceneries, counts)
    bars_file = os.path.join(out_dir, f"patterns_bars_{course}a{activity}.png")
    fig.savefig(bars_file, dpi=300, bbox_inches="tight")
    plt.close(fig)

    fig = plt.figure(figsize=(FIG_WIDTH, BOX_HEIGHT), layout="constrained")
    draw_boxplots(fig.subplots(2, 3), df, sceneries)
    box_file = os.path.join(out_dir, f"boxplots_grid_{course}a{activity}.png")
    fig.savefig(box_file, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {bars_file} and {box_file}")


def combined_figure(pairs, out_file, number_to_name):
    """Stack, for each (course, activity) in ``pairs``, the bar panel and the metric boxplots."""
    total_height = len(pairs) * (BARS_HEIGHT + BOX_HEIGHT)
    fig = plt.figure(figsize=(FIG_WIDTH, total_height), layout="constrained")
    subfigs = fig.subfigures(
        2 * len(pairs), 1, height_ratios=[BARS_HEIGHT, BOX_HEIGHT] * len(pairs)
    )

    tags = iter("abcdefgh")
    for i, (course, activity) in enumerate(pairs):
        df, sceneries, counts = load_activity(course, activity, number_to_name)

        # Panel tag at the top left; constrained layout keeps it clear of the axes.
        sf_bars = subfigs[2 * i]
        draw_bars(sf_bars.subplots(), sceneries, counts)
        sf_bars.suptitle(f"({next(tags)})", x=0.005, ha="left",
                         fontsize=TAG_FONTSIZE, fontweight="bold")

        sf_box = subfigs[2 * i + 1]
        draw_boxplots(sf_box.subplots(2, 3), df, sceneries)
        sf_box.suptitle(f"({next(tags)})", x=0.005, ha="left",
                        fontsize=TAG_FONTSIZE, fontweight="bold")

    os.makedirs(os.path.dirname(out_file), exist_ok=True)
    fig.savefig(out_file, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Combined figure saved to: {out_file}")


def page_figure(course, activity, number_to_name):
    """Counts (a) over the page width and metrics (b) in two columns, for one activity."""
    df, sceneries, counts = load_activity(course, activity, number_to_name)
    x = np.arange(len(sceneries))
    with plt.rc_context(PAGE_FONTS):
        fig = plt.figure(figsize=PAGE_SIZE, layout="constrained")
        fig.get_layout_engine().set(w_pad=0.03, h_pad=0.04, hspace=0.03, wspace=0.03)
        grid = fig.add_gridspec(4, 2, height_ratios=[0.55, 1, 1, 1])
        bars = fig.add_subplot(grid[0, :])
        bars.bar(x, counts, color="#4c72b0", width=0.7)
        for i, count in enumerate(counts):
            bars.annotate(str(count), (i, count), xytext=(0, 1.5), textcoords="offset points",
                          ha="center", va="bottom", fontsize=7.5)
        bars.set_ylim(0, max(counts) * 1.25)
        bars.set_title("Number of patterns", fontweight="bold")
        bars.set_xticks(x, [str(s) for s in sceneries])

        # In half a page the 24 labels only fit at a readable size on two alternating lines.
        labels = [("\n" if i % 2 else "") + str(s) for i, s in enumerate(sceneries)]
        axes = [fig.add_subplot(grid[1 + i // 2, i % 2]) for i in range(len(VARIABLES))]
        for ax, var in zip(axes, VARIABLES):
            scale = SECONDS_PER_HOUR if var == "avg_time_span" else 1
            ax.boxplot([df.loc[df["scenery"] == s, var].dropna().values / scale for s in sceneries],
                       positions=x, widths=0.65, patch_artist=True,
                       boxprops=dict(facecolor="lightblue", linewidth=0.6),
                       medianprops=dict(color="red", linewidth=1.3),
                       whiskerprops=dict(linewidth=0.6), capprops=dict(linewidth=0.6),
                       flierprops=dict(marker="o", markersize=2.2, markeredgewidth=0.4, alpha=0.6))
            title = prettify(var).replace("Mean Grades", "Mean Grade")
            ax.set_title(f"{title} ({UNITS[var]})", fontweight="bold")
            ax.set_xticks(x, labels)

        for ax in [bars, *axes]:
            integer = ax is not axes[VARIABLES.index("grade_avg")]
            nbins = 4 if ax is bars else 7
            ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=nbins, steps=[1, 2, 2.5, 5, 10], integer=integer))
            ax.grid(axis="y", alpha=0.3, linewidth=0.6)
            ax.tick_params(length=2, pad=1.5)
            ax.set_xlim(-0.7, len(sceneries) - 0.3)
        for ax in [bars, *axes[-2:]]:
            ax.set_xlabel("Scenario")
        bars.set_title("(a)", loc="left", fontweight="bold")
        axes[0].set_title("(b)", loc="left", fontweight="bold")

        out_file = f"outputs/figures/boxplots/{course}/{activity}/patterns_boxplots_{course}a{activity}.png"
        os.makedirs(os.path.dirname(out_file), exist_ok=True)
        fig.savefig(out_file, dpi=300)
        plt.close(fig)
    print(f"Saved: {out_file}")


def main():
    plt.rcParams["font.size"] = 10

    number_to_name = {int(n.split("-")[0]): n for n in sceneries_names}

    parts = "_".join(f"{c}a{a}" for c, a in PAIRS)
    combined_figure(PAIRS, f"outputs/figures/boxplots/patterns_boxplots_{parts}.png", number_to_name)

    for course, activity in find_activities():
        save_individual(course, activity, number_to_name)
        page_figure(course, activity, number_to_name)


if __name__ == "__main__":
    main()
