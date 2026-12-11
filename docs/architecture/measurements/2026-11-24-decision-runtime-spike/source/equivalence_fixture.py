"""Write a fixture pair that feeds pico and pico-t the identical piece sequence.

The trim renumbers the vocabulary, so the two models cannot share token ids. To
test the trim's arithmetic rather than its effect on tokenization, this takes
pico-t's tokenization of a prompt, reads off its pieces, and looks the same
pieces up in pico's vocabulary. Both models then see the same input, so their
option-code probabilities must agree up to floating-point rounding.
"""

import argparse
import json
from pathlib import Path


def load_vocabulary(path: Path):
    document = json.loads(path.read_text(encoding="utf-8"))
    vocabulary = dict(document["model"]["vocab"])
    # Special tokens live in added_tokens, not in the BPE vocabulary map.
    for entry in document.get("added_tokens", []):
        vocabulary.setdefault(entry["content"], entry["id"])
    return vocabulary, {index: text for text, index in vocabulary.items()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures-trimmed", required=True, help="pico-t fixtures TSV")
    parser.add_argument("--tokenizer-trimmed", required=True)
    parser.add_argument("--tokenizer-full", required=True)
    parser.add_argument("--out-full", required=True)
    parser.add_argument("--out-trimmed", required=True)
    arguments = parser.parse_args()

    trimmed_vocabulary, trimmed_reverse = load_vocabulary(Path(arguments.tokenizer_trimmed))
    full_vocabulary, _ = load_vocabulary(Path(arguments.tokenizer_full))

    full_lines, trimmed_lines, skipped = [], [], 0
    for line in Path(arguments.fixtures_trimmed).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        fields = line.split("\t")
        trimmed_ids = [int(x) for x in fields[10].split(",")]
        code_ids = [int(x) for x in fields[7].split(",")]
        head_ids = [int(x) for x in fields[8].split(",")]
        tail_ids = [int(x) for x in fields[9].split(",")]

        def translate(ids):
            out = []
            for identifier in ids:
                piece = trimmed_reverse.get(identifier)
                if piece is None or piece not in full_vocabulary:
                    return None
                out.append(full_vocabulary[piece])
            return out

        full_ids = translate(trimmed_ids)
        full_codes = translate(code_ids)
        full_head = translate(head_ids)
        full_tail = translate(tail_ids)
        if None in (full_ids, full_codes, full_head, full_tail):
            skipped += 1
            continue
        csv = lambda values: ",".join(str(v) for v in values)
        full_lines.append("\t".join(fields[:7] + [csv(full_codes), csv(full_head),
                                                  csv(full_tail), csv(full_ids), fields[11]]))
        trimmed_lines.append(line)

    Path(arguments.out_full).write_text("\n".join(full_lines) + "\n", encoding="utf-8")
    Path(arguments.out_trimmed).write_text("\n".join(trimmed_lines) + "\n", encoding="utf-8")
    print(f"wrote {len(full_lines)} paired prompts, skipped {skipped} "
          f"(a piece was missing from the full vocabulary)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
