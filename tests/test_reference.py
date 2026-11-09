"""Regression check against tests/reference/fingerprints.json; the real-data part is skipped without data/raw/."""
import json
from pathlib import Path

import pandas as pd
import pytest

from spm import io, metrics, mine, simplify
from spm.fingerprint import compare, csv_fingerprint, mining_fingerprint
from spm.pipeline import resolve_assignment_id
from spm.sceneries import SCENERY_DEFINITIONS
from spm.simplification import get_dates

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "tests" / "reference" / "fingerprints.json"
COURSE, ACTIVITY = 2060, 2
DATA = ROOT / "data" / "raw" / str(COURSE)
SCENARIOS = [0, 12, 18]


def test_compare_reports_each_difference():
    expected = {"a": {"mining": "1", "metrics": "2"}, "b": {"mining": "3"}}
    actual = {"a": {"mining": "1", "metrics": "X"}, "c": {"mining": "4"}}
    assert compare(expected, actual) == ["changed: a (metrics)", "missing: b", "unexpected: c"]
    assert compare(expected, expected) == []


@pytest.fixture(scope="module")
def real_data():
    if not REFERENCE.exists() or not (DATA / "event_mapping.csv").exists():
        pytest.skip("reference fingerprints or real data not available")
    return {
        "logs": pd.read_csv(DATA / f"see_course{COURSE}_logs_filtered.csv", index_col="id").sort_values("t"),
        "mapping": pd.read_csv(DATA / "event_mapping.csv"),
        "grades": pd.read_csv(DATA / f"see_course{COURSE}_quiz_grades.csv"),
        "quiz": pd.read_csv(DATA / f"see_course{COURSE}_quiz_list.csv"),
        "reference": json.loads(REFERENCE.read_text(encoding="utf-8")),
    }


@pytest.mark.parametrize("index", SCENARIOS)
def test_scenario_matches_reference(real_data, index, tmp_path, monkeypatch):
    scenario = SCENERY_DEFINITIONS[index]
    assignment_id = resolve_assignment_id(COURSE, ACTIVITY)
    start, end = get_dates(real_data["quiz"], assignment_id)

    sequences = simplify(real_data["logs"], real_data["mapping"], scenario, assignment_id=assignment_id,
                         initial_date=start, final_date=end, grades_df=real_data["grades"])
    # Same JSON round trip as the file-based pipeline.
    sequences = json.loads(json.dumps(sequences, default=str))
    patterns = mine(sequences, minsup=0.08)
    per_pattern, _ = metrics(patterns, sequences, scenery=scenario["path"], minsup=0.08)

    monkeypatch.chdir(tmp_path)
    io.write_result(per_pattern, scenario["path"], "results", True)

    expected = real_data["reference"][f"{COURSE}/{ACTIVITY}/{scenario['path']}"]
    assert mining_fingerprint(patterns) == expected["mining"]
    assert csv_fingerprint(tmp_path / "results" / "csv" / f"{scenario['path']}.csv") == expected["metrics"]
