"""Add s_support as a percentage of the total sequences to top_k.csv."""
import sys

import pandas as pd

sys.path.insert(0, "src")
from spm.pipeline import resolve_total_sequences

# Course/activity to process.
COURSE, ACTIVITY = 2060, 4

df = pd.read_csv(f"./outputs/results/{COURSE}/{ACTIVITY}/top_k.csv", sep=";")

total_sequences = resolve_total_sequences(COURSE, ACTIVITY)


def to_percentage(support):
    if type(support) is not str:
        return f"{(support / total_sequences * 100):.2f}%"

    mean_str, std_str = support.split(" (+- ")
    mean = float(mean_str)
    std = float(std_str.replace(")", ""))

    mean_percent = (mean / total_sequences) * 100
    std_percent = (std / total_sequences) * 100

    return f"{mean_percent:.2f}% (+- {std_percent:.2f}%)"


df["s_support_percent"] = df["s_support"].apply(to_percentage)

df.to_csv(f"./outputs/results/{COURSE}/{ACTIVITY}/top_k_percentages.csv", sep=";", index=False)
