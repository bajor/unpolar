"""Compare pico and pico-t on the same prompts.

Reports, per prompt, whether the two tokenizers produce the same sequence of
token pieces (the trim renumbers ids, so pieces are compared, not ids), and the
largest difference between the two models' calibrated probabilities. A prompt
whose pieces are identical is the case the trim rule is meant to preserve.
"""

import argparse
import json
from pathlib import Path


def pieces(tokenizer_path: Path, ids):
    document = json.loads(tokenizer_path.read_text(encoding="utf-8"))
    vocabulary = dict(document["model"]["vocab"])
    for entry in document.get("added_tokens", []):
        vocabulary.setdefault(entry["content"], entry["id"])
    reverse = {index: text for text, index in vocabulary.items()}
    return [reverse.get(identifier, f"<{identifier}>") for identifier in ids]


def read_fixtures(path: Path):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        fields = line.split("\t")
        rows[fields[1]] = dict(item=fields[0], filter=fields[1], type=fields[2],
                               whole=[int(x) for x in fields[10].split(",")])
    return rows


def read_probabilities(path: Path):
    result = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("event") == "probabilities" and row.get("repeat") == 0:
            result[row["filter"]] = row["p"]
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures-a", required=True)
    parser.add_argument("--fixtures-b", required=True)
    parser.add_argument("--tokenizer-a", required=True)
    parser.add_argument("--tokenizer-b", required=True)
    parser.add_argument("--evidence-a", required=True)
    parser.add_argument("--evidence-b", required=True)
    arguments = parser.parse_args()

    a_fixtures = read_fixtures(Path(arguments.fixtures_a))
    b_fixtures = read_fixtures(Path(arguments.fixtures_b))
    a_probabilities = read_probabilities(Path(arguments.evidence_a))
    b_probabilities = read_probabilities(Path(arguments.evidence_b))

    print(f"{'filter':24s} {'type':7s} {'tok_a':>6s} {'tok_b':>6s} {'pieces':>7s} {'max|dp|':>10s}")
    print("-" * 70)
    same_count = 0
    worst_same, worst_other = 0.0, 0.0
    for name, a in a_fixtures.items():
        b = b_fixtures.get(name)
        if b is None:
            continue
        a_pieces = pieces(Path(arguments.tokenizer_a), a["whole"])
        b_pieces = pieces(Path(arguments.tokenizer_b), b["whole"])
        identical = a_pieces == b_pieces
        same_count += identical
        pa, pb = a_probabilities.get(name), b_probabilities.get(name)
        difference = (max(abs(x - y) for x, y in zip(pa, pb))
                      if pa and pb and len(pa) == len(pb) else float("nan"))
        if identical:
            worst_same = max(worst_same, 0.0 if difference != difference else difference)
        else:
            worst_other = max(worst_other, 0.0 if difference != difference else difference)
        print(f"{name:24s} {a['type']:7s} {len(a['whole']):6d} {len(b['whole']):6d} "
              f"{'same' if identical else 'differ':>7s} {difference:10.3e}")
    print()
    print(f"prompts with identical pieces: {same_count}/{len(a_fixtures)}")
    print(f"largest |dp| where pieces are identical: {worst_same:.3e}")
    print(f"largest |dp| where pieces differ:        {worst_other:.3e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
