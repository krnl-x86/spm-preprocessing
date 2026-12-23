import importlib.util
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import mannwhitneyu

SCRIPT = Path(__file__).parents[1] / "scripts" / "stats" / "long_events_grades.py"
spec = importlib.util.spec_from_file_location("long_events_grades", SCRIPT)
long_events_grades = importlib.util.module_from_spec(spec)
spec.loader.exec_module(long_events_grades)
van_elteren, rank_biserial = long_events_grades.van_elteren, long_events_grades.rank_biserial


def test_one_stratum_equals_mann_whitney():
    rng = np.random.default_rng(0)
    values, has = rng.integers(0, 6, 200) / 5, rng.random(200) < 0.4  # few distinct grades, so many ties
    p, r, used = van_elteren(values, has, np.zeros(200))
    expected = mannwhitneyu(values[has], values[~has], method="asymptotic", use_continuity=False)
    assert p == pytest.approx(expected.pvalue)
    assert r == pytest.approx(2 * expected.statistic / (has.sum() * (~has).sum()) - 1)
    assert used == 200


def test_effect_explained_by_the_strata_disappears():
    rng = np.random.default_rng(1)
    strata = np.repeat([0, 1], 500)
    has = rng.random(1000) < np.where(strata == 1, 0.8, 0.2)  # the second stratum has more long visits...
    values = strata + rng.normal(size=1000)  # ...and higher grades, but long visits have no effect of their own
    p, r, _ = van_elteren(values, has, strata)
    assert rank_biserial(values, has) > 0.2
    assert p > 0.05 and abs(r) < 0.1


def test_small_strata_are_left_out():
    values, has = np.arange(24.0), np.array([True, False] * 12)
    strata = np.array([0] * 20 + [1] * 4)
    assert van_elteren(values, has, strata)[2] == 20
    assert np.isnan(van_elteren(values[20:], has[20:], strata[20:])[0])
