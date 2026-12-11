"""Summarize actual App Group records without inferring a kill reason."""

import argparse
import collections
import json
import pathlib


def summarize(path):
    groups = collections.defaultdict(list)
    for line in path.read_text().splitlines():
        record = json.loads(s=line)
        groups[record["run"]].append(record)
    results = []
    for run, records in groups.items():
        entry = {"run": run, "records": len(records)}
        ramps = [record for record in records if record["event"] == "ramp-step"]
        if ramps:
            steps = [record["step"] for record in ramps]
            assert steps == list(range(1, len(steps) + 1)), (run, steps)
            last = ramps[-1]
            entry.update(last_step=last["step"], last=last,
                         last_footprint_mib=last["phys_footprint_bytes"] / 2**20,
                         cap_reached=any(record["event"] == "ramp-cap-reached"
                                         for record in records))
        else:
            entry["events"] = records
        results.append(entry)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=pathlib.Path)
    args = parser.parse_args()
    print(json.dumps(obj=summarize(path=args.log), indent=2))
