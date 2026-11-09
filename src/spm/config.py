"""Default run settings used by the scripts in ``scripts/``."""

from spm.sceneries import SCENERIES_NAMES  # noqa: F401
from spm.pipeline import resolve_total_sequences

COURSE = 2060
ACTIVITY = 2
USE_SPLIT = False
MINSUP = 0.08
TOTAL_SEQUENCES = resolve_total_sequences(COURSE, ACTIVITY)
