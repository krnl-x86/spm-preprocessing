"""File-based pipeline on a small synthetic course, run in a temporary directory."""
import json

import pandas as pd

from spm.pipeline import run_metrics, run_mining, run_simplification
from spm.sceneries import SCENERY_DEFINITIONS

QUIZ = ("mod_quiz", "viewed", "course_module")
TRY = ("mod_quiz", "started", "attempt")
SUB = ("mod_quiz", "submitted", "attempt")


def _write_course(tmp_path, mapping_df):
    rows, next_id = [], 1
    for user in range(1, 7):
        t = 1000 + user
        for event, gap in [(QUIZ, 1 if user % 2 else 40), (QUIZ, 30), (TRY, 300), (SUB, 5)]:
            rows.append({"id": next_id, "userid": user, "t": t, "component": event[0], "action": event[1],
                         "target": event[2], "assignment_id": 999})
            next_id += 1
            t += gap
    paths = {name: tmp_path / f"{name}.csv" for name in ("logs", "mapping", "quiz", "grades")}
    pd.DataFrame(rows).to_csv(paths["logs"], index=False)
    mapping_df.to_csv(paths["mapping"], index=False)
    pd.DataFrame([{"id": 999, "t_open": 1000, "t_close": 9000}]).to_csv(paths["quiz"], index=False)
    pd.DataFrame([{"id": 999, "userid": u, "student_grade": 1.0, "max_grade": 2.0} for u in range(1, 7)]).to_csv(
        paths["grades"], index=False)
    return {name: str(path) for name, path in paths.items()}


def test_filtered_variant_end_to_end(tmp_path, mapping_df, monkeypatch):
    files = _write_course(tmp_path, mapping_df)
    monkeypatch.chdir(tmp_path)
    scenarios = [SCENERY_DEFINITIONS[0], SCENERY_DEFINITIONS[7]]
    dirs = {"sceneries": "out/sceneries", "mining": "out/mining", "results": "out/results"}

    run_simplification(1, 1, 999, out_dir=dirs["sceneries"], scenarios=scenarios, filter_percentile=50,
                       long_percentile=50, duration_options={"outlier_k": 3}, **files)
    run_mining(1, 1, minsup=0.5, scenarios=scenarios, sceneries_dir=dirs["sceneries"], out_dir=dirs["mining"])
    run_metrics(1, 1, minsup=0.5, total_sequences=6, scenarios=scenarios, sceneries_dir=dirs["sceneries"],
                mining_dir=dirs["mining"], out_dir=dirs["results"])

    out = tmp_path / "out"
    params = json.loads((out / "sceneries/1/1/run_params.json").read_text())
    assert params == {"scenarios": ["0-zero", "7-seventh"], "filter_percentile": 50, "long_percentile": 50,
                      "duration_options": {"outlier_k": 3}}
    assert sorted(p.name for p in (out / "sceneries/1/1").glob("*.json")) == [
        "0-zero.json", "7-seventh.json", "run_params.json"]

    stats = pd.read_csv(out / "sceneries/1/1/filter_stats.csv", sep=";")
    zero = stats[stats["scenery"] == "0-zero"].set_index("action")
    assert zero.loc["assignment_vis", "removed"] == 3
    assert zero.loc["assignment_sub", "removed"] == 0 and pd.isna(zero.loc["assignment_sub", "minimum_s"])
    assert (stats["emptied_users"] == 0).all()
    assert zero.loc["assignment_vis", "long"] == 3 and zero["long_threshold_s"].notna().all()

    users = json.loads((out / "sceneries/1/1/0-zero.json").read_text())
    assert all(len(u["events"][0]) == 3 for u in users if int(u["key"]) % 2)
    assert all("time_bounds" in u for u in users)
    assert any(e["event"].endswith(":long") for u in users for e in u["events"][0])

    general = pd.read_csv(out / "results/1/1/general_info.csv", sep=";")
    assert sorted(general["scenery"].astype(int)) == [0, 7]
