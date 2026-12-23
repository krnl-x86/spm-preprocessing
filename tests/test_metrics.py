from spm.metrics import (
    count_subsequence_occurrences,
    format_stat_with_std,
    generate_data,
    get_supports,
    get_time_span,
    is_subsequence,
    jaccard_distance,
    jaccard_similarity,
    metrics,
    parse_mean_std,
)
from spm.mining import mine


def test_jaccard_identical_sequences():
    assert jaccard_similarity(["a", "b"], ["a", "b"]) == 1.0
    assert jaccard_distance(["a", "b"], ["a", "b"]) == 0.0


def test_jaccard_disjoint_sequences():
    assert jaccard_similarity(["a"], ["b"]) == 0.0
    assert jaccard_distance(["a"], ["b"]) == 100.0


def test_is_subsequence():
    assert is_subsequence(["a", "c"], ["a", "b", "c"]) is True
    assert is_subsequence(["c", "a"], ["a", "b", "c"]) is False
    assert is_subsequence([], ["a"]) is True


def test_count_subsequence_occurrences():
    assert count_subsequence_occurrences(["a", "b"], ["a", "b", "c"]) == 1
    assert count_subsequence_occurrences(["a", "b"], ["a", "b", "a", "b"]) == 2
    # events before the pattern do not count
    assert count_subsequence_occurrences(["a", "b"], ["x", "x", "x", "a", "b"]) == 1
    assert count_subsequence_occurrences(["a", "a"], ["a", "a", "a"]) == 2
    assert count_subsequence_occurrences(["a", "b"], ["b", "a"]) == 0
    assert count_subsequence_occurrences(["a"], ["a", "x", "a"]) == 2


def test_count_subsequence_occurrences_follows_lo_et_al_example():
    # Lo, Khoo and Liu (2008): in DB_EX, <a,b> has 4 occurrences and <a,b,c> has 2.
    db = [list("abeabc"), list("acbeaebc")]
    assert [count_subsequence_occurrences(["a", "b"], s) for s in db] == [2, 2]
    assert sum(count_subsequence_occurrences(["a", "b", "c"], s) for s in db) == 2


def test_get_supports_uses_cache():
    formatted = [["a", "b", "c"], ["a", "b"]]
    cache = {}
    first = get_supports(formatted, 0.0, ["a", "b"], cache)
    assert first == 2
    assert tuple(["a", "b"]) in cache
    assert get_supports(formatted, 0.0, ["a", "b"], cache) == 2


def test_format_and_parse_stat_round_trip():
    s = format_stat_with_std([1, 2, 3])
    assert s == "2.00 (+- 1.00)"
    assert parse_mean_std(s) == (2.0, 1.0)


def test_format_stat_single_value_has_zero_std():
    assert format_stat_with_std([5]) == "5.00 (+- 0)"


def test_metrics_end_to_end(sequences):
    mining_results = mine(sequences, minsup=0.5)
    final, general = metrics(mining_results, sequences, scenery="3-third", minsup=0.08)

    assert general["scenery"] == "3"
    assert general["minsup"] == 0.08
    expected_total = sum(len(d["sequences"]) for d in mining_results.values())
    assert general["total_sequences"] == expected_total
    assert "jaccard_diversity" in general

    for data in final.values():
        for seq in data["sequences"]:
            assert "jaccard_distance" in seq
            assert "i_support" in seq
            assert seq["sequence_size"] == len(seq["sequence"])


def test_time_span_uses_unfiltered_bounds_when_present(sequences):
    data = generate_data(sequences)
    assert get_time_span(data[data.key == "1"]) == [2, 2, 1, 3]

    filtered = generate_data([dict(sequences[0], time_bounds=[[0, 10]])])
    assert get_time_span(filtered) == [10, 10, 0, 10]


def test_metrics_with_temporal_folding_use_only_the_matching_sessions():
    def session(*pairs):
        return [{"event": e, "time": t} for e, t in pairs]

    users = [
        {"key": "1", "temporal_folding": True, "grade": 2.0, "max_grade": 2,
         "events": [session(("a", 0), ("b", 100)), session(("c", 10_000), ("d", 19_000))]},
        {"key": "2", "temporal_folding": True, "grade": 0.0, "max_grade": 2,
         "events": [session(("a", 0), ("b", 300))]},
    ]
    mining = {"1_sequences": {"sequences": []},
              "2_sequences": {"sequences": [{"sequence": ["a", "b"], "total": 2}]}}
    final, _ = metrics(mining, users, scenery="19")
    pattern = final["2_sequences"]["sequences"][0]
    assert pattern["s_support"] == 2
    assert pattern["grade_avg"] == 1.0          # sessions with a>b only, not the c>d session of user 1
    assert pattern["avg_time_span"] == 200.0    # (100 + 300) / 2


def test_metrics_empty_returns_none():
    assert metrics({}, [], scenery="0") == (None, None)
