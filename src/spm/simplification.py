"""Turn raw Moodle logs into per-user event sequences and apply the simplification techniques."""
import re
from collections import Counter

import pandas as pd

from .duration import END_RECORDED, action_classes, adjust_durations, estimate_durations

# Never removed by the F1 filter: the end-recorded actions, whose duration is the time the action took,
# and quiz attempts, whose short starts lead straight to a submission.
FILTER_EXEMPT = END_RECORDED + ("assignment_try",)

# Appended to events longer than the long-percentile of their action (F2). CHCE, CRPE and Spell compare
# full names, so ``forum_vis:long`` is a different event from ``forum_vis``.
LONG_SUFFIX = ":long"
# A submission, with or without the multilevel and long suffixes.
SUBMISSION = re.compile(r"^assignment_sub(_START|_END)?(:long)?$")


def event_mapping(event, t: int, params: dict, duration=None):
    mapping = params["mapping"]
    mapped = mapping[(mapping.component == event[0]) & (mapping.action == event[1]) & (mapping.target == event[2])]
    action = e = mapped["class"].iloc[0]
    if params["multilevel"]:
        tf = params["initial_date"] + (params["final_date"] - params["initial_date"]) / 2
        e = e + "_START" if t <= tf else e + "_END"
    result = {"event": e, "time": t}
    if duration is not None:
        result["duration"] = float(duration)
        minimum = params.get("filter_minimums", {}).get(action)
        if minimum is not None and duration < minimum:
            result["_transit"] = True
        threshold = params.get("long_thresholds", {}).get(action)
        if threshold is not None and duration > threshold:
            result["_long"] = True
    return result


def temporal_folding(events, session_gap=3600):
    sessions = []
    current_session = [events[0]]

    for i in range(1, len(events)):
        if events[i]["time"] - events[i - 1]["time"] <= session_gap:
            current_session.append(events[i])
        else:
            sessions.append(current_session)
            current_session = [events[i]]

    sessions.append(current_session)
    return sessions


def _without_long(name):
    return name[: -len(LONG_SUFFIX)] if name.endswith(LONG_SUFFIX) else name


def coalescing_hidden(events, multilevel=False):
    """CHCE: drop the platform-imposed step before an attempt or a submission, in place.

    ``assignment_vis`` followed by ``assignment_try`` or ``assignment_sub``, and ``assignment_try`` followed
    by ``assignment_sub``, keep only the second event. With ``multilevel`` both events must have the same
    suffix (``_START`` or ``_END``). A long first event (``:long``) is not an implied step and is kept,
    while a long second event still absorbs the plain step before it (``assignment_vis`` followed by
    ``assignment_try:long`` becomes ``assignment_try:long``).
    """
    suffixes = ("_START", "_END") if multilevel else ("",)
    remove_indexes = []
    for i in range(len(events) - 1):
        current, following = events[i]["event"], _without_long(events[i + 1]["event"])
        for suffix in suffixes:
            if (current == f"assignment_vis{suffix}"
                    and following in (f"assignment_try{suffix}", f"assignment_sub{suffix}")) or (
                    current == f"assignment_try{suffix}" and following == f"assignment_sub{suffix}"):
                remove_indexes.append(i)
                break

    for index in reversed(remove_indexes):
        del events[index]


def coalescing_repeating(events):
    remove_indexes = []
    for i in range(len(events)):
        try:
            if events[i]["event"] == events[i + 1]["event"]:
                if SUBMISSION.match(events[i]["event"]):
                    remove_indexes.append(i)
                else:
                    remove_indexes.append(i + 1)
        except IndexError:
            pass
    remove_indexes = sorted(remove_indexes, reverse=True)
    for index in remove_indexes:
        del events[index]


def spell(events):
    remove_indexes = []
    for i in range(len(events)):
        try:
            spell_length = 1
            index = i
            while events[index]["event"] == events[index + 1]["event"]:
                spell_length += 1
                index += 1
            if events[i]["event"] == events[i + 1]["event"]:
                if SUBMISSION.match(events[i]["event"]):
                    remove_indexes.append(i)
                else:
                    remove_indexes.append(i + 1)
            if 2 < spell_length <= 5:
                events[i]["event"] = events[i]["event"] + f"_SOME"
            elif spell_length > 5:
                events[i]["event"] = events[i]["event"] + f"_MANY"
        except IndexError:
            pass
    remove_indexes = sorted(remove_indexes, reverse=True)
    for index in remove_indexes:
        del events[index]


def generate_sequence_from_df(df, params: dict):
    has_duration = "duration_adj_s" in df.columns
    e = list(df.apply(lambda x: event_mapping([x.component, x.action, x.target], x.t, params,
                                              x.duration_adj_s if has_duration else None), axis=1))
    if True or params.get("remove_temporal_windowing"):
        e.pop(0)
    flag = False
    events = []
    # Keep only the events up to each user's last submission.
    if True or params.get("remove_event_category_extraction"):
        for event in reversed(e):
            if (re.match(r"^assignment_sub(_START|_END)?$", event["event"])) and not flag:
                flag = True
            if flag:
                events.append(event)
    else:
        events = e
    events = list(reversed(events))

    if not events:
        return None, None

    if params["tf"]:
        sessions = temporal_folding(events)

    else:
        sessions = [events]

    bounds = None
    if "filter_minimums" in params:
        sessions, bounds = filter_transit_events(sessions, params)
        if not sessions:
            params["filter_stats"]["emptied_users"] += 1
            return None, None
    if "long_thresholds" in params:
        mark_long_events(sessions, params)

    for session in sessions:
        apply_rules(session, params)
    return sessions, bounds


def apply_rules(session, params):
    if params["coalescing_repeating"]:
        coalescing_repeating(session)
    if params["coalescing_hidden"]:
        coalescing_hidden(session, params["multilevel"])
    if params["spell"]:
        spell(session)


def filter_transit_events(sessions, params):
    """Drop the events marked as transit (F1 filter) after temporal folding and before the other rules.

    Returns the kept sessions and, for each, the ``[start, end]`` times the session would have without
    the filter, so the time span metrics do not change with it.
    """
    stats = params["filter_stats"]
    kept, bounds = [], []
    for session in sessions:
        unfiltered = [dict(event) for event in session]
        apply_rules(unfiltered, params)
        filtered = []
        for event in session:
            action = re.sub(r"_(START|END)$", "", event["event"])
            stats["events"][action] += 1
            if event.pop("_transit", False):
                stats["removed"][action] += 1
            else:
                filtered.append(event)
        if filtered:
            kept.append(filtered)
            bounds.append([unfiltered[0]["time"], unfiltered[-1]["time"]])
    return kept, bounds


def mark_long_events(sessions, params):
    """Add :data:`LONG_SUFFIX` to the events flagged as long, after the F1 filter and before the rules.

    Counts the long events per base action in ``params["filter_stats"]["long"]``.
    """
    stats = params["filter_stats"]
    for session in sessions:
        for event in session:
            if event.pop("_long", False):
                stats["long"][re.sub(r"_(START|END)$", "", event["event"])] += 1
                event["event"] += LONG_SUFFIX


def prepare_database(df, params: dict, grade_df=None) -> list:
    events_by_user = []
    unique_users = df.drop_duplicates(subset=["userid"])
    unique_users = unique_users["userid"].tolist()

    for userid in unique_users:
        events, bounds = generate_sequence_from_df(df[df.userid == userid], params)
        if events:
            new_user = {"key": str(userid), "events": events, "temporal_folding": params["tf"]}
            if bounds is not None:
                new_user["time_bounds"] = bounds
            if grade_df is not None and not grade_df.empty:
                user_grade = grade_df.query(f"userid == {userid}")["student_grade"]
                if user_grade.empty:
                    user_grade = 0.0
                else:
                    user_grade = user_grade.iloc[0]
                new_user["grade"] = user_grade
                new_user["max_grade"] = grade_df["max_grade"].iloc[0]
            events_by_user.append(new_user)
    return events_by_user


def partitioning(params, grade_df=None):
    all_logs_data = params["data"]

    init_date = params["initial_date"]
    final_date = params["final_date"]
    assignment_id = params["assignment_id"]
    grades = None
    activity_logs = all_logs_data.sort_values("t").query(f"t >= {init_date} & t <= {final_date}")
    # Quiz events only from this activity's quiz (other quizzes open in the same window are left out);
    # course page views (core, mod_page) are left out.
    component = activity_logs["component"]
    activity_logs = activity_logs[
        ~component.isin(["core", "mod_page"])
        & ((component != "mod_quiz") | (activity_logs["assignment_id"] == assignment_id))
    ]

    first_access = all_logs_data.sort_values("t").drop_duplicates(subset=["userid"])
    first_access = first_access.sort_values("userid")

    if grade_df is not None:
        grades = grade_df.query(f"id == {assignment_id}")

    return [first_access, activity_logs, grades]


def classify_events(activity, first_access):
    return pd.concat([first_access, activity])


def get_dates(quiz_df, assignment_id):
    """Return the activity's ``(t_open, t_close)`` from the quiz list."""
    t_open = quiz_df.query(f"id == {assignment_id}")["t_open"].iloc[0]
    t_close = quiz_df.query(f"id == {assignment_id}")["t_close"].iloc[0]
    return t_open, t_close


def split_by_grade(prepared_data, threshold=0.5):
    high_grade = []
    low_grade = []

    for user in prepared_data:
        if user.get("grade", 0) / user.get("max_grade", 2) >= threshold:
            high_grade.append(user)
        else:
            low_grade.append(user)

    return high_grade, low_grade


def simplify(logs_df, mapping_df, scenario, *, assignment_id, initial_date, final_date,
             grades_df=None, split_grade=False, filter_percentile=None, filter_stats=None,
             filter_exempt=FILTER_EXEMPT, long_percentile=None, duration_options=None):
    """Build the per-user sequences of one activity for one scenario.

    Returns a list of users, or ``(high, low)`` lists when ``split_grade`` is set. Each event carries
    ``duration`` in seconds: the raw gaps come from :func:`spm.duration.estimate_durations` on the whole
    course log (run here when ``logs_df`` has no ``duration_s``), and outliers and session ends are
    replaced by :func:`spm.duration.adjust_durations` with thresholds and medians per action over this
    activity's events. ``duration_options`` (``outlier_k``, ``outlier_scale``) go to that function.

    With ``filter_percentile`` (F1), events shorter than that percentile of their action's durations in
    this activity are removed after temporal folding and before the other rules. Actions in
    ``filter_exempt`` (by default :data:`FILTER_EXEMPT`: the end-recorded ones and quiz attempts) are
    never removed. Filtered users get
    ``time_bounds`` with the unfiltered start and end of each session. ``filter_stats``, if given, is
    filled with the minimum per action and the counts of events seen and removed.

    With ``long_percentile`` (F2), events longer than that percentile of their action in this activity
    get the :data:`LONG_SUFFIX`, after the filter and before CRPE, CHCE and Spell, which treat them as
    different events. ``filter_stats`` then also gets the threshold and the count of long events per action.
    """
    if "duration_s" not in logs_df.columns:
        logs_df = estimate_durations(logs_df, mapping_df)
    params = {
        "data": logs_df.sort_values("t"),
        "mapping": mapping_df,
        "assignment_id": assignment_id,
        "initial_date": initial_date,
        "final_date": final_date,
        "multilevel": scenario["multilevel"],
        "coalescing_repeating": scenario["coalescing_repeating"],
        "coalescing_hidden": scenario["coalescing_hidden"],
        "spell": scenario["spell"],
        "tf": scenario["tf"],
    }

    first_access, activity_logs, grades = partitioning(params, grades_df)
    activity_logs = adjust_durations(activity_logs, mapping_df, **(duration_options or {}))
    if filter_percentile is not None:
        actions = action_classes(activity_logs, mapping_df)
        minimums = activity_logs["duration_adj_s"].groupby(actions).quantile(filter_percentile / 100)
        params["filter_minimums"] = {a: m for a, m in minimums.items() if a not in filter_exempt}
        params["filter_stats"] = filter_stats if filter_stats is not None else {}
        params["filter_stats"].update(
            minimum=params["filter_minimums"], events=Counter(), removed=Counter(), emptied_users=0
        )
    if long_percentile is not None:
        actions = action_classes(activity_logs, mapping_df)
        thresholds = activity_logs["duration_adj_s"].groupby(actions).quantile(long_percentile / 100)
        params["long_thresholds"] = thresholds.to_dict()
        params["filter_stats"] = params.get("filter_stats", filter_stats if filter_stats is not None else {})
        params["filter_stats"].update(long_threshold=params["long_thresholds"], long=Counter())
    activity_logs = classify_events(activity_logs, first_access)
    events_by_user = prepare_database(activity_logs, params, grades)

    if split_grade:
        return split_by_grade(events_by_user)
    return events_by_user
