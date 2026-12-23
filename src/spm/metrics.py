"""Pattern metrics: supports, grades, time spans and Jaccard diversity."""
import datetime
import statistics

import numpy as np
import pandas as pd


def generate_data(data):
    """One row per user session, with ``t_start``/``t_end`` when the user has ``time_bounds``."""
    rows = []
    for item in data:
        bounds = item.get("time_bounds")
        for index, event in enumerate(item["events"]):
            row = {
                "key": item["key"],
                "temporal_folding": item["temporal_folding"],
                "grade": item["grade"],
                "max_grade": item["max_grade"],
                "events": event,
            }
            if bounds is not None:
                row["t_start"], row["t_end"] = bounds[index]
            rows.append(row)
    return pd.DataFrame(rows)


def format_tf_data(s) -> list:
    return [[event["event"] for event in user_sequence["events"]]
            for user_sequence in s.to_dict(orient="records")]


def extract_events(event_list):
    return [event_dict["event"] for event_dict in event_list]


def extract_events_vectorized(events_series):
    return events_series.apply(lambda x: [event_dict["event"] for event_dict in x])


def is_subsequence(subseq, sequence):
    if not subseq:
        return True
    if len(subseq) > len(sequence):
        return False

    sub_idx = 0
    sub_len = len(subseq)

    for elem in sequence:
        if elem == subseq[sub_idx]:
            sub_idx += 1
            if sub_idx == sub_len:
                return True
    return False


def count_subsequence_occurrences(pattern, sequence):
    """Number of occurrences of ``pattern`` in ``sequence``, as defined by Lo, Khoo and Liu (2008).

    An occurrence is a position j such that ``sequence[j]`` is the last event of the pattern and the
    prefix ``sequence[:j + 1]`` contains the whole pattern as a subsequence. For example, ``a, b`` occurs
    at positions 2 and 5 (counting from 1) of ``a, b, e, a, b, c``. Once the leftmost match of all but
    the last event ends at position k, every later position holding the last event is an occurrence.
    """
    if not pattern or not sequence:
        return 0

    *head, last = pattern
    matched = 0
    count = 0
    for event in sequence:
        if matched < len(head):
            if event == head[matched]:
                matched += 1
        elif event == last:
            count += 1
    return count


def get_supports(formatted, minsup, sequence_list, cache=None):
    """I-support: occurrences of the pattern summed over all sequences (Lo, Khoo and Liu, 2008)."""
    seq_key = tuple(sequence_list)

    if cache is not None and seq_key in cache:
        return cache[seq_key]

    total_matches = sum(count_subsequence_occurrences(sequence_list, seq) for seq in formatted)

    if cache is not None:
        cache[seq_key] = total_matches
    return total_matches


def matching_rows(target, data):
    """Boolean mask of the rows (sequences, or sessions with temporal folding) that contain ``target``."""
    return data["events"].apply(lambda x: is_subsequence(target, x))


def get_sequence_ids(target, data):
    """Keys of the sequences that contain ``target`` (a key repeats once per matching session)."""
    return data.loc[matching_rows(target, data), "key"].tolist()


def get_sequence_grade(rows):
    """Mean, standard deviation, median and mode of the grades of the matching ``rows``.

    ``rows`` holds only the sequences that contain the pattern; with temporal folding these are the
    matching sessions, so a student counts once per session that contains the pattern.
    """
    if rows.empty:
        return 0, 0, 0, 0

    grades = rows["grade"]

    mode_val = grades.mode()
    return (
        grades.mean(),
        grades.std(ddof=0),
        grades.median(),
        mode_val.iloc[0] if not mode_val.empty else 0
    )


def get_time_span(rows):
    """Total span, mean span, first start and last end of the matching ``rows``.

    ``rows`` holds only the sequences (or sessions, with temporal folding) that contain the pattern.
    Uses the ``t_start``/``t_end`` columns (session bounds before the F1 filter) when present.
    """
    if rows.empty:
        return [0, 0, 0, 0]

    if "t_start" in rows.columns:
        start_times, end_times = rows["t_start"], rows["t_end"]
    else:
        start_times = rows["events"].apply(lambda x: x[0]["time"])
        end_times = rows["events"].apply(lambda x: x[-1]["time"])

    total_time = end_times.max() - start_times.min()
    avg_time = (end_times - start_times).mean()

    return [total_time, avg_time, start_times.min(), end_times.max()]


def get_sequences_length(data):
    lengths = data["events"].apply(len).values
    return int(lengths.min()), int(lengths.max()), float(lengths.mean()), float(lengths.std(ddof=1))


def jaccard_similarity(seq1, seq2):
    set1 = set(seq1)
    set2 = set(seq2)

    if not set1 and not set2:
        return 1.0

    intersection = len(set1.intersection(set2))
    union = len(set1.union(set2))

    return intersection / union if union > 0 else 0.0


def jaccard_distance(seq1, seq2):
    """Jaccard distance between the event sets, in percent."""
    return (1 - jaccard_similarity(seq1, seq2)) * 100


def calculate_pattern_jaccard_distance(pattern, all_patterns_same_size):
    """Mean distance from ``pattern`` to the other patterns of the same size."""
    if len(all_patterns_same_size) <= 1:
        return 100.0

    distances = []
    for other_pattern in all_patterns_same_size:
        if pattern != other_pattern:
            distances.append(jaccard_distance(pattern, other_pattern))

    return statistics.mean(distances) if distances else 100.0


def calculate_scenery_jaccard_diversity(all_patterns):
    """Mean distance over all pattern pairs of a scenario."""
    if len(all_patterns) <= 1:
        return 0.0

    distances = []
    for i, pattern1 in enumerate(all_patterns):
        for pattern2 in all_patterns[i + 1:]:
            distances.append(jaccard_distance(pattern1, pattern2))

    return statistics.mean(distances) if distances else 0.0


def format_stat_with_std(values, decimals=2):
    """Format as ``"mean (+- std)"``."""
    if hasattr(values, 'tolist'):
        values = values.tolist()

    if not values or len(values) == 0:
        return "0.00 (+- 0)"

    try:
        mean_val = statistics.mean(values)
        std_val = statistics.stdev(values)
        return f"{mean_val:.{decimals}f} (+- {std_val:.{decimals}f})"
    except statistics.StatisticsError:
        mean_val = statistics.mean(values)
        return f"{mean_val:.{decimals}f} (+- 0)"
    except Exception:
        return "0.00 (+- 0)"


def parse_mean_std(text: str):
    """Parse ``"mean (+- std)"`` into ``(mean, std)``; ``(nan, nan)`` if invalid."""
    try:
        mean_part, rest = text.split(" (+- ")
        std_part = rest.rstrip(")")
        return float(mean_part), float(std_part)
    except Exception:
        return np.nan, np.nan


def calculate_support_statistics(scenery, data):
    return {
        "scenery": scenery.split("-")[0],
        "i_support": format_stat_with_std(data['i_support']),
        "s_support": format_stat_with_std(data['ids']),
    }


def compute_pattern_metrics(seq, formatted, all_sequences, original_seq, max_grade, minsup, cache=None):
    sequence_list = seq["sequence"]
    i_support = get_supports(formatted, minsup, sequence_list, cache)
    mask = matching_rows(sequence_list, all_sequences)
    ids = all_sequences.loc[mask, "key"].tolist()
    avg, dev, median, mode = get_sequence_grade(all_sequences.loc[mask])
    total_time, avg_time, initial_time, final_time = get_time_span(original_seq.loc[mask])

    return {
        "sequence_size": len(sequence_list),
        "sequence": sequence_list,
        "total": seq["total"],
        "total_time_span": total_time,
        "avg_time_span": avg_time,
        "i_support": i_support,
        "s_support": len(ids),
        "ids": ids,
        "grade_avg": avg,
        "grade_avg_deviation": dev,
        "grade_median": median,
        "grade_mode": mode,
        "max_grade": max_grade,
        "jaccard_distance": 0.0,
        "initial_time": initial_time,
        "final_time": final_time,
    }


def find_extreme_patterns(sequences):
    """Most and least repeated patterns (the least ignores patterns seen only once)."""
    most_repeated = {"total": 0}
    least_repeated = {"total": float('inf')}

    for sequence in sequences:
        if sequence["total"] > most_repeated["total"]:
            most_repeated = sequence.copy()
        if 1 < sequence["total"] < least_repeated["total"]:
            least_repeated = sequence.copy()

    return most_repeated, least_repeated


def collect_statistics(sequences):
    lengths = []
    times = []

    for sequence in sequences:
        lengths.append(sequence["sequence_size"])
        if sequence.get("initial_time", 0) > 0:
            times.extend([sequence["initial_time"], sequence["final_time"]])

    return lengths, times


def group_patterns_by_size(final_result):
    patterns_by_size = {}
    all_patterns = []

    for key, data in final_result.items():
        for sequence in data["sequences"]:
            pattern = sequence["sequence"]
            size = len(pattern)

            if size not in patterns_by_size:
                patterns_by_size[size] = []

            patterns_by_size[size].append(pattern)
            all_patterns.append(pattern)

    return patterns_by_size, all_patterns


def apply_jaccard_distances(final_result, patterns_by_size):
    for key, data in final_result.items():
        for sequence in data["sequences"]:
            pattern_size = sequence["sequence_size"]
            patterns_same_size = patterns_by_size.get(pattern_size, [])
            sequence["jaccard_distance"] = calculate_pattern_jaccard_distance(
                sequence["sequence"],
                patterns_same_size
            )


def calculate_general_statistics(lengths, times, original_seq, total_sequences,
                                 scenery_diversity, all_jaccard_distances,
                                 scenery, max_grade, minsup):
    lengths.sort()
    times = [t for t in times if t > 0]
    times.sort()

    min_len, max_len, avg_len, dev_len = get_sequences_length(original_seq)

    try:
        avg_pattern_length = f"{statistics.mean(lengths):.2f} (+- {statistics.stdev(lengths):.2f})"
    except Exception:
        avg_pattern_length = f"{statistics.mean(lengths):.2f} (+- 0)"

    try:
        avg_jaccard = f"{statistics.mean(all_jaccard_distances):.2f} (+- {statistics.stdev(all_jaccard_distances):.2f})"
    except Exception:
        avg_jaccard = f"{statistics.mean(all_jaccard_distances):.2f} (+- 0)" if all_jaccard_distances else "0.00 (+- 0)"

    return {
        "scenery": scenery.split("-")[0],
        "minsup": minsup,
        "max_grade": max_grade,
        "total_sequences": total_sequences,
        "time_span_in_days": (
            datetime.datetime.fromtimestamp(times[-1]) - datetime.datetime.fromtimestamp(times[0])
        ).days if times else 0,
        "longest_pattern_length": lengths[-1] if lengths else 0,
        "shortest_pattern_length": lengths[0] if lengths else 0,
        "average_pattern_length": avg_pattern_length,
        "longest_sequence_length": max_len,
        "shortest_sequence_length": min_len,
        "average_sequence_length": f"{avg_len:.2f} (+- {dev_len:.2f})",
        "jaccard_diversity": f"{scenery_diversity:.2f}",
        "avg_jaccard_distance": avg_jaccard,
        "i_support": "",
        "s_support": "",
    }


def metrics(mining_results, sequences, *, scenery="0", minsup=0.08):
    """Compute the metrics of one scenario.

    Returns ``(per_pattern_results, general_info_row)``, or ``(None, None)`` if there is no data.
    """
    all_sequences = generate_data(sequences)
    if all_sequences.empty:
        return None, None

    support_cache = {}

    original_seq = all_sequences.copy()
    max_grade = int(all_sequences["max_grade"].iloc[0])
    formatted = format_tf_data(all_sequences)
    all_sequences["events"] = extract_events_vectorized(all_sequences["events"])

    final_result = {
        f"{i}_sequences": {"sequences": [], "most_repeated": {}, "least_repeated": {}}
        for i in range(1, len(mining_results) + 1)
    }

    for key, data in mining_results.items():
        for seq in data["sequences"]:
            pattern_metrics = compute_pattern_metrics(
                seq, formatted, all_sequences, original_seq, max_grade, minsup, support_cache
            )
            final_result[key]["sequences"].append(pattern_metrics)

        most, least = find_extreme_patterns(final_result[key]["sequences"])
        final_result[key]["most_repeated"] = most
        final_result[key]["least_repeated"] = least

    patterns_by_size, all_patterns = group_patterns_by_size(final_result)
    apply_jaccard_distances(final_result, patterns_by_size)

    all_lengths = []
    all_times = []
    all_jaccard_distances = []

    for key, data in final_result.items():
        lengths, times = collect_statistics(data["sequences"])
        all_lengths.extend(lengths)
        all_times.extend(times)

        for sequence in data["sequences"]:
            all_jaccard_distances.append(sequence["jaccard_distance"])

    scenery_diversity = calculate_scenery_jaccard_diversity(all_patterns)
    total_patterns = sum(len(data["sequences"]) for data in mining_results.values())

    general_info = calculate_general_statistics(
        all_lengths, all_times, original_seq, total_patterns,
        scenery_diversity, all_jaccard_distances,
        scenery, max_grade, minsup
    )

    return final_result, general_info
