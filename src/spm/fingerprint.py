"""SHA-256 fingerprints of pipeline outputs, to detect changes in results without storing student data."""
import hashlib
import json
from pathlib import Path


def mining_fingerprint(mining_output: dict) -> str:
    canonical = json.dumps(mining_output, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def csv_fingerprint(path) -> str:
    text = Path(path).read_text(encoding="utf-8").replace("\r\n", "\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def collect(outputs_dir="outputs") -> dict:
    """Fingerprints of every mining JSON and per-scenario metrics CSV under ``outputs_dir``.

    Keys are ``"{course}/{activity}/{scenario}"``; values hold the ``mining`` and ``metrics`` hashes.
    """
    root = Path(outputs_dir)
    result = {}
    for path in sorted((root / "mining_results").glob("*/*/*_mining.json")):
        course, activity = path.parent.parent.name, path.parent.name
        scenario = path.name[: -len("_mining.json")]
        with open(path, encoding="utf-8") as f:
            entry = {"mining": mining_fingerprint(json.load(f))}
        csv_path = root / "results" / course / activity / "csv" / f"{scenario}.csv"
        if csv_path.exists():
            entry["metrics"] = csv_fingerprint(csv_path)
        result[f"{course}/{activity}/{scenario}"] = entry
    return result


def compare(expected: dict, actual: dict) -> list:
    """Human-readable differences between two fingerprint maps; empty when they match."""
    problems = []
    for key in sorted(expected.keys() | actual.keys()):
        if key not in actual:
            problems.append(f"missing: {key}")
        elif key not in expected:
            problems.append(f"unexpected: {key}")
        else:
            for part in sorted(expected[key].keys() | actual[key].keys()):
                if expected[key].get(part) != actual[key].get(part):
                    problems.append(f"changed: {key} ({part})")
    return problems
