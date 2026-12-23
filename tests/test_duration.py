import numpy as np
import pandas as pd
import pytest

from spm.duration import adjust_durations, estimate_durations

EVENTS = {
    "course": ("core", "viewed", "course"),
    "vis": ("mod_quiz", "viewed", "course_module"),
    "try": ("mod_quiz", "started", "attempt"),
    "sub": ("mod_quiz", "submitted", "attempt"),
}


def logs(rows):
    """rows: (userid, t, event name)."""
    return pd.DataFrame(
        [dict(zip(["component", "action", "target"], EVENTS[e]), userid=u, t=t) for u, t, e in rows]
    )


def durations(rows, mapping_df, **options):
    return adjust_durations(estimate_durations(logs(rows), mapping_df), mapping_df, **options)


def test_forward_backward_and_session_end(mapping_df):
    df = estimate_durations(logs([
        (1, 0, "course"),
        (1, 10, "vis"),
        (1, 40, "try"),
        (1, 100, "sub"),
        (1, 5000, "course"),
    ]), mapping_df)

    assert df["duration_flag"].tolist() == ["forward", "forward", "forward", "backward", "session_end"]
    assert df["duration_s"].tolist()[:4] == [10, 30, 60, 60]
    assert np.isnan(df["duration_s"].iloc[4])
    assert "duration_adj_s" not in df.columns


def test_session_end_gets_the_median_of_its_action(mapping_df):
    df = durations([(1, 0, "course"), (1, 10, "vis"), (1, 40, "try"), (1, 100, "sub"), (1, 5000, "course")],
                   mapping_df)
    assert df["duration_adj_s"].tolist() == [10, 30, 60, 60, 10]


def test_gap_above_session_gap_ends_the_session(mapping_df):
    df = durations([(1, 0, "vis"), (1, 20, "vis"), (1, 4000, "sub"), (1, 4100, "course")], mapping_df)
    assert df["duration_flag"].tolist() == ["forward", "session_end", "session_end", "session_end"]
    assert df["duration_s"].iloc[1] == 3980
    assert df["duration_adj_s"].iloc[1] == 20


def test_outlier_threshold_and_median_pool_all_students(mapping_df):
    # Each student has one long view; pooled, the 500 s views are outliers for both of them.
    rows = []
    for user in (1, 2, 3):
        rows += [(user, t, "vis") for t in (0, 10, 20, 30)] + [(user, 40, "vis"), (user, 540, "course")]
    df = durations(rows, mapping_df)
    vis = df[df["component"] == "mod_quiz"]
    assert vis["duration_flag"].tolist() == (["forward"] * 4 + ["outlier"]) * 3
    assert vis["duration_adj_s"].tolist() == [10, 10, 10, 10, 10] * 3


def test_thresholds_depend_on_the_events_given(mapping_df):
    raw = estimate_durations(logs([(1, t, "vis") for t in (0, 10, 20, 30, 40, 1040)] + [(1, 1050, "course")]),
                             mapping_df)
    whole = adjust_durations(raw, mapping_df)
    assert whole["duration_flag"].iloc[4] == "outlier"
    # Without the short views, the long one is not unusual.
    only_long = adjust_durations(raw.iloc[[4, 5, 6]], mapping_df)
    assert only_long["duration_flag"].iloc[0] == "forward"


def test_log_scale_is_more_lenient_with_long_tails(mapping_df):
    rows = [(1, t, "vis") for t in (0, 10, 30, 60, 100)] + [(1, 200, "course")]
    last_vis = {scale: durations(rows, mapping_df, outlier_scale=scale)["duration_flag"].iloc[4]
                for scale in ("linear", "log")}
    assert last_vis == {"linear": "outlier", "log": "forward"}


def test_keeps_rows_index_and_columns(mapping_df):
    raw = logs([(2, 30, "vis"), (1, 0, "course"), (2, 0, "course"), (1, 5, "sub")])
    raw.index = [40, 10, 30, 20]
    df = adjust_durations(estimate_durations(raw, mapping_df), mapping_df)
    assert df.index.tolist() == [40, 10, 30, 20]
    assert df[raw.columns].equals(raw)
