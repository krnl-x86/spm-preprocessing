"""Default input and output paths, relative to the repository root."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data" / "raw"
OUTPUTS_DIR = ROOT / "outputs"


def raw(course) -> str:
    return f"data/raw/{course}"


def sceneries(course, activity) -> str:
    return f"outputs/sceneries/{course}/{activity}"


def mining(course, activity) -> str:
    return f"outputs/mining_results/{course}/{activity}"


def results(course, activity) -> str:
    return f"outputs/results/{course}/{activity}"


def figures() -> str:
    return "outputs/figures"
