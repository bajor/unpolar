"""Build pico-t: basal-omni-pico with a trimmed vocabulary, no training.

Implements the corpus-free trim rule of the architecture
(docs/08-ml-architecture.md section 8.10, research 2026-11-20 section 4.4 C):

  keep every byte token, every control and user-defined token, the 255
  format-2 option codes, and every token whose text uses only Latin letters
  (Polish diacritics included), digits, punctuation, whitespace or emoji and
  whose BPE merge rank is at most a cut-off; then close the set under the
  merges of every kept token, so a text that tokenized with kept merges
  tokenizes exactly as before.

The rows of the tied Q8_0 `token_embd.weight` are sliced for the kept tokens.
A Q8_0 row of 1,024 values is 32 blocks of 34 bytes, so a whole row is 1,088
bytes and row slicing is byte-exact: no requantization, no training.

Writes the trimmed GGUF, the matching Hugging Face tokenizer (one tokenizer per
model tuple), and a derivation record.
"""

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
from gguf import GGUFReader, GGUFWriter, GGUFValueType
from gguf.constants import GGMLQuantizationType

RULE_VERSION = "latin-merge-rank-closed-v1"

# basal's 255 format-2 option codes (basal/prompt.py CODES at v2.8.1).
CODES = tuple((
    "A B C D E F G H I J K L M N O P Q R S T U V W X Y Z "
    "AA AB AC AD AF AK AL AM AP AR AW BA BC BI BO BP CA CC CD CE CH CI CO CS CT CY DA DF DP DR EA EC ED EF EL EM EN EO "
    "ER ES ET FA FC FI FP FR GA GB GC GI GP HD HL HO HP IA IB IC ID IE IG II IL IM IO IP IR IV IZ KE KS LA LC LE LI MA "
    "MC MI MO MP MS NE NF NG NI NP NS NY OB OC OG OL OM OO OP OS OT PA PC PG PI PK PL PP PR PS PU RA RD RE RL RO RP RR "
    "SA SC SD SE SI SK SL SM SP SS ST SW TA TC TE TM TP TR TS TV TX TY UB UD UE UK UL UM UN UR UT VI WA WD WI WO WW XX "
    "ZE aa ab ac ad ae af ag ak al am an ar as at au ba bb be bi bl bo br bs bu by ca ce ch ci ck co cs ct cu cy cz da "
    "dd de di dl do dr ds dt du dy dz ea ec ed ee ej ek el em en ep er es et ew ex ez fa fe ff fi fl fo fr ft fu fy ga "
    "ge").split())

EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍\U0001F1E6-\U0001F1FF]")


def bytes_to_unicode() -> dict[int, str]:
    """GPT-2's byte-to-unicode map, the alphabet pico's token texts are written in."""
    printable = list(range(ord("!"), ord("~") + 1)) + list(range(ord("\xa1"), ord("\xac") + 1)) \
        + list(range(ord("\xae"), ord("\xff") + 1))
    mapped = printable[:]
    shift = 0
    for code in range(256):
        if code not in printable:
            printable.append(code)
            mapped.append(256 + shift)
            shift += 1
    return dict(zip(printable, (chr(value) for value in mapped)))


BYTE_ENCODER = bytes_to_unicode()
BYTE_DECODER = {character: code for code, character in BYTE_ENCODER.items()}


def decode_token(text: str) -> bytes | None:
    """The bytes a byte-level token text stands for, or None if it is not one."""
    try:
        return bytes(BYTE_DECODER[character] for character in text)
    except KeyError:
        return None


def kept_by_script(text: str) -> bool:
    """True when the token's own text uses only the scripts the rule allows."""
    raw = decode_token(text)
    if raw is None:
        return False
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError:
        return False  # a fragment of a multi-byte character; only byte tokens keep those
    if not decoded:
        return False
    for character in decoded:
        if character.isspace() or character.isdigit():
            continue
        if EMOJI.match(character):
            continue
        category = unicodedata.category(character)
        if category.startswith("P") or category.startswith("S"):
            continue
        if category.startswith("L"):
            name = unicodedata.name(character, "")
            if not name.startswith("LATIN"):
                return False
            continue
        if category.startswith("M"):
            continue
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--out-gguf", required=True)
    parser.add_argument("--out-tokenizer", required=True, help="directory for the trimmed tokenizer")
    parser.add_argument("--reference-tokenizer", required=True, help="pico's tokenizer.json")
    parser.add_argument("--target-tokens", type=int, default=40000)
    arguments = parser.parse_args()

    reader = GGUFReader(arguments.source)
    tokens_field = reader.fields["tokenizer.ggml.tokens"]
    types_field = reader.fields["tokenizer.ggml.token_type"]
    merges_field = reader.fields["tokenizer.ggml.merges"]

    def string_at(field, index: int) -> str:
        return bytes(field.parts[field.data[index]]).decode("utf-8", "replace")

    tokens = [string_at(tokens_field, index) for index in range(len(tokens_field.data))]
    types = [int(types_field.parts[types_field.data[index]][0]) for index in range(len(types_field.data))]
    merges = [string_at(merges_field, index) for index in range(len(merges_field.data))]
    print(f"source: {len(tokens)} tokens, {len(merges)} merges")

    index_of = {text: index for index, text in enumerate(tokens)}
    # rank of the token each merge produces; the first merge that makes it wins
    produced_rank: dict[str, int] = {}
    merge_parts: dict[str, tuple[str, str]] = {}
    for rank, merge in enumerate(merges):
        left, _, right = merge.partition(" ")
        joined = left + right
        if joined not in produced_rank:
            produced_rank[joined] = rank
            merge_parts[joined] = (left, right)

    byte_tokens = {text for text in tokens if len(text) == 1 and text in BYTE_DECODER}
    special = {tokens[index] for index, kind in enumerate(types) if kind in (3, 4)}
    codes = set()
    for code in CODES:
        encoded = "".join(BYTE_ENCODER[byte] for byte in code.encode("utf-8"))
        if encoded in index_of:
            codes.add(encoded)
    print(f"byte tokens {len(byte_tokens)}, control/user-defined {len(special)}, "
          f"codes present {len(codes)}/{len(CODES)}")

    script_ok = [text for text in tokens if kept_by_script(text)]
    print(f"tokens passing the script rule: {len(script_ok)}")

    always = byte_tokens | special | codes

    def build(cutoff: int) -> set[str]:
        kept = set(always)
        for text in script_ok:
            rank = produced_rank.get(text)
            if rank is None or rank <= cutoff:
                kept.add(text)
        # close under merges: a kept token's parts and their parts must stay
        stack = list(kept)
        while stack:
            text = stack.pop()
            parts = merge_parts.get(text)
            if parts is None:
                continue
            for part in parts:
                if part not in kept and part in index_of:
                    kept.add(part)
                    stack.append(part)
        return kept

    low, high = 0, len(merges)
    while low < high:
        middle = (low + high) // 2
        if len(build(middle)) < arguments.target_tokens:
            low = middle + 1
        else:
            high = middle
    cutoff = low
    kept = build(cutoff)
    print(f"cut-off merge rank {cutoff} -> {len(kept)} kept tokens")

    kept_ids = sorted(index_of[text] for text in kept)
    new_tokens = [tokens[old] for old in kept_ids]
    new_types = [types[old] for old in kept_ids]
    new_index = {text: index for index, text in enumerate(new_tokens)}
    new_merges = [merge for merge in merges
                  if (lambda pair: pair[0] in new_index and pair[2] in new_index
                      and (pair[0] + pair[2]) in new_index)(merge.partition(" "))]
    print(f"kept merges {len(new_merges)} of {len(merges)}")

    embedding = next(tensor for tensor in reader.tensors if tensor.name == "token_embd.weight")
    if embedding.tensor_type != GGMLQuantizationType.Q8_0:
        raise SystemExit(f"token_embd.weight is {embedding.tensor_type}, expected Q8_0")
    row_length = int(embedding.shape[0])
    rows = int(embedding.shape[1])
    row_bytes = (row_length // 32) * 34
    raw = embedding.data.reshape(rows, row_bytes)
    sliced = np.ascontiguousarray(raw[kept_ids, :])
    print(f"token_embd: {rows} x {row_bytes} B -> {len(kept_ids)} x {row_bytes} B "
          f"({raw.nbytes / 1e6:.1f} MB -> {sliced.nbytes / 1e6:.1f} MB)")

    writer = GGUFWriter(arguments.out_gguf, arch=reader.fields["general.architecture"].contents())
    replaced = {"tokenizer.ggml.tokens", "tokenizer.ggml.token_type", "tokenizer.ggml.merges",
                "tokenizer.ggml.scores", "GGUF.version", "GGUF.tensor_count", "GGUF.kv_count",
                "general.architecture"}
    remapped = {"tokenizer.ggml.eos_token_id", "tokenizer.ggml.padding_token_id",
                "tokenizer.ggml.bos_token_id", "tokenizer.ggml.unknown_token_id",
                "tokenizer.ggml.separator_token_id"}
    for key, field in reader.fields.items():
        if key in replaced:
            continue
        value_type = field.types[0]
        if key in remapped:
            old = int(field.contents())
            if old >= len(tokens) or tokens[old] not in new_index:
                print(f"  {key}: token {old} was dropped, leaving it out")
                continue
            writer.add_key_value(key, new_index[tokens[old]], value_type)
            print(f"  {key}: {old} -> {new_index[tokens[old]]}")
            continue
        if value_type == GGUFValueType.ARRAY:
            writer.add_key_value(key, field.contents(), GGUFValueType.ARRAY, field.types[1])
        else:
            writer.add_key_value(key, field.contents(), value_type)
    writer.add_key_value("general.name", "basal-omni-pico-t", GGUFValueType.STRING)
    writer.add_token_list(new_tokens)
    writer.add_token_types(new_types)
    writer.add_token_merges(new_merges)

    # The reader's numpy shape is what the writer wants: the byte shape
    # (rows x bytes per row) for a quantized tensor, the element shape for F32.
    for tensor in reader.tensors:
        if tensor.name == "token_embd.weight":
            writer.add_tensor("token_embd.weight", sliced, raw_dtype=GGMLQuantizationType.Q8_0)
        else:
            writer.add_tensor(tensor.name, tensor.data, raw_dtype=tensor.tensor_type)
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    print(f"wrote {arguments.out_gguf}")

    # The matching Hugging Face tokenizer: one tokenizer per model tuple.
    reference = json.loads(Path(arguments.reference_tokenizer).read_text(encoding="utf-8"))
    model = reference["model"]
    model["vocab"] = {text: index for index, text in enumerate(new_tokens)}
    first_merge = model["merges"][0] if model["merges"] else ""
    if isinstance(first_merge, list):
        model["merges"] = [merge.split(" ", 1) for merge in new_merges]
    else:
        model["merges"] = list(new_merges)
    reference["added_tokens"] = [entry for entry in reference.get("added_tokens", [])
                                 if entry["content"] in {t for t in new_tokens}]
    for entry in reference["added_tokens"]:
        encoded = "".join(BYTE_ENCODER[byte] for byte in entry["content"].encode("utf-8"))
        entry["id"] = new_index.get(entry["content"], new_index.get(encoded, entry["id"]))
    out_dir = Path(arguments.out_tokenizer)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "tokenizer.json").write_text(json.dumps(reference, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out_dir / 'tokenizer.json'}")

    digest = hashlib.sha256(Path(arguments.out_gguf).read_bytes()).hexdigest()
    source_digest = hashlib.sha256(Path(arguments.source).read_bytes()).hexdigest()
    record = dict(
        derived_from="basal-omni-pico-Q8_0.gguf", teacher_sha256=source_digest,
        recipe="vocabulary trim, no training", trim_rule_version=RULE_VERSION,
        cutoff_merge_rank=cutoff, kept_tokens=len(kept_ids), source_tokens=len(tokens),
        kept_merges=len(new_merges), source_merges=len(merges),
        byte_tokens=len(byte_tokens), control_tokens=len(special), codes_kept=len(codes),
        token_embd_bytes_before=int(raw.nbytes), token_embd_bytes_after=int(sliced.nbytes),
        artifact_sha256=digest, artifact_bytes=Path(arguments.out_gguf).stat().st_size,
        tokenizer_sha256=hashlib.sha256((out_dir / "tokenizer.json").read_bytes()).hexdigest(),
    )
    record_path = Path(arguments.out_gguf).with_suffix(".derivation.json")
    record_path.write_text(json.dumps(record, indent=1), encoding="utf-8")
    print(json.dumps(record, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
