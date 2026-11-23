import pandas as pd

from spm.sceneries import SCENERY_DEFINITIONS
from spm.simplification import (
    coalescing_hidden,
    coalescing_repeating,
    get_dates,
    simplify,
    spell,
    split_by_grade,
    temporal_folding,
)


def _ev(*names, start=1):
    return [{"event": n, "time": start + i} for i, n in enumerate(names)]


def _course_log():
    rows = [
        (1, 1, 500, "core", "viewed", "course"),
        (2, 1, 1100, "mod_quiz", "viewed", "course_module"),
        (3, 1, 1130, "mod_quiz", "started", "attempt"),
        (4, 1, 1730, "mod_quiz", "submitted", "attempt"),
    ]
    df = pd.DataFrame(rows, columns=["id", "userid", "t", "component", "action", "target"]).set_index("id")
    df["assignment_id"] = 999
    return df


def _simplify(logs, mapping_df):
    return simplify(logs, mapping_df, SCENERY_DEFINITIONS[0], assignment_id=999, initial_date=1000,
                    final_date=9000)


def test_simplify_adds_event_durations(mapping_df):
    [user] = _simplify(_course_log(), mapping_df)
    assert user["events"] == [[
        {"event": "assignment_vis", "time": 1100, "duration": 30.0},
        {"event": "assignment_try", "time": 1130, "duration": 600.0},
        {"event": "assignment_sub", "time": 1730, "duration": 600.0},
    ]]


def test_simplify_keeps_precomputed_durations(mapping_df):
    logs = _course_log().assign(duration_adj_s=42)
    [user] = _simplify(logs, mapping_df)
    assert {e["duration"] for e in user["events"][0]} == {42.0}


def test_coalescing_repeating_removes_consecutive_duplicates():
    events = _ev("a", "a", "b")
    coalescing_repeating(events)
    assert [e["event"] for e in events] == ["a", "b"]


def test_coalescing_repeating_keeps_first_for_assignment_sub():
    # For assignment_sub the first of the pair is removed, keeping the later one.
    events = _ev("assignment_sub", "assignment_sub")
    coalescing_repeating(events)
    assert len(events) == 1
    assert events[0]["event"] == "assignment_sub"


def test_coalescing_hidden_removes_vis_try_sub_chain():
    events = _ev("assignment_vis", "assignment_try", "assignment_sub")
    coalescing_hidden(events, multilevel=False)
    assert [e["event"] for e in events] == ["assignment_sub"]


def test_coalescing_hidden_keeps_unrelated_events():
    events = _ev("course_vis", "assignment_sub")
    coalescing_hidden(events, multilevel=False)
    assert [e["event"] for e in events] == ["course_vis", "assignment_sub"]


def test_spell_marks_long_run_as_some():
    # A run of 4 "x" before "y": the first one becomes x_SOME.
    events = _ev("x", "x", "x", "x", "y")
    spell(events)
    assert events[0]["event"] == "x_SOME"


def test_temporal_folding_splits_on_large_gap():
    events = [
        {"event": "a", "time": 0},
        {"event": "b", "time": 100},
        {"event": "c", "time": 5000},   # gap > 3600 s starts a new session
        {"event": "d", "time": 5100},
    ]
    sessions = temporal_folding(events, session_gap=3600)
    assert len(sessions) == 2
    assert [e["event"] for e in sessions[0]] == ["a", "b"]
    assert [e["event"] for e in sessions[1]] == ["c", "d"]


def test_temporal_folding_single_session_when_close():
    events = [{"event": "a", "time": 0}, {"event": "b", "time": 10}]
    assert len(temporal_folding(events, session_gap=3600)) == 1


def test_get_dates_reads_open_close(quiz_df):
    assert get_dates(quiz_df, 999) == (1000, 9000)


def test_split_by_grade_partitions_by_threshold():
    data = [
        {"key": "1", "grade": 2.0, "max_grade": 2.0},   # 100% -> high
        {"key": "2", "grade": 1.0, "max_grade": 2.0},   # 50%  -> high (>=)
        {"key": "3", "grade": 0.0, "max_grade": 2.0},   # 0%   -> low
    ]
    high, low = split_by_grade(data, threshold=0.5)
    assert {u["key"] for u in high} == {"1", "2"}
    assert {u["key"] for u in low} == {"3"}
