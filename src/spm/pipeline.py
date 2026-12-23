"""File-based pipeline steps: read ``data/raw``, write ``outputs/``, for all scenarios."""
import datetime
import json
import os
import time

import pandas as pd

from . import io
from .duration import estimate_durations
from .metrics import metrics as compute_metrics
from .mining import mine
from .sceneries import SCENERY_DEFINITIONS, SCENERIES_NAMES, VARIANTS, variant_scenarios
from .simplification import get_dates, simplify

DEFAULT_FILTER_PERCENTILE = VARIANTS["F1"]["filter"]
DEFAULT_LONG_PERCENTILE = VARIANTS["F2"]["long"]

# Per course, indexed by activity number - 1.
ASSIGNMENT_IDS = {
    2060: [12841, 12842, 12843, 12844],
    2065: [12874, 12875, 12876],
}

# Number of input sequences (baseline scenario) per activity; used as 100% support.
TOTAL_SEQUENCES = {
    2060: [2057, 1990, 1919, 1851],
    2065: [1765, 1629, 1535],
}


def resolve_assignment_id(course, activity, assignment_id=None):
    if assignment_id is not None:
        return assignment_id
    ids = ASSIGNMENT_IDS.get(course)
    if not ids:
        raise ValueError(f"No assignment IDs known for course {course}; pass assignment_id.")
    if not (1 <= activity <= len(ids)):
        raise ValueError(f"Activity {activity} is outside 1..{len(ids)} for course {course}; pass assignment_id.")
    return ids[activity - 1]


def resolve_total_sequences(course, activity, total_sequences=None):
    if total_sequences is not None:
        return total_sequences
    totals = TOTAL_SEQUENCES.get(course)
    if not totals:
        raise ValueError(f"No sequence totals known for course {course}; pass total_sequences.")
    if not (1 <= activity <= len(totals)):
        raise ValueError(f"Activity {activity} is outside 1..{len(totals)} for course {course}; pass total_sequences.")
    return totals[activity - 1]


def variant_dirs(variant):
    """Sequences, mining and results roots of a variant (F0 keeps the original outputs/ layout)."""
    root = VARIANTS[variant]["root"]
    return {"sceneries": f"{root}/sceneries", "mining": f"{root}/mining_results", "results": f"{root}/results"}


def _names(scenarios):
    return SCENERIES_NAMES if scenarios is None else [s["path"] for s in scenarios]


def _expand_sceneries(use_split, names=SCENERIES_NAMES):
    if use_split:
        return [f"{s}_{suffix}" for s in names for suffix in ["high", "low"]]
    return list(names)


def _scenery_path(sceneries_dir, course, activity, scenery, use_split):
    base = f"{sceneries_dir}/{course}/{activity}"
    return f"{base}/split_grade/{scenery}.json" if use_split else f"{base}/{scenery}.json"


def run_simplification(course, activity, assignment_id=None, *, logs=None, grades=None,
                       quiz=None, mapping=None, out_dir="outputs/sceneries", split_grade=False,
                       scenarios=None, filter_percentile=None, long_percentile=None, duration_options=None):
    """Write one JSON of simplified sequences per scenario to ``out_dir/{course}/{activity}``.

    ``scenarios`` defaults to all 24 definitions; ``duration_options`` go to ``adjust_durations``.
    With ``filter_percentile`` the F1 filter is applied and ``filter_stats.csv`` is written there too;
    ``long_percentile`` adds the F2 :long suffix and its threshold and counts to that file.
    The settings used are saved in ``run_params.json``.
    """
    scenarios = SCENERY_DEFINITIONS if scenarios is None else scenarios
    duration_options = duration_options or {}
    assignment_id = resolve_assignment_id(course, activity, assignment_id)

    base = f"data/raw/{course}"
    logs = logs or f"{base}/see_course{course}_logs_filtered.csv"
    grades = grades or f"{base}/see_course{course}_quiz_grades.csv"
    quiz = quiz or f"{base}/see_course{course}_quiz_list.csv"
    mapping = mapping or f"{base}/event_mapping.csv"

    logs_df = pd.read_csv(logs, index_col="id").sort_values("t")
    mapping_df = pd.read_csv(mapping)
    logs_df = estimate_durations(logs_df, mapping_df)
    quiz_df = pd.read_csv(quiz)
    grades_df = pd.read_csv(grades) if grades else None

    initial_date, final_date = get_dates(quiz_df, assignment_id)

    scenery_dir = f"{out_dir}/{course}/{activity}"
    os.makedirs(scenery_dir, exist_ok=True)
    if split_grade:
        os.makedirs(f"{scenery_dir}/split_grade", exist_ok=True)

    print(f"Simplification | course {course} activity {activity} assignment {assignment_id}")
    print(f"  dates: {initial_date} -> {final_date}")
    print(f"  scenarios: {len(scenarios)} -> {scenery_dir}\n")

    with open(f"{scenery_dir}/run_params.json", "w") as file:
        json.dump({"scenarios": _names(scenarios), "filter_percentile": filter_percentile,
                   "long_percentile": long_percentile, "duration_options": duration_options}, file, indent=2)

    filter_rows = []
    for scenery in scenarios:
        start = time.time()
        stats = {}
        result = simplify(
            logs_df, mapping_df, scenery,
            assignment_id=assignment_id, initial_date=initial_date, final_date=final_date,
            grades_df=grades_df, split_grade=split_grade,
            filter_percentile=filter_percentile, filter_stats=stats, long_percentile=long_percentile,
            duration_options=duration_options,
        )

        if split_grade:
            high_grade, low_grade = result
            prefix = f"{scenery_dir}/split_grade/{scenery['path']}"
            with open(prefix + "_high.json", "w+") as file:
                json.dump(high_grade, file, indent=2, default=lambda o: str(o))
            with open(prefix + "_low.json", "w+") as file:
                json.dump(low_grade, file, indent=2, default=lambda o: str(o))
            out = prefix + "_{high,low}.json"
        else:
            out = f"{scenery_dir}/{scenery['path']}.json"
            with open(out, "w+") as file:
                json.dump(result, file, indent=2, default=lambda o: str(o))
        print(f"  {scenery['path']}: {(time.time() - start):.2f}s -> {out}")
        if stats:
            filter_rows.extend(_filter_rows(scenery["path"], stats))

    if filter_rows:
        pd.DataFrame(filter_rows).to_csv(f"{scenery_dir}/filter_stats.csv", sep=";", index=False)
        print(f"\n  filter stats -> {scenery_dir}/filter_stats.csv")


def _variant_filter(variant, filter_percentile=None):
    """The filter percentile a variant runs with: the override if given, else its own; None without filter."""
    if VARIANTS[variant]["filter"] is None:
        return None
    return VARIANTS[variant]["filter"] if filter_percentile is None else filter_percentile


def _variant_long(variant, long_percentile=None):
    """The long percentile a variant runs with: the override if given, else its own; None without :long."""
    if VARIANTS[variant]["long"] is None:
        return None
    return VARIANTS[variant]["long"] if long_percentile is None else long_percentile


def _filter_rows(scenery, stats):
    """One row per action: the F1 minimum (empty when exempt), how many events it removed and, with
    the :long suffix, its threshold and how many kept events got it."""
    minimum, events = stats.get("minimum", {}), stats.get("events", {})
    actions = minimum.keys() | events.keys() | stats.get("long_threshold", {}).keys()
    rows = []
    for action in sorted(actions):
        row = {"scenery": scenery, "action": action}
        if "minimum" in stats:
            row.update(minimum_s=minimum.get(action), events=events.get(action, 0),
                       removed=stats["removed"][action], emptied_users=stats["emptied_users"])
        if "long_threshold" in stats:
            row.update(long_threshold_s=stats["long_threshold"].get(action), long=stats["long"][action])
        rows.append(row)
    return rows


def run_mining(course, activity, *, minsup=0.08, use_split=False, scenarios=None,
               sceneries_dir="outputs/sceneries", out_dir="outputs/mining_results"):
    """Mine the patterns of every scenario into ``out_dir/{course}/{activity}``."""
    sceneries = _expand_sceneries(use_split, _names(scenarios))
    output_path = f"{out_dir}/{course}/{activity}"

    print(f"Mining | course {course} activity {activity}")
    print(f"  scenarios: {len(sceneries)} -> {output_path}\n")

    for index, scenery in enumerate(sceneries, 1):
        begin = time.time()
        print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] [{index}/{len(sceneries)}] {scenery}...", end=" | ")

        file_name = _scenery_path(sceneries_dir, course, activity, scenery, use_split)
        sequences = io.load_sceneries(file_name)
        if sequences is None:
            print("ERROR: file not found")
            continue

        mining_output = mine(sequences, minsup)
        io.save_mining(mining_output, scenery, output_path)

        print(f"done in {time.time() - begin:.2f}s")

    print(f"\nMining finished: {output_path}")


def run_metrics(course, activity, *, minsup=0.08, total_sequences=None, use_split=False, scenarios=None,
                sceneries_dir="outputs/sceneries", mining_dir="outputs/mining_results",
                out_dir="outputs/results"):
    """Compute per-scenario metrics and write the summary reports."""
    total_sequences = resolve_total_sequences(course, activity, total_sequences)
    sceneries = _expand_sceneries(use_split, _names(scenarios))
    mining_path = f"{mining_dir}/{course}/{activity}"
    results_path = f"{out_dir}/{course}/{activity}"

    if not os.path.exists(mining_path):
        print(f"ERROR: mining results not found: {mining_path}")
        print("Run the mining step first (spm mine).")
        return

    print(f"Metrics | course {course} activity {activity}")
    print(f"  scenarios: {len(sceneries)} -> {results_path}\n")

    os.makedirs(results_path, exist_ok=True)
    general_info = io.initialize_general_info(results_path)
    new_lines = []

    for index, scenery in enumerate(sceneries, 1):
        begin = time.time()
        print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] [{index}/{len(sceneries)}] {scenery}...", end=" | ")

        try:
            mining_results = io.load_mining(scenery, mining_path)
            sequences = io.load_sceneries(_scenery_path(sceneries_dir, course, activity, scenery, use_split))
            if sequences is None:
                print("ERROR: scenario file not found")
                continue

            final_result, scenery_info = compute_metrics(
                mining_results, sequences, scenery=scenery, minsup=minsup
            )

            if final_result is None or scenery_info is None:
                print("ERROR: no data")
                continue

            elapsed = time.time() - begin
            scenery_info["elapsed_time"] = elapsed
            new_lines.append(scenery_info)
            io.write_result(final_result, scenery, results_path, True)
            print(f"done in {elapsed:.2f}s")
        except Exception as e:
            print(f"ERROR: {str(e)}")
            import traceback
            traceback.print_exc()

    general_info = io.update_general_info(general_info, new_lines)

    # Must be written before the reports, which read it back.
    general_info.to_csv(f"{results_path}/general_info.csv", sep=";", index=False)
    print(f"\ngeneral_info.csv saved with {len(general_info)} scenarios")

    io.generate_consolidated_reports(results_path, sceneries, total_sequences)

    print(f"\nMetrics finished: {results_path}")


def run_pipeline(course, activity, assignment_id=None, *, minsup=0.08, total_sequences=None,
                 use_split=False, variant="F0", filter_percentile=None,
                 long_percentile=None, duration_options=None):
    """Run simplification, mining and metrics of one variant for one course/activity.

    ``filter_percentile`` overrides the variant's own (10 in F1 and F2, 5 in F1-P5, 15 in F1-P15) and is
    ignored by F0; ``long_percentile`` overrides the variant's own (90 in F2, 75 in F2-P75) and is ignored
    without the suffix.
    """
    assignment_id = resolve_assignment_id(course, activity, assignment_id)
    total_sequences = resolve_total_sequences(course, activity, total_sequences)
    dirs = variant_dirs(variant)
    scenarios = variant_scenarios(variant)
    run_simplification(course, activity, assignment_id, split_grade=use_split, out_dir=dirs["sceneries"],
                       scenarios=scenarios, duration_options=duration_options,
                       filter_percentile=_variant_filter(variant, filter_percentile),
                       long_percentile=_variant_long(variant, long_percentile))
    run_mining(course, activity, minsup=minsup, use_split=use_split, scenarios=scenarios,
               sceneries_dir=dirs["sceneries"], out_dir=dirs["mining"])
    run_metrics(course, activity, minsup=minsup, total_sequences=total_sequences, use_split=use_split,
                scenarios=scenarios, sceneries_dir=dirs["sceneries"], mining_dir=dirs["mining"],
                out_dir=dirs["results"])
