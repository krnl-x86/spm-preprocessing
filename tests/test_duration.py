import numpy as np
import pandas as pd
import pytest

from spm.duration import estimate_durations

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
    # The last course view gets the median of the clean course views.
    assert df["duration_adj_s"].tolist() == [10, 30, 60, 60, 10]


def test_gap_above_session_gap_ends_the_session(mapping_df):
    df = estimate_durations(logs([(1, 0, "vis"), (1, 20, "vis"), (1, 4000, "sub"), (1, 4100, "course")]),
                            mapping_df)
    assert df["duration_flag"].tolist() == ["forward", "session_end", "session_end", "session_end"]
    assert df["duration_s"].iloc[1] == 3980
    assert df["duration_adj_s"].iloc[1] == 20


def test_outlier_uses_student_threshold_with_enough_occurrences(mapping_df):
    times = [0, 10, 20, 30, 40, 50, 1050]
    rows = [(1, t, "vis") for t in times] + [(1, 1100, "course")]
    df = estimate_durations(logs(rows), mapping_df)
    vis = df[df["component"] == "mod_quiz"]
    assert vis["duration_flag"].tolist() == ["forward"] * 5 + ["outlier", "forward"]
    assert vis["duration_adj_s"].tolist() == [10, 10, 10, 10, 10, 10, 50]


def test_log_scale_is_more_lenient_with_long_tails(mapping_df):
    rows = [(1, t, "vis") for t in (0, 10, 30, 60, 100)] + [(1, 200, "course")]
    last_vis = {scale: estimate_durations(logs(rows), mapping_df, outlier_scale=scale)["duration_flag"].iloc[4]
                for scale in ("linear", "log")}
    assert last_vis == {"linear": "outlier", "log": "forward"}


def test_global_threshold_for_students_with_few_occurrences(mapping_df):
    many = [(1, t, "vis") for t in range(0, 70, 10)] + [(1, 2000, "course")]
    few = [(2, 0, "vis"), (2, 500, "vis"), (2, 510, "course")]
    df = estimate_durations(logs(many + few), mapping_df)
    student2 = df[df["userid"] == 2]
    assert student2["duration_flag"].tolist()[0] == "outlier"
    assert student2["duration_adj_s"].tolist()[0] == 10
    assert student2["duration_flag"].tolist()[1] == "forward"

    own = estimate_durations(logs(many + few), mapping_df, min_user_occurrences=1)
    assert own[own["userid"] == 2]["duration_flag"].tolist()[0] == "forward"


def test_keeps_rows_index_and_columns(mapping_df):
    raw = logs([(2, 30, "vis"), (1, 0, "course"), (2, 0, "course"), (1, 5, "sub")])
    raw.index = [40, 10, 30, 20]
    df = estimate_durations(raw, mapping_df)
    assert df.index.tolist() == [40, 10, 30, 20]
    assert df[raw.columns].equals(raw)
    assert df.loc[30, "duration_s"] == 30
    assert df.loc[20, "duration_flag"] == "backward"


@pytest.mark.parametrize("by", ["class", "raw"])
def test_no_clean_values_leaves_adjusted_duration_empty(mapping_df, by):
    df = estimate_durations(logs([(1, 0, "course"), (1, 7000, "course")]), mapping_df, by=by)
    assert df["duration_flag"].tolist() == ["session_end", "session_end"]
    assert df["duration_adj_s"].isna().all()
