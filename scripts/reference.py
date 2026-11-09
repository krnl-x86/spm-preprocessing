"""Save or check the reference fingerprints of the pipeline outputs.

Usage:
    python scripts/reference.py save    # write tests/reference/fingerprints.json from outputs/
    python scripts/reference.py check   # compare outputs/ with the saved fingerprints
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
from spm.fingerprint import collect, compare

REFERENCE = Path("tests/reference/fingerprints.json")


def main():
    parser = argparse.ArgumentParser(description="Save or check reference fingerprints.")
    parser.add_argument("action", choices=["save", "check"])
    parser.add_argument("--outputs", default="outputs", help="Outputs root (default: outputs)")
    args = parser.parse_args()

    actual = collect(args.outputs)
    if not actual:
        print(f"Error: no mining results under {args.outputs}/mining_results.")
        sys.exit(1)

    if args.action == "save":
        REFERENCE.parent.mkdir(parents=True, exist_ok=True)
        REFERENCE.write_text(json.dumps(actual, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Saved {len(actual)} scenario fingerprints to {REFERENCE}")
        return

    expected = json.loads(REFERENCE.read_text(encoding="utf-8"))
    problems = compare(expected, actual)
    for line in problems:
        print(line)
    differing = {line.split(": ", 1)[1].split(" (")[0] for line in problems}
    print(f"{len(expected.keys() - differing)} of {len(expected)} scenarios match the reference.")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
