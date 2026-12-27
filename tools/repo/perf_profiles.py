"""Call-path profile sanitizer and PERF-09 CLI parser/command wiring (P09, 026a)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from .device_lab import FloorDevice
from .git_ops import normalize_rel_path
from .perf_history import (
    PROFILES_DIR_REL,
    RECORD_IDENTIFIER_PATTERNS,
    find_profile_violations,
)

# Matches `sample(1)` indented call-tree lines preserving leading prefix for stack depth reconstruction.
SAMPLE_TREE_LINE_RE = re.compile(
    r"^(?P<prefix>[\s|+!:]*)(?P<count>\d+)\s+(?P<symbol>.+?)(?:\s+\(in\s+(?P<binary>[^)]+)\))?"
    r"(?:\s+\+\s+\d+)?(?:\s+\[0x[0-9a-fA-F]+\])?(?:\s+\S+\.\w+:\d+)?\s*$"
)
HEX_ADDR_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
PATH_FRAGMENT_RE = re.compile(
    r"(?:/Users/|/home/|/Applications/|/System/|/Library/|/Volumes/|/private/|/var/|/tmp/|/opt/|~/)[^\s)\]'\"`]+"
)
SOURCE_LOC_RE = re.compile(r"\b[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*\.(?:swift|mm|m|cpp|cc|c|h|py|ts)(?::\d+)?\b")


def _strip_sensitive_tokens(text: str) -> str:
    cleaned = PATH_FRAGMENT_RE.sub("", text)
    cleaned = SOURCE_LOC_RE.sub("", cleaned)
    for _, pattern in RECORD_IDENTIFIER_PATTERNS:
        cleaned = pattern.sub("", cleaned)
    cleaned = HEX_ADDR_RE.sub("", cleaned)
    return " ".join(cleaned.split()).strip()


def sanitize_profile_text(raw_text: str, *, max_paths: int = 20) -> str:
    """Convert raw sample/xctrace call-tree text into sanitized heaviest leaf call-path lines."""
    stack: list[tuple[int, int, str, str]] = []
    leaf_paths: list[tuple[int, str, str]] = []

    def _flush_leaf(node: tuple[int, int, str, str], chain: list[tuple[int, int, str, str]]) -> None:
        _, weight, _, _ = node
        symbols = " -> ".join(item[2] for item in chain)
        binaries = ", ".join(dict.fromkeys(item[3] for item in chain))
        leaf_paths.append((weight, symbols, binaries))

    has_child: list[bool] = []
    for raw_line in raw_text.splitlines():
        match = SAMPLE_TREE_LINE_RE.match(raw_line)
        if not match:
            continue
        depth = len(match.group("prefix") or "")
        weight = int(match.group("count"))
        symbol = _strip_sensitive_tokens(match.group("symbol") or "")
        binary = _strip_sensitive_tokens(match.group("binary") or "unknown") or "unknown"
        if not symbol or weight <= 0:
            continue
        while stack and stack[-1][0] >= depth:
            popped = stack.pop()
            popped_had_child = has_child.pop()
            if not popped_had_child:
                _flush_leaf(popped, [*stack, popped])
        if has_child:
            has_child[-1] = True
        stack.append((depth, weight, symbol, binary))
        has_child.append(False)

    while stack:
        popped = stack.pop()
        popped_had_child = has_child.pop()
        if not popped_had_child:
            _flush_leaf(popped, [*stack, popped])

    leaf_paths.sort(key=lambda item: (-item[0], item[2], item[1]))
    deduped: list[str] = []
    seen: set[tuple[str, str]] = set()
    for weight, path_symbols, binaries in leaf_paths:
        key = (path_symbols, binaries)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(f"weight={weight} | {path_symbols} | {binaries}")
        if len(deduped) >= max_paths:
            break
    return ("\n".join(deduped) + "\n") if deduped else ""


def write_sanitized_profile(
    root: Path,
    *,
    input_path: Path,
    output_path: Path,
    max_paths: int = 20,
) -> tuple[Path | None, list[str]]:
    """Sanitize a raw profile export and write clean call paths under performance/profiles/."""
    if not input_path.is_file():
        return None, [f"PERF-09: raw profile input '{input_path}' does not exist"]
    norm_out = (
        normalize_rel_path(output_path.resolve().relative_to(root.resolve()).as_posix())
        if output_path.resolve().is_relative_to(root.resolve())
        else ""
    )
    if not norm_out.startswith(f"{PROFILES_DIR_REL.as_posix()}/"):
        return None, [f"PERF-09: sanitized profile output must live under '{PROFILES_DIR_REL.as_posix()}/'"]
    sanitized = sanitize_profile_text(input_path.read_text(encoding="utf-8", errors="replace"), max_paths=max_paths)
    if not sanitized.strip():
        return None, [f"PERF-09: no call paths parsed from '{input_path}'"]
    violations = find_profile_violations(sanitized)
    if violations:
        return None, [f"PERF-09: sanitized profile still contains forbidden content: {', '.join(violations)}"]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(sanitized, encoding="utf-8")
    return output_path, []


def _resolve_opt(root: Path, raw: Path | None) -> Path | None:
    if raw is None:
        return None
    return raw if raw.is_absolute() else (root / raw)


def configure_check_r1_performance_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-r1-performance`."""
    parser.add_argument("--records", type=Path, default=None, help="Candidate record file or directory")
    parser.add_argument("--device", default=None, help="Optional floor device class (floor-mobile/floor-mac)")
    parser.add_argument("--payload", type=Path, default=None, help="Optional sealed release payload path")
    parser.add_argument("--require-records", action="store_true", help="Fail when no candidate records supplied")
    parser.add_argument("--live-ci", action="store_true", help="Live CI mode against newest main baseline")
    parser.add_argument("--check-committed-history", action="store_true", help="Committed history mode")
    parser.add_argument("--pre-push", action="store_true", help="Local pre-push PERF-09 scope gate (ADR-0092)")
    parser.add_argument(
        "--enforce-regressions", action="store_true", help="Fail when any metric exceeds max_regression_pct"
    )
    parser.add_argument(
        "--require-exploratory", action="store_true", help="Fail when candidate record omits exploratory_check"
    )
    parser.add_argument("--ref", default=None, help="Optional git branch or tag ref override for --pre-push")
    parser.add_argument("--base", default=None, help="Base git ref for scope and append-only checks")
    parser.add_argument("--head", default="HEAD", help="Head git ref for committed history checks")
    parser.add_argument("--no-worktree", action="store_true", help="Evaluate strictly committed tree at --head")


def configure_perf_run_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo perf-run`."""
    parser.add_argument("--device", choices=[d.value for d in FloorDevice], required=True)
    parser.add_argument(
        "--workload",
        default="launch_idle",
        help="Delivered workload ID (launch_idle or inert_extension_bridge)",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=None, help="Output directory (default: performance/measurements)"
    )
    parser.add_argument("--team-id", default=None, help="Optional local Apple Development Team ID override")
    parser.add_argument(
        "--doctor", action="store_true", help="Check physical device and tool readiness without running tests"
    )
    parser.add_argument(
        "--devicectl-json",
        type=Path,
        default=None,
        help="Optional devicectl JSON fixture path for doctor tests",
    )
    parser.add_argument(
        "--write-blocked-record",
        action="store_true",
        help="Write an explicit outcome='blocked' record (never zero-cost values) when blocked",
    )
    parser.add_argument(
        "--cause-commit", default=None, help="Attributed commit SHA (or 'unknown') for past-threshold delta"
    )
    parser.add_argument(
        "--cause-evidence", default=None, help="How the cause was shown (or what was tried when unknown)"
    )
    parser.add_argument("--cause-summary", default=None, help="Concise explanation of the regression or improvement")
    parser.add_argument(
        "--cause-profile", default=None, help="Optional sanitized profile path under performance/profiles/"
    )


def configure_perf_sanitize_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo perf-sanitize-profile`."""
    parser.add_argument("--input", type=Path, required=True, help="Raw sample/xctrace profile text file")
    parser.add_argument("--output", type=Path, required=True, help="Destination text file under performance/profiles/")
    parser.add_argument("--max-paths", type=int, default=20, help="Maximum call paths to retain (default: 20)")


def run_check_r1_performance_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-r1-performance`."""
    from .r1_performance import check_pre_push_performance, check_r1_performance

    if args.pre_push:
        result = check_pre_push_performance(root, base=args.base, head=args.head, ref_name=args.ref)
    else:
        result = check_r1_performance(
            root,
            records_path=_resolve_opt(root, args.records),
            device_class=args.device,
            payload_path=_resolve_opt(root, args.payload),
            require_records=args.require_records,
            live_ci=args.live_ci,
            check_committed_history=args.check_committed_history,
            enforce_regressions=args.enforce_regressions,
            require_exploratory=args.require_exploratory,
            base=args.base,
            head=args.head,
            include_worktree=not args.no_worktree,
        )
    if result.errors:
        for err in result.errors:
            print(err, file=sys.stderr)
        return 1
    if result.summary:
        print(result.summary)
    return 0


def run_perf_run_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo perf-run`."""
    from .perf_runner import run_physical_benchmark

    cause: dict[str, Any] | None = None
    if any((args.cause_commit, args.cause_evidence, args.cause_summary, args.cause_profile)):
        cause = {
            "attributed_commit": (args.cause_commit or "").strip(),
            "evidence": (args.cause_evidence or "").strip(),
            "summary": (args.cause_summary or "").strip(),
            "profile_file": args.cause_profile,
        }
    result = run_physical_benchmark(
        root,
        device=FloorDevice(args.device),
        workload=args.workload,
        output_dir=_resolve_opt(root, args.output_dir),
        team_id=args.team_id,
        doctor_only=args.doctor,
        devicectl_json=_resolve_opt(root, args.devicectl_json),
        cause=cause,
        write_blocked_record=args.write_blocked_record,
    )
    print(result.message, file=sys.stderr if result.exit_code != 0 else sys.stdout)
    return result.exit_code


def run_perf_sanitize_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo perf-sanitize-profile`."""
    out_path = _resolve_opt(root, args.output)
    in_path = _resolve_opt(root, args.input)
    assert out_path is not None and in_path is not None
    written, errors = write_sanitized_profile(
        root,
        input_path=in_path,
        output_path=out_path,
        max_paths=args.max_paths,
    )
    if errors or written is None:
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    print(f"PERF-09: sanitized profile written to {written.relative_to(root).as_posix()}")
    return 0
