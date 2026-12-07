import pytest

from spm.cli import build_parser
from spm.pipeline import _expand_sceneries, _variant_filter, _variant_long, resolve_assignment_id, resolve_total_sequences, variant_dirs
from spm.sceneries import BASE_SCENARIOS, SCENERIES_NAMES, variant_scenarios


def test_parser_pipeline_defaults():
    args = build_parser().parse_args(["pipeline", "--course", "2060", "--activity", "2"])
    assert args.command == "pipeline"
    assert args.course == 2060
    assert args.activity == 2
    assert args.minsup == 0.08
    assert args.total_sequences is None
    assert args.use_split is False
    assert args.assignment_id is None


def test_parser_duration_defaults():
    args = build_parser().parse_args(["pipeline", "-co", "2060", "-act", "2"])
    assert args.variant == "F0"
    assert args.filter_percentile is None
    assert args.long_percentile is None
    assert (args.outlier_k, args.outlier_scale, args.min_user_occurrences) == (1.5, "log", 5)


def test_parser_variant_choices():
    assert build_parser().parse_args(["mine", "-co", "2060", "-act", "2", "--variant", "F1"]).variant == "F1"
    with pytest.raises(SystemExit):
        build_parser().parse_args(["mine", "-co", "2060", "-act", "2", "--variant", "F9"])


def test_variants():
    assert [s["path"] for s in variant_scenarios("F0")] == list(SCENERIES_NAMES)
    f1 = [int(s["path"].split("-")[0]) for s in variant_scenarios("F1")]
    assert f1 == BASE_SCENARIOS == [0, 3, 4, 7, 8, 9, 10, 11, 18, 19, 22, 23]
    assert not any(s["coalescing_repeating"] or (s["tf"] and s["multilevel"]) for s in variant_scenarios("F1"))
    assert variant_dirs("F0")["results"] == "outputs/results"
    assert variant_dirs("F1") == {"sceneries": "outputs/F1/sceneries", "mining": "outputs/F1/mining_results",
                                  "results": "outputs/F1/results"}
    assert variant_scenarios("F2") == variant_scenarios("F1")
    assert variant_dirs("F2")["results"] == "outputs/F2/results"
    assert variant_scenarios("F2-P75") == variant_scenarios("F1")
    assert variant_dirs("F2-P75")["results"] == "outputs/F2_P75/results"


def test_variant_filter_percentile():
    assert _variant_filter("F0") is None and _variant_filter("F0", 5) is None
    assert [_variant_filter(v) for v in ("F1", "F1-P5", "F1-P15", "F2", "F2-P75")] == [10, 5, 15, 10, 10]
    assert _variant_filter("F1", 20) == 20
    assert variant_scenarios("F1-P5") == variant_scenarios("F1-P15") == variant_scenarios("F1")
    assert variant_dirs("F1-P5")["results"] == "outputs/F1_P5/results"
    assert variant_dirs("F1-P15")["results"] == "outputs/F1_P15/results"
    assert (_variant_long("F1-P5"), _variant_long("F1-P15")) == (None, None)


def test_variant_long_percentile():
    assert (_variant_long("F0"), _variant_long("F1")) == (None, None)
    assert (_variant_long("F2"), _variant_long("F2-P75")) == (90, 75)
    assert _variant_long("F2", 80) == 80 and _variant_long("F1", 80) is None
    assert build_parser().parse_args(["mine", "-co", "2060", "-act", "2", "--variant", "F2"]).variant == "F2"


def test_parser_subcommands_exist():
    for cmd in ("simplify", "mine", "metrics", "pipeline"):
        args = build_parser().parse_args([cmd, "-co", "2065", "-act", "1"])
        assert args.command == cmd


def test_parser_requires_subcommand():
    with pytest.raises(SystemExit):
        build_parser().parse_args([])


def test_resolve_assignment_id_from_map():
    assert resolve_assignment_id(2060, 1) == 12841
    assert resolve_assignment_id(2060, 2) == 12842
    assert resolve_assignment_id(2065, 1) == 12874


def test_resolve_assignment_id_explicit_override():
    assert resolve_assignment_id(2060, 2, 55555) == 55555


def test_resolve_total_sequences_from_map():
    assert resolve_total_sequences(2060, 1) == 2057
    assert resolve_total_sequences(2060, 2) == 1990
    assert resolve_total_sequences(2060, 4) == 1851
    assert resolve_total_sequences(2065, 1) == 1765
    assert resolve_total_sequences(2065, 3) == 1535


def test_resolve_total_sequences_explicit_override():
    assert resolve_total_sequences(2060, 2, 999) == 999


def test_resolve_total_sequences_out_of_range():
    with pytest.raises(ValueError):
        resolve_total_sequences(2065, 4)


def test_resolve_assignment_id_unknown_course_raises():
    with pytest.raises(ValueError):
        resolve_assignment_id(1234, 1)


def test_resolve_assignment_id_out_of_range_raises():
    with pytest.raises(ValueError):
        resolve_assignment_id(2060, 99)


def test_expand_sceneries():
    assert _expand_sceneries(False) == list(SCENERIES_NAMES)
    split = _expand_sceneries(True)
    assert len(split) == 2 * len(SCENERIES_NAMES)
    assert split[0].endswith("_high")
    assert split[1].endswith("_low")
