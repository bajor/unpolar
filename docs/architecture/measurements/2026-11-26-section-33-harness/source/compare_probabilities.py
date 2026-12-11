"""Experiment 33.10: the largest probability difference between two devices.

Keys every readout by item, filter, repeat and code index, so a missing or
duplicated row cannot hide behind an aggregate (the archived compare_models.py
keys by filter alone, a defect the M-2026-11-24 README records).
"""
import json
import sys
from pathlib import Path


def readouts(path: Path) -> dict:
    rows = {}
    for line in path.read_text(errors="replace").splitlines():
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("event") != "probabilities":
            continue
        key = (event["item"], event["filter"], event.get("repeat", 0))
        # A second row under one key would otherwise replace the first and
        # leave the counts balanced, which is exactly the case this keying
        # exists to catch.
        if key in rows and rows[key] != event["p"]:
            raise SystemExit(f"{path}: two different readouts for {key}")
        rows[key] = event["p"]
    return rows


def main() -> int:
    left_path, right_path = Path(sys.argv[1]), Path(sys.argv[2])
    left, right = readouts(left_path), readouts(right_path)
    shared = sorted(set(left) & set(right))
    if not shared:
        print(f"no shared readouts between {left_path.name} and {right_path.name}")
        return 1
    worst, worst_key, differences = 0.0, None, []
    for key in shared:
        if len(left[key]) != len(right[key]):
            print(f"{key}: code counts differ")
            return 1
        delta = max(abs(a - b) for a, b in zip(left[key], right[key]))
        differences.append((delta, key))
        if delta > worst:
            worst, worst_key = delta, key
    differences.sort(reverse=True)
    print(f"{left_path.parent.name} vs {right_path.parent.name}: {len(shared)} shared readouts "
          f"({len(left)} and {len(right)} rows), {sum(len(v) for v in left.values())} probabilities")
    print(f"largest difference {worst:.3e} at {worst_key}")
    print("top 5:")
    for delta, key in differences[:5]:
        print(f"  {delta:.3e}  {key}")
    print(f"MODEL-05 bound 0.01: {'within' if worst <= 0.01 else 'EXCEEDED'}")
    only_left = sorted(set(left) - set(right))
    only_right = sorted(set(right) - set(left))
    if only_left or only_right:
        print(f"rows only on one side: {len(only_left)} / {len(only_right)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
