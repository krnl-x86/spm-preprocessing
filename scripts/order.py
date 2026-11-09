"""Sort general_info.csv by scenario and add s_support percentages (100% = 2085 sequences)."""
import os
import sys
import pandas as pd
import re



def sort_general_info_csv(csv_path: str = "outputs/results/1/general_info.csv", sep: str = ";") -> None:
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"File not found: {csv_path}")

    df = pd.read_csv(csv_path, sep=sep)
    if "scenery" not in df.columns:
        raise KeyError("Column 'scenery' not found in the CSV")

    if "s_support" in df.columns and "total_sequences" in df.columns:
        # s_support is either "mean (+- std)" or already numeric.
        if not pd.api.types.is_numeric_dtype(df["s_support"]):
            s_as_str = df["s_support"].astype(str)
            mean_std = s_as_str.str.extract(r"^\s*([\d]+[\.,]?[\d]*)\s*(?:\(\+\-\s*([\d]+[\.,]?[\d]*)\))?", expand=True)
            mean_str = mean_std[0].str.replace(",", ".", regex=False)
            std_str = mean_std[1].str.replace(",", ".", regex=False)
            s_num = pd.to_numeric(mean_str, errors="coerce")
            s_std = pd.to_numeric(std_str, errors="coerce").fillna(0)
        else:
            s_num = pd.to_numeric(df["s_support"], errors="coerce")
            s_std = pd.Series([0] * len(df), index=df.index, dtype="float64")

        total_before_mining = 2085.0
        df["s_support_percentage"] = (s_num / total_before_mining) * 100
        df["s_support_percentage"] = df["s_support_percentage"].fillna(0).round(4)
        df["s_support_std_percentage"] = (s_std / total_before_mining) * 100
        df["s_support_std_percentage"] = df["s_support_std_percentage"].fillna(0).round(4)

    scenery_num = pd.to_numeric(df["scenery"], errors="coerce")
    if scenery_num.notna().any():
        df["_scenery_num"] = scenery_num
        df = df.sort_values(by=["_scenery_num", "scenery"], ascending=True)
        df = df.drop(columns=["_scenery_num"])
    else:
        df = df.sort_values(by="scenery", ascending=True)

    df.to_csv(csv_path, sep=sep, index=False)


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "outputs/results/1/general_info.csv"
    sort_general_info_csv(path)


