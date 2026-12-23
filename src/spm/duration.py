"""Estimate how long each logged event lasted, from the gaps between a student's consecutive events."""
import numpy as np
import pandas as pd

SESSION_GAP = 3600
END_RECORDED = ("assignment_sub", "forum_participation", "message_sent")
KEYS = ["component", "action", "target"]
VALID = ("forward", "backward")


def _action_type(df, mapping_df, by):
    if by == "raw":
        return df[KEYS].astype(str).agg("/".join, axis=1).to_numpy()
    classes = mapping_df.set_index(KEYS)["class"]
    return classes.reindex(pd.MultiIndex.from_frame(df[KEYS])).to_numpy()


def action_classes(df, mapping_df):
    """The event_mapping class of each row of a log."""
    return pd.Series(_action_type(df, mapping_df, "class"), index=df.index)


def _upper_fence(k, scale):
    def fence(values):
        if scale == "log":
            values = np.log1p(values)
        q1, q3 = values.quantile([0.25, 0.75])
        limit = q3 + k * (q3 - q1)
        return np.expm1(limit) if scale == "log" else limit
    return fence


def estimate_durations(logs_df, mapping_df, *, session_gap=SESSION_GAP, end_recorded=END_RECORDED):
    """Return a copy of ``logs_df`` with the raw ``duration_s`` and its ``duration_flag``.

    ``duration_flag`` is one of:
      - ``forward``: time until the student's next event;
      - ``backward``: end-recorded events (``end_recorded`` classes), time since the previous event;
      - ``session_end``: no usable gap (it exceeds ``session_gap`` or there is no neighbour).
    Run it on the whole course log, so that every event (also those later left out) bounds its
    neighbours. Outliers and the adjusted duration come from :func:`adjust_durations`, per activity.
    """
    df = logs_df.copy()
    df["_pos"] = np.arange(len(df))
    df = df.sort_values(["userid", "t", "_pos"], kind="mergesort")

    t = df.groupby("userid")["t"]
    next_gap = (t.shift(-1) - df["t"]).astype(float)
    prev_gap = (df["t"] - t.shift(1)).astype(float)

    backward = np.isin(_action_type(df, mapping_df, "class"), end_recorded)
    duration = np.where(backward, prev_gap, next_gap)
    valid = ~np.isnan(duration) & (duration <= session_gap)
    df["duration_s"] = duration
    df["duration_flag"] = np.where(valid, np.where(backward, "backward", "forward"), "session_end")

    return df.sort_values("_pos").drop(columns=["_pos"])


def adjust_durations(df, mapping_df, *, outlier_k=1.5, outlier_scale="log", by="class"):
    """Return a copy of ``df`` (the events of one activity) with outliers flagged and ``duration_adj_s``.

    A valid (forward/backward) duration is an ``outlier`` when it is above Q3 + ``outlier_k``·IQR of
    the valid durations of its action type in ``df``, computed on log(1 + d) when ``outlier_scale`` is
    ``"log"`` (durations are right-skewed) or on the seconds when ``"linear"``. ``duration_adj_s``
    keeps the valid, non-outlier durations and gives session_end and outlier events the median of
    those durations of the same action type in ``df`` (or of all of them if the action has none).
    ``by`` picks the action type: ``"class"`` (event_mapping class) or ``"raw"`` (component/action/target).
    """
    df = df.copy()
    action = pd.Series(_action_type(df, mapping_df, by), index=df.index)
    duration = df["duration_s"].astype(float)
    valid = df["duration_flag"].isin(VALID)

    fence = duration[valid].groupby(action[valid]).agg(_upper_fence(outlier_k, outlier_scale))
    outlier = valid & (duration > action.map(fence))
    clean = valid & ~outlier

    median = duration[clean].groupby(action[clean]).median()
    fallback = duration[clean].median() if clean.any() else 0.0
    imputed = action.map(median).fillna(fallback)

    df.loc[outlier, "duration_flag"] = "outlier"
    df["duration_adj_s"] = duration.where(clean, imputed)
    return df
