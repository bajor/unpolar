"""Summarize decision-runtime spike evidence into tables.

Reads the JSONL files a run produced and prints, per run: the footprint at each
step, the buffer sizes llama.cpp logged, the decode outcome, and latency. With
--compare it also reports the largest probability difference between runs of the
same fixtures, which is what the state-reuse rows need.
"""

import argparse
import json
import re
import statistics
from pathlib import Path

STEPS = ("start", "backend-ready", "model-loaded", "context-created", "end")
BUFFER_PATTERNS = (
    ("model", re.compile(r"model buffer size\s*=\s*([\d.]+) MiB")),
    ("output", re.compile(r"output buffer size\s*=\s*([\d.]+) MiB")),
    ("recurrent", re.compile(r"RS buffer size\s*=\s*([\d.]+) MiB")),
    ("kv", re.compile(r"KV self size\s*=\s*([\d.]+) MiB")),
    ("compute_cpu", re.compile(r"CPU compute buffer size\s*=\s*([\d.]+) MiB")),
    ("compute_gpu", re.compile(r"MTL\d+ compute buffer size\s*=\s*([\d.]+) MiB")),
)


def load(path: Path):
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def summarize(path: Path) -> dict:
    rows = load(path)
    if not rows:
        return {}
    start = next((r for r in rows if r["event"] == "start"), {})
    result = dict(file=path.name, case=start.get("case"), settings={
        key: start.get(key) for key in
        ("n_ctx", "n_batch", "n_ubatch", "n_seq_max", "n_outputs_max", "n_outputs_max_per_seq",
         "n_rs_seq", "threads", "load_mode", "lazy", "vocab_only", "kv_unified", "reuse", "repeats")
    })
    result["steps"] = {}
    for event in STEPS:
        row = next((r for r in rows if r["event"] == event), None)
        if row:
            result["steps"][event] = row["phys_footprint"]
    loaded = next((r for r in rows if r["event"] == "model-loaded"), None)
    if loaded:
        result["load_ms"] = loaded.get("load_ms")
        result["n_vocab"] = loaded.get("n_vocab")
        result["model_size"] = loaded.get("model_size")
    context = next((r for r in rows if r["event"] == "context-created"), None)
    if context:
        result["context_ms"] = context.get("context_ms")
    result["peak"] = max((r.get("ledger_phys_footprint_peak", 0) for r in rows), default=0)
    result["footprint_max"] = max((r.get("phys_footprint", 0) for r in rows), default=0)

    buffers = {}
    for row in rows:
        if row["event"] != "llama-log":
            continue
        for name, pattern in BUFFER_PATTERNS:
            found = pattern.search(row.get("text", ""))
            if found:
                buffers[name] = max(buffers.get(name, 0.0), float(found.group(1)))
    result["buffers_mib"] = buffers

    decoded = [r for r in rows if r["event"] == "decoded"]
    result["decoded"] = len(decoded)
    result["failures"] = [r for r in rows
                          if r["event"].endswith("-failed") or r["event"] == "decode-failed"]
    if decoded:
        key = "prefill_ms" if "prefill_ms" in decoded[0] else "question_ms"
        times = [r[key] for r in decoded if key in r]
        if times:
            result["latency_ms"] = dict(
                n=len(times), p50=statistics.median(times),
                p95=sorted(times)[max(0, int(len(times) * 0.95) - 1)],
                total=sum(times), mean=statistics.fmean(times))
        result["tokens_total"] = sum(r.get("n_tokens", 0) for r in decoded)
        result["finite_all"] = all(r.get("finite") for r in decoded)
    prefixes = [r for r in rows if r["event"] == "prefix-decoded"]
    if prefixes:
        result["prefix_ms"] = statistics.fmean(r["prefix_ms"] for r in prefixes)
        result["prefix_tokens"] = prefixes[0]["n_tokens"]
    items = [r for r in rows if r["event"] == "item-complete"]
    if items:
        result["item_ms"] = dict(n=len(items), p50=statistics.median(r["item_ms"] for r in items),
                                 values=[round(r["item_ms"], 1) for r in items])
    truncated = [r for r in rows if r["event"] == "truncated"]
    if truncated:
        result["truncate_removed"] = sum(1 for r in truncated if r["removed"])
        result["truncate_total"] = len(truncated)
    saved = next((r for r in rows if r["event"] == "state-saved"), None)
    if saved:
        result["state_bytes"] = saved.get("size")
    checks = [r for r in rows if r["event"] == "tokenizer-check"]
    if checks:
        result["tokenizer_match"] = f"{sum(1 for r in checks if r['match'])}/{len(checks)}"
    codes = [r for r in rows if r["event"] == "code-check"]
    if codes:
        result["codes_single"] = f"{sum(r['single_token'] for r in codes)}/{sum(r['codes'] for r in codes)}"
        result["codes_agree"] = sum(r["agree_with_reference"] for r in codes)
    result["probabilities"] = {
        (r["item"], r["filter"], r["repeat"]): r["p"] for r in rows if r["event"] == "probabilities"
    }
    return result


def megabytes(value) -> str:
    return "-" if value in (None, 0) else f"{value / 1e6:8.2f}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+")
    parser.add_argument("--compare", action="store_true",
                        help="report the largest probability difference against the first file")
    arguments = parser.parse_args()
    summaries = [summarize(Path(path)) for path in arguments.files]
    summaries = [s for s in summaries if s]

    header = (f"{'case':34s} {'ub':>5s} {'nom':>4s} {'seq':>3s} {'rs':>3s} "
              f"{'loaded':>9s} {'context':>9s} {'peak':>9s} {'cmpCPU':>8s} {'cmpGPU':>7s} "
              f"{'RS':>7s} {'out':>6s} {'dec':>4s} {'p50ms':>8s}")
    print(header)
    print("-" * len(header))
    for s in summaries:
        settings = s["settings"]
        buffers = s.get("buffers_mib", {})
        latency = s.get("latency_ms", {})
        print(f"{str(s['case'])[:34]:34s} {settings.get('n_ubatch', '-'):>5} "
              f"{settings.get('n_outputs_max', '-'):>4} {settings.get('n_seq_max', '-'):>3} "
              f"{settings.get('n_rs_seq', '-'):>3} "
              f"{megabytes(s['steps'].get('model-loaded')):>9} "
              f"{megabytes(s['steps'].get('context-created')):>9} "
              f"{megabytes(s.get('peak')):>9} "
              f"{buffers.get('compute_cpu', 0):8.1f} {buffers.get('compute_gpu', 0):7.1f} "
              f"{buffers.get('recurrent', 0):7.1f} {buffers.get('output', 0):6.2f} "
              f"{s.get('decoded', 0):>4} "
              f"{latency.get('p50', 0):8.1f}")
    print()
    for s in summaries:
        extra = []
        if s.get("load_ms"):
            extra.append(f"load {s['load_ms']:.0f} ms")
        if s.get("context_ms"):
            extra.append(f"context {s['context_ms']:.0f} ms")
        if s.get("prefix_ms"):
            extra.append(f"state prefill {s['prefix_ms']:.1f} ms ({s.get('prefix_tokens')} tok)")
        if s.get("item_ms"):
            extra.append(f"item p50 {s['item_ms']['p50']:.0f} ms")
        if s.get("state_bytes"):
            extra.append(f"saved state {s['state_bytes'] / 1e6:.2f} MB")
        if s.get("truncate_total"):
            extra.append(f"rollback {s['truncate_removed']}/{s['truncate_total']}")
        if s.get("tokenizer_match"):
            extra.append(f"tokenizer {s['tokenizer_match']}")
        if s.get("codes_single"):
            extra.append(f"codes single {s['codes_single']} agree {s['codes_agree']}")
        if s.get("finite_all") is not None:
            extra.append("finite" if s["finite_all"] else "NON-FINITE")
        if s.get("failures"):
            kinds = sorted({f["event"] for f in s["failures"]})
            extra.append(f"FAILURES {len(s['failures'])} {kinds}")
        print(f"{str(s['case'])[:34]:34s} " + "; ".join(extra))

    if arguments.compare and len(summaries) > 1:
        print("\nlargest probability difference against", summaries[0]["case"])
        reference = summaries[0]["probabilities"]
        for s in summaries[1:]:
            worst, where = 0.0, None
            for key, values in s["probabilities"].items():
                base = reference.get((key[0], key[1], 0)) or reference.get(key)
                if base is None or len(base) != len(values):
                    continue
                difference = max(abs(a - b) for a, b in zip(base, values))
                if difference > worst:
                    worst, where = difference, key
            print(f"  {str(s['case'])[:34]:34s} max |dp| = {worst:.3e} at {where}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
