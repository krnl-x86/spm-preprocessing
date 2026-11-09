"""Boxplots of the six pattern metrics per scenario, for the course/activity in spm.config."""
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import os
import sys

sys.path.insert(0, "src")
from spm.config import SCENERIES_NAMES as sceneries_names, COURSE, ACTIVITY

plt.rcParams['font.size'] = 10


sceneries_numbers = [int(name.split('-')[0]) for name in sceneries_names]

print("Reading total.csv...")
df = pd.read_csv(f'outputs/results/{COURSE}/{ACTIVITY}/total.csv', sep=';')

df = df[df['scenery'].isin(sceneries_numbers)]

sceneries = sorted(df['scenery'].unique())
print(f"Scenarios: {sceneries}")
print(f"Rows after filtering: {len(df)}")

variables = ['sequence_size', 'avg_time_span', 'i_support', 's_support', 'grade_avg', 'jaccard_distance']

output_path = f"outputs/figures/boxplots/{COURSE}/{ACTIVITY}/"
os.makedirs(output_path, exist_ok=True)

fig, axes = plt.subplots(2, 3, figsize=(18, 12))

if len(sceneries) == 0:
    print("\nError: no scenario left after filtering; check that the scenarios exist in the CSV.")
    exit(1)

for i, var in enumerate(variables):
    row = i // 3
    col = i % 3
    ax = axes[row, col]

    data_by_scenery = [df[df['scenery'] == s][var].dropna().values for s in sceneries]

    box_plot = ax.boxplot(data_by_scenery, patch_artist=True, tick_labels=[str(s) for s in sceneries])

    for b in box_plot['boxes']:
        b.set_facecolor('lightblue')
    for m in box_plot['medians']:
        m.set_color('red')
        m.set_linewidth(2)

    title = var.replace('_', ' ').title()
    title = title.replace('Avg Time Span', 'Mean Time Span')
    title = title.replace('I Support', 'I-Support')
    title = title.replace('S Support', 'Support')
    title = title.replace('Grade Avg', 'Mean Grades')
    title = title.replace('Sequence Size', 'Pattern Size')
    ax.set_title(title, fontweight='bold')
    ax.set_xlabel('Scenario')
    ax.set_ylabel('Value')
    if var == 'jaccard_distance':
        ax.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f'{x:.0f}%'))
    ax.grid(True, alpha=0.3)

plt.tight_layout()
name = f"boxplots_{ACTIVITY}.png" if len(sceneries_names) > 1 else f"boxplot_scenary_{sceneries_names[0]}.png"
plt.savefig(f'{output_path}/{name}', dpi=300, bbox_inches='tight')
print(f"Saved: {name}")

print(f"\nSummary statistics - course {COURSE}, activity {ACTIVITY}:")
print("=" * 60)
for var in variables:
    print(f"\n{var.replace('_', ' ').title()}:")
    stats = df[var].describe()
    print(f"  Mean: {stats['mean']:.2f}")
    print(f"  Median: {stats['50%']:.2f}")
    print(f"  Std: {stats['std']:.2f}")
    print(f"  Min: {stats['min']:.2f}")
    print(f"  Max: {stats['max']:.2f}")
    print(f"  Q1: {stats['25%']:.2f}")
    print(f"  Q3: {stats['75%']:.2f}")

for var in variables:
    plt.figure(figsize=(10, 6))
    data_by_scenery = [df[df['scenery'] == s][var].dropna().values for s in sceneries]
    box_plot = plt.boxplot(data_by_scenery, patch_artist=True, tick_labels=[str(s) for s in sceneries])

    for b in box_plot['boxes']:
        b.set_facecolor('lightblue')
    for m in box_plot['medians']:
        m.set_color('red')
        m.set_linewidth(2)

    title = var.replace('_', ' ').title()
    plt.xlabel('Scenario')
    plt.ylabel('Value')
    if var == 'jaccard_distance':
        plt.gca().yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f'{x:.0f}%'))
    plt.grid(True, alpha=0.3)

    stats = df[var].describe()
    textstr = f'Median: {stats["50%"]:.2f}\nMean: {stats["mean"]:.2f}\nStd: {stats["std"]:.2f}'

    plt.tight_layout()
    plt.savefig(f'{output_path}/boxplot_{var}_comparison_activity_{ACTIVITY}.png', dpi=300, bbox_inches='tight')
    print(f"Saved: boxplot_{var}_comparison_activity_{ACTIVITY}.png")

print("\nAll plots saved.")
