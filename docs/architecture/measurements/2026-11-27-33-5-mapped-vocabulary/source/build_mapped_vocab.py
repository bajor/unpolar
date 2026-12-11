"""Build the prebuilt, mappable vocabulary that 33.5 names but never measured.

Candidates A, B and C all pay to build pico's vocabulary in memory. This
writes the same content once, offline, in a layout a device can use directly
from a read-only mapping: no parse, no allocation, no copy. Binary search over
a sorted blob replaces the hash map.

Layout, little endian, every section 8-byte aligned:

    magic    8 bytes  "UPVOCAB1"
    counts   2 x u32  tokens, merges
    sections 6 x u64  offset and length of token blob, token index, merge blob
    token blob        token texts, UTF-8, sorted by byte sequence, NUL ended
    token index       per token: u32 offset into the blob, u32 id
    merge blob        "left\\x1fright" pairs, sorted, NUL ended
    merge index       per pair: u32 offset into the merge blob, u32 rank

Sorting by bytes is what lets a reader binary search without building
anything. Rank is the merge's position in the original list, which is the
only thing a BPE encoder needs from it.
"""
import argparse
import json
import struct
from pathlib import Path

MAGIC = b"UPVOCAB2"
HEADER = struct.Struct("<8sII8Q")
SEPARATOR = b"\x1f"


def pad(blob: bytearray) -> None:
    while len(blob) % 8:
        blob.append(0)


def build(tokenizer_json: Path, out: Path, parity_out: Path, parity_count: int) -> dict:
    model = json.loads(tokenizer_json.read_text())["model"]
    vocabulary = model["vocab"]
    merges = model["merges"]

    tokens = sorted((token.encode("utf-8"), identifier)
                    for token, identifier in vocabulary.items())
    # A pair is either ["left", "right"] or "left right". Split once: a piece
    # may itself contain a space, and replacing every space would corrupt it.
    pairs = sorted((SEPARATOR.join(piece.encode("utf-8") for piece in
                    (pair if isinstance(pair, list) else pair.split(" ", 1))), rank)
                   for rank, pair in enumerate(merges))

    token_blob, token_index = bytearray(), bytearray()
    for text, identifier in tokens:
        token_index += struct.pack("<II", len(token_blob), identifier)
        token_blob += text + b"\0"
    pad(token_blob)

    merge_blob, merge_index = bytearray(), bytearray()
    for text, rank in pairs:
        merge_index += struct.pack("<II", len(merge_blob), rank)
        merge_blob += text + b"\0"
    pad(merge_blob)

    body = bytearray()
    places = {}
    for name, part in (("token_blob", token_blob), ("token_index", token_index),
                       ("merge_blob", merge_blob), ("merge_index", merge_index)):
        pad(body)
        places[name] = (HEADER.size + len(body), len(part))
        body += part

    header = HEADER.pack(MAGIC, len(tokens), len(pairs),
                         *places["token_blob"], *places["token_index"],
                         *places["merge_blob"], *places["merge_index"])
    out.write_bytes(header + bytes(body))

    # Sample evenly and always include the last token, so no tail is skipped.
    picks = sorted({round(i * (len(tokens) - 1) / (parity_count - 1))
                    for i in range(parity_count)})
    sample = [{"text": tokens[i][0].decode("utf-8"), "id": tokens[i][1]} for i in picks]
    # Strings that must NOT be found, so the not-found path is exercised too.
    # They have to survive a C string: a leading NUL would make every one of
    # them the empty string and the check would prove nothing.
    absent = ["zzz-absent-token-%d-not-in-any-bpe-vocabulary" % n for n in range(50)]
    assert not ({a.encode("utf-8") for a in absent} & {text for text, _ in tokens})
    parity_out.write_text(json.dumps({"tokens": sample, "absent": absent},
                                     ensure_ascii=False))
    return dict(path=str(out), bytes=out.stat().st_size, tokens=len(tokens),
                merges=len(pairs), token_blob=len(token_blob), merge_blob=len(merge_blob),
                parity_samples=len(sample), absent_samples=len(absent),
                last_token_sampled=picks[-1] == len(tokens) - 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tokenizer-json", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--parity-out", type=Path, required=True)
    parser.add_argument("--parity-count", type=int, default=2000)
    arguments = parser.parse_args()
    print(json.dumps(build(arguments.tokenizer_json, arguments.out,
                           arguments.parity_out, arguments.parity_count), indent=1))
