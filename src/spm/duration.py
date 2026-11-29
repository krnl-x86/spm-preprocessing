"""Estimate how long each logged event lasted, from the gaps between a student's consecutive events."""
import numpy as np
import pandas as pd

SESSION_GAP = 3600
END_RECORDED = ("assignment_sub", "forum_participation", "message_sent")
KEYS = ["component", "action", "target"]


def _action_type(df, mapping_df, by):
    if by == "raw":
        return df[KEYS].astype(str).agg("/".join, axis=1).to_numpy()
    classes = mapping_df.set_index(KEYS)["class"]
    return classes.reindex(pd.MultiIndex.from_frame(df[KEYS])).to_numpy()


def action_classes(df, mapping_df):
    """The event_mapping class of each row of a log."""
    return pd.Series(_action_type(df, mapping_df, "class"), index=df.index)


def _per_user_or_global(df, mask, value, func, min_occurrences):
    """``func`` of ``value`` over the ``mask`` rows, per (user, action) when the user has enough of them,
    else per action, else over all masked rows."""
    sub = df.loc[mask, ["userid", "_action", value]]
    by_user = sub.groupby(["userid", "_action"])[value]
    user_stat = by_user.agg(func)
    user_count = by_user.size()
    global_stat = sub.groupby("_action")[value].agg(func)

    pairs = pd.MultiIndex.from_frame(df[["userid", "_action"]])
    stat = user_stat.reindex(pairs).to_numpy(dtype=float)
    enough = user_count.reindex(pairs).fillna(0).to_numpy() >= min_occurrences
    stat = np.where(enough, stat, global_stat.reindex(df["_action"]).to_numpy(dtype=float))
    if sub.empty:
        return stat
    return np.where(np.isnan(stat), func(sub[value]), stat)


def _upper_fence(k, scale):
    def fence(values):
        if scale == "log":
            values = np.log1p(values)
        q1, q3 = values.quantile([0.25, 0.75])
        limit = q3 + k * (q3 - q1)
        return np.expm1(limit) if scale == "log" else limit
    return fence


def estimate_durations(logs_df, mapping_df, *, session_gap=SESSION_GAP, outlier_k=1.5, outlier_scale="log",
                       min_user_occurrences=5, end_recorded=END_RECORDED, by="class"):
    """Return a copy of ``logs_df`` with ``duration_s``, ``duration_flag`` and ``duration_adj_s``.

    ``duration_flag`` is one of:
      - ``forward``: time until the student's next event;
      - ``backward``: end-recorded events (``end_recorded`` classes), time since the previous event;
      - ``session_end``: no usable gap (it exceeds ``session_gap`` or there is no neighbour);
      - ``outlier``: above Q3 + ``outlier_k``·IQR of its action type, computed on log(1 + d) when
        ``outlier_scale`` is ``"log"`` (durations are right-skewed) or on the seconds when ``"linear"``.
    ``duration_adj_s`` keeps forward/backward values and replaces session_end and outlier ones with the
    median of the clean values of the same action. Thresholds and medians are per student when they have
    at least ``min_user_occurrences`` clean occurrences of that action, else over all students.
    ``by`` picks the action type: ``"class"`` (event_mapping class) or ``"raw"`` (component/action/target).
    """
    df = logs_df.copy()
    df["_pos"] = np.arange(len(df))
    df = df.sort_values(["userid", "t", "_pos"], kind="mergesort")
    df["_action"] = _action_type(df, mapping_df, by)

    t = df.groupby("userid")["t"]
    next_gap = (t.shift(-1) - df["t"]).astype(float)
    prev_gap = (df["t"] - t.shift(1)).astype(float)

    classes = df["_action"] if by == "class" else _action_type(df, mapping_df, "class")
    backward = np.isin(classes, end_recorded)

    duration = np.where(backward, prev_gap, next_gap)
    valid = ~np.isnan(duration) & (duration <= session_gap)
    df["duration_s"] = duration
    df["duration_flag"] = np.where(valid, np.where(backward, "backward", "forward"), "session_end")

    fence = _per_user_or_global(df, valid, "duration_s", _upper_fence(outlier_k, outlier_scale),
                                min_user_occurrences)
    outlier = valid & (duration > fence)
    df.loc[outlier, "duration_flag"] = "outlier"

    clean = valid & ~outlier
    median = _per_user_or_global(df, clean, "duration_s", pd.Series.median, min_user_occurrences)
    df["duration_adj_s"] = np.where(clean, duration, median)

    return df.sort_values("_pos").drop(columns=["_pos", "_action"])
