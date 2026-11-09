"""Small synthetic fixtures, so the tests do not need data/raw/."""
import pandas as pd
import pytest


@pytest.fixture
def mapping_df():
    return pd.DataFrame(
        [
            {"component": "mod_quiz", "action": "viewed", "target": "course_module", "class": "assignment_vis"},
            {"component": "mod_quiz", "action": "started", "target": "attempt", "class": "assignment_try"},
            {"component": "mod_quiz", "action": "submitted", "target": "attempt", "class": "assignment_sub"},
            {"component": "core", "action": "viewed", "target": "course", "class": "course_vis"},
        ]
    )


@pytest.fixture
def quiz_df():
    return pd.DataFrame(
        [
            {"id": 999, "course_id": 1, "name": "Atividade X", "t_open": 1000, "t_close": 9000},
        ]
    )


@pytest.fixture
def sequences():
    """Four users; the pattern ["a", "b"] appears in three of them."""
    def user(key, names):
        events = [{"event": n, "time": i + 1} for i, n in enumerate(names)]
        return {
            "key": key,
            "temporal_folding": False,
            "grade": 2.0,
            "max_grade": 2.0,
            "events": [events],
        }

    return [
        user("1", ["a", "b", "c"]),
        user("2", ["a", "b"]),
        user("3", ["a", "b", "d"]),
        user("4", ["x", "y"]),
    ]
