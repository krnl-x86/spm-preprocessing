"""Sequential pattern mining over Moodle logs."""
from importlib.metadata import PackageNotFoundError, version

from . import config, paths
from .metrics import metrics
from .mining import mine
from .pipeline import run_metrics, run_mining, run_pipeline, run_simplification
from .sceneries import SCENERY_DEFINITIONS, SCENERIES_NAMES
from .simplification import simplify

try:
    __version__ = version("spm-torres")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"

__all__ = [
    "__version__",
    "simplify",
    "mine",
    "metrics",
    "run_simplification",
    "run_mining",
    "run_metrics",
    "run_pipeline",
    "SCENERY_DEFINITIONS",
    "SCENERIES_NAMES",
    "config",
    "paths",
]
