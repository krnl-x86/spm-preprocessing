from collections import Counter

import pandas as pd
import pytest

from spm.sceneries import SCENERY_DEFINITIONS
from spm.simplification import (
    coalescing_hidden,
    coalescing_repeating,
    filter_transit_events,
    get_dates,
    partitioning,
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


def test_simplify_keeps_only_the_activity_quiz(mapping_df):
    logs = _course_log()
    other = pd.DataFrame([(5, 1, 1200, "mod_quiz", "submitted", "attempt", 998),
                          (6, 1, 1300, "core", "viewed", "course", 999)],
                         columns=["id", "userid", "t", "component", "action", "target", "assignment_id"]).set_index("id")
    [user] = _simplify(pd.concat([logs, other]).sort_values("t"), mapping_df)
    assert [e["event"] for e in user["events"][0]] == ["assignment_vis", "assignment_try", "assignment_sub"]


def test_simplify_adds_event_durations(mapping_df):
    [user] = _simplify(_course_log(), mapping_df)
    assert user["events"] == [[
        {"event": "assignment_vis", "time": 1100, "duration": 30.0},
        {"event": "assignment_try", "time": 1130, "duration": 600.0},
        {"event": "assignment_sub", "time": 1730, "duration": 600.0},
    ]]


def _filter_params(**rules):
    flags = {"coalescing_repeating": False, "coalescing_hidden": False, "spell": False, "multilevel": False}
    flags.update(rules)
    return {**flags, "filter_stats": {"events": Counter(), "removed": Counter(), "emptied_users": 0}}


def test_filter_drops_transit_events_and_keeps_unfiltered_bounds():
    sessions = [
        [{"event": "assignment_vis", "time": 1, "_transit": True}, {"event": "assignment_try", "time": 2},
         {"event": "assignment_sub", "time": 3}],
        [{"event": "assignment_vis", "time": 10, "_transit": True}],
    ]
    params = _filter_params()
    kept, bounds = filter_transit_events(sessions, params)
    assert kept == [[{"event": "assignment_try", "time": 2}, {"event": "assignment_sub", "time": 3}]]
    assert bounds == [[1, 3]]
    assert params["filter_stats"]["removed"] == Counter(assignment_vis=2)
    assert params["filter_stats"]["events"] == Counter(assignment_vis=2, assignment_try=1, assignment_sub=1)


def test_filter_bounds_follow_the_rules_of_the_scenario():
    session = [{"event": "assignment_vis", "time": 1}, {"event": "course_vis", "time": 2, "_transit": True},
               {"event": "assignment_try", "time": 3}]
    _, bounds = filter_transit_events([session], _filter_params(coalescing_hidden=True))
    # Without the filter, CHCE keeps the first event (vis is not followed by try), so the span starts at 1.
    assert bounds == [[1, 3]]


def test_simplify_with_filter_removes_short_events_per_activity(mapping_df):
    logs = pd.concat([_course_log(), pd.DataFrame(
        [(5, 1, 1102, "mod_quiz", "viewed", "course_module", 999)],
        columns=["id", "userid", "t", "component", "action", "target", "assignment_id"]).set_index("id")])
    logs = logs.sort_values("t")
    stats = {}
    [user] = simplify(logs, mapping_df, SCENERY_DEFINITIONS[0], assignment_id=999, initial_date=1000,
                      final_date=9000, filter_percentile=10, filter_stats=stats)
    # Viewing durations in the activity are 2 s and 28 s: the P10 minimum (4.6 s) removes the first one.
    assert [e["time"] for e in user["events"][0]] == [1102, 1130, 1730]
    assert user["time_bounds"] == [[1100, 1730]]
    assert stats["minimum"]["assignment_vis"] == pytest.approx(4.6)
    assert stats["removed"] == Counter(assignment_vis=1)
    assert stats["emptied_users"] == 0
    assert "assignment_sub" not in stats["minimum"] and "assignment_try" not in stats["minimum"]


def test_long_suffix_marks_events_above_the_percentile(mapping_df):
    logs = pd.concat([_course_log(), pd.DataFrame(
        [(5, 1, 1102, "mod_quiz", "viewed", "course_module", 999)],
        columns=["id", "userid", "t", "component", "action", "target", "assignment_id"]).set_index("id")])
    stats = {}
    [user] = simplify(logs.sort_values("t"), mapping_df, SCENERY_DEFINITIONS[0], assignment_id=999,
                      initial_date=1000, final_date=9000, filter_percentile=10, filter_stats=stats,
                      long_percentile=90)
    # Viewing durations are 2 s and 28 s: the 2 s one is filtered and the 28 s one is above the P90 (25.4 s).
    # The attempt and the submission are the only ones of their action, so none is above its own P90.
    assert [e["event"] for e in user["events"][0]] == ["assignment_vis:long", "assignment_try", "assignment_sub"]
    assert stats["long_threshold"]["assignment_vis"] == pytest.approx(25.4)
    assert stats["long"] == Counter(assignment_vis=1)
    assert all("_long" not in e for e in user["events"][0])


def test_long_events_are_different_events_for_the_rules():
    events = _ev("assignment_vis:long", "assignment_try", "assignment_try:long", "assignment_sub")
    coalescing_hidden(events, multilevel=False)
    # vis:long is not an implied step; try:long is not a plain try either.
    assert [e["event"] for e in events] == ["assignment_vis:long", "assignment_try", "assignment_try:long",
                                            "assignment_sub"]

    events = _ev("x", "x:long", "x:long", "x:long", "x", "y")
    spell(events)
    assert [e["event"] for e in events] == ["x", "x:long_SOME", "x", "y"]


def test_coalescing_hidden_collapses_a_plain_step_before_a_long_event():
    events = _ev("assignment_vis", "assignment_try:long", "assignment_sub")
    coalescing_hidden(events, multilevel=False)
    # the plain view is implied by the attempt; the long attempt is kept before the submission
    assert [e["event"] for e in events] == ["assignment_try:long", "assignment_sub"]

    events = _ev("assignment_try", "assignment_sub:long")
    coalescing_hidden(events, multilevel=False)
    assert [e["event"] for e in events] == ["assignment_sub:long"]

    events = _ev("assignment_vis_START", "assignment_sub_START:long", "assignment_vis_START", "assignment_try_END")
    coalescing_hidden(events, multilevel=True)
    # with MSP only pairs with the same suffix are collapsed
    assert [e["event"] for e in events] == ["assignment_sub_START:long", "assignment_vis_START",
                                            "assignment_try_END"]


def test_coalescing_repeating_keeps_the_last_long_submission():
    events = _ev("assignment_sub:long", "assignment_sub:long")
    coalescing_repeating(events)
    assert [(e["event"], e["time"]) for e in events] == [("assignment_sub:long", 2)]


@pytest.mark.parametrize("exempt, times", [
    (None, [1102, 1130, 1730, 1735]),
    ((), [1102, 1130, 1730]),
])
def test_exempt_events_are_kept_by_default(mapping_df, exempt, times):
    extra = pd.DataFrame(
        [(5, 1, 1102, "mod_quiz", "viewed", "course_module", 999),
         (6, 1, 1735, "mod_quiz", "submitted", "attempt", 999)],
        columns=["id", "userid", "t", "component", "action", "target", "assignment_id"]).set_index("id")
    logs = pd.concat([_course_log(), extra]).sort_values("t")
    kwargs = {} if exempt is None else {"filter_exempt": exempt}
    [user] = simplify(logs, mapping_df, SCENERY_DEFINITIONS[0], assignment_id=999, initial_date=1000,
                      final_date=9000, filter_percentile=10, **kwargs)
    # The 5 s submission is below the P10 of submissions; it is only removed when not exempt.
    assert [e["time"] for e in user["events"][0]] == times


def test_simplify_without_filter_has_no_time_bounds(mapping_df):
    [user] = _simplify(_course_log(), mapping_df)
    assert "time_bounds" not in user


def test_simplify_uses_precomputed_raw_durations(mapping_df):
    logs = _course_log().assign(duration_s=42.0, duration_flag="forward")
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


def test_partitioning_keeps_only_the_activity_quiz():
    rows = [
        (1, 1, 1100, "mod_quiz", 999),     # this activity's quiz
        (2, 1, 1200, "mod_quiz", 998),     # another quiz open in the same window
        (3, 1, 1300, "mod_forum", 0),
        (4, 1, 1400, "core", 999),         # course page view
        (5, 1, 1500, "mod_page", 0),
        (6, 1, 9500, "mod_quiz", 999),     # outside the window
    ]
    logs = pd.DataFrame(rows, columns=["id", "userid", "t", "component", "assignment_id"]).set_index("id")
    params = {"data": logs, "initial_date": 1000, "final_date": 9000, "assignment_id": 999}
    _, activity_logs, _ = partitioning(params)
    assert activity_logs.index.tolist() == [1, 3]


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
