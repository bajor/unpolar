"""One line per probe JSONL: the checks of 33.1 rule 6 and the key rows.

The check fields aggregate every `tokenizer-check` and `code-check` row in the
file. An earlier version of this file read keys the probe never emits
(`mismatches`, `equal`) and kept only the last row of each kind, so both
fields were null in every summary and a failing row could not have been seen.
That defect was found in review on 2026-11-27 and the committed summaries were
regenerated from the same raw runs.
"""
import json
import sys
from pathlib import Path

MB = 1_000_000


def tokenizer_rows(events: list[dict]) -> dict:
    """Count `tokenizer-check` rows and the ones that did not match exactly."""
    rows = [e for e in events if e.get("event") == "tokenizer-check"]
    mismatched = [
        e for e in rows
        if not e.get("match")
        or e.get("first_difference") != -1
        or e.get("reference_tokens") != e.get("llama_tokens")
    ]
    return dict(
        rows=len(rows),
        mismatches=len(mismatched),
        first_mismatch=mismatched[0].get("filter") if mismatched else None,
    )


def code_rows(events: list[dict]) -> dict:
    """Count `code-check` rows, option codes, and any code that fails TOK-01."""
    rows = [e for e in events if e.get("event") == "code-check"]
    codes = sum(e.get("codes", 0) for e in rows)
    return dict(
        rows=len(rows),
        codes=codes,
        not_single_token=codes - sum(e.get("single_token", 0) for e in rows),
        disagree_with_reference=codes - sum(e.get("agree_with_reference", 0) for e in rows),
    )


def limit_range(events: list[dict]) -> dict:
    """The smallest and largest headroom the kernel reported during the run.

    The minimum is the number that matters, so it is taken across every
    sample rather than from the first one. macOS reports 0 here, which means
    no limit was reported rather than no headroom, so zeros are excluded and
    an all-zero run returns nulls.
    """
    samples = [e["limit_bytes_remaining"] for e in events
               if e.get("limit_bytes_remaining")]
    return dict(
        limit_bytes_remaining_min=min(samples) if samples else None,
        limit_bytes_remaining_max=max(samples) if samples else None,
        limit_samples=len(samples),
    )


def summarize(path: Path, expected_rows: int | None = None) -> dict:
    events = []
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    by = lambda name: [e for e in events if e.get("event") == name]
    peak = max((e.get("ledger_phys_footprint_peak", 0) for e in events), default=0)
    loaded = by("fixtures-loaded")
    step = {}
    for name in ("start", "backend-ready", "model-loaded", "fixtures-loaded", "tokenized-only",
                 "context-created", "item-complete", "end"):
        rows = by(name)
        if rows:
            step[name] = round(rows[0].get("ledger_phys_footprint_peak", 0) / MB, 2)
    decoded = by("decoded")
    first_decode_peak = round(decoded[0].get("ledger_phys_footprint_peak", 0) / MB, 2) if decoded else None
    items = by("item-complete")
    truncated = len(by("truncated"))
    failures = [e for e in events if "failed" in e.get("event", "")]
    return dict(
        case=events[0].get("case") if events else path.stem,
        rows_loaded=loaded[0].get("count") if loaded else 0,
        rows_expected=expected_rows, decoded=len(decoded),
        peak_mb=round(peak / MB, 2), steps=step, first_decode_peak_mb=first_decode_peak,
        item_ms=[round(i.get("item_ms", 0), 1) for i in items],
        filters=[i.get("filters") for i in items], truncated=truncated,
        failures=[f.get("event") for f in failures],
        **limit_range(events),
        tokenizer_check=tokenizer_rows(events),
        code_check=code_rows(events),
        n_ctx=events[0].get("n_ctx") if events else None,
        n_ubatch=events[0].get("n_ubatch") if events else None,
        pid=events[0].get("pid") if events else None,
    )


def conforms(row: dict) -> list[str]:
    """33.1 rule 6: say why a case may not be read, or return an empty list."""
    problems = []
    if row["rows_expected"] is not None and row["rows_loaded"] != row["rows_expected"]:
        problems.append(f"loaded {row['rows_loaded']} of {row['rows_expected']} rows")
    if row["rows_expected"] is not None and not row["decoded"]:
        problems.append("no decode produced a decision")
    if row["failures"]:
        problems.append(f"failure events: {','.join(row['failures'])}")
    if row["tokenizer_check"]["mismatches"]:
        problems.append(f"{row['tokenizer_check']['mismatches']} tokenizer mismatches")
    if row["code_check"]["not_single_token"] or row["code_check"]["disagree_with_reference"]:
        problems.append("option codes fail TOK-01")
    return problems


if __name__ == "__main__":
    rows = []
    for argument in sys.argv[1:]:
        path = Path(argument)
        expected = None
        name = path.stem
        if "-f" in name and name.split("-f")[1][:1].isdigit():
            expected = int(name.split("-f")[1].split("-")[0])
        rows.append(summarize(path, expected))
    print(f"{'case':30} {'rows':>7} {'dec':>4} {'peak_MB':>8} {'load':>7} {'ctx':>7} {'1st_dec':>8} {'tok':>8} {'codes':>6} {'fail':>5}")
    for row in rows:
        steps = row["steps"]
        tok = row["tokenizer_check"]
        print(f"{row['case'][:30]:30} {str(row['rows_loaded'])+'/'+str(row['rows_expected']):>7} "
              f"{row['decoded']:4} {row['peak_mb']:8} {steps.get('model-loaded','-'):>7} "
              f"{steps.get('context-created','-'):>7} {str(row['first_decode_peak_mb']):>8} "
              f"{str(tok['rows'] - tok['mismatches'])+'/'+str(tok['rows']):>8} "
              f"{row['code_check']['codes']:6} {len(row['failures']):5}")
    bad = [(row["case"], conforms(row)) for row in rows if conforms(row)]
    print(f"\n33.1 rule 6: {len(rows) - len(bad)} of {len(rows)} cases may be read")
    for case, problems in bad:
        print(f"  NOT READABLE {case}: {'; '.join(problems)}")
    Path(sys.argv[1]).parent.joinpath("summary.json").write_text(json.dumps(rows, indent=1))
    sys.exit(1 if bad else 0)
