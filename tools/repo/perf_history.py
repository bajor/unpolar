"""Performance measurement history, baseline matching, identifier/profile hygiene, and P01a record checks (P09)."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeGuard

import yaml

from .device_lab import FloorDevice
from .git_ops import normalize_rel_path, run_git

MEASUREMENTS_DIR_REL = Path("performance/measurements")
PROFILES_DIR_REL = Path("performance/profiles")
EVIDENCE_PREFIXES: tuple[str, ...] = (
    f"{MEASUREMENTS_DIR_REL.as_posix()}/",
    f"{PROFILES_DIR_REL.as_posix()}/",
)
REQUIRED_FLOOR_DEVICE_NAMES: tuple[str, ...] = (
    FloorDevice.FLOOR_MOBILE.value,
    FloorDevice.FLOOR_MAC.value,
)
# ADR-0073 & ADR-0099: R1 PERF-09 and perf-check require one floor-mobile device (iPhone Air first, iPad Air M3 fallback); floor-mac is optional.
R1_REQUIRED_PERF_DEVICES: tuple[str, ...] = (FloorDevice.FLOOR_MOBILE.value,)
PASSING_OUTCOMES: frozenset[str] = frozenset({"pass", "baseline"})
VALID_RECORD_OUTCOMES: frozenset[str] = frozenset({"pass", "fail", "blocked", "baseline", "none"})
DEVICE_CAP_MIB: dict[str, int] = {
    FloorDevice.FLOOR_MOBILE.value: 124,
    FloorDevice.FLOOR_MAC.value: 730,
}

FULL_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
SIMULATOR_MARKER_RE = re.compile(
    r"\b(?:simulator|iphonesimulator|xrsimulator|watchsimulator|appletvsimulator|simulated)\b",
    re.IGNORECASE,
)
PHYSICAL_MOBILE_MODELS: frozenset[str] = frozenset({"iPad15,3", "iPhone18,4"})
PHYSICAL_MAC_MODEL_RE = re.compile(r"^Mac\d+,\d+$")
EXPLORATORY_WORKLOADS: frozenset[str] = frozenset({"inert_extension_bridge"})

RECORD_IDENTIFIER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("home directory path", re.compile(r"(?:/Users/|/home/)[^\s'\"`)]+")),
    (
        "UUID",
        re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"),
    ),
    ("device identifier", re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{16}\b")),
    ("CoreDevice hostname", re.compile(r"\b[A-Za-z0-9_.-]+\.coredevice\.local\b", re.IGNORECASE)),
    ("Apple Team ID", re.compile(r"\b(?:DEVELOPMENT_TEAM|TeamIdentifier)\s*[:=]\s*['\"]?[A-Z0-9]{10}['\"]?")),
)

PROFILE_FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    *RECORD_IDENTIFIER_PATTERNS,
    (
        "file path",
        re.compile(
            r"(?:(?:/Applications/|/System/|/Library/|/Volumes/|/private/|/var/|/tmp/|/opt/|~/)"
            r"[^\s'\"`)]+|\b[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\.[A-Za-z]{1,6}(?::\d+)?\b"
            r"|\b[A-Za-z0-9_.-]+\.(?:swift|mm|m|cpp|cc|c|h|py|ts):\d+\b)"
        ),
    ),
    ("memory address", re.compile(r"\b0x[0-9a-fA-F]{4,}\b")),
)

HIGHER_IS_BETTER_METRICS: frozenset[str] = frozenset(
    {
        "throughput",
        "throughput_tok_s",
        "tokens_per_sec",
        "prefill_tok_s",
        "decode_tok_s",
        "items_per_sec",
        "items_per_min",
    }
)
LOWER_IS_BETTER_METRICS: frozenset[str] = frozenset(
    {
        "app_launch_cold_ms",
        "app_launch_warm_ms",
        "app_idle_memory_mib",
        "inert_extension_load_ms",
        "synthetic_bridge_roundtrip_ms",
        "lifecycle_retained_memory_mib",
        "lifecycle_message_count",
        "item_latency_ms",
        "item_latency_p50_ms",
        "item_latency_p95_ms",
        "batch_latency_ms",
        "batch_latency_p50_ms",
        "batch_latency_p95_ms",
        "model_load_ms",
        "first_load_ms",
        "cold_load_ms",
        "warm_load_ms",
        "prefill_ms",
        "decode_ms",
        "frame_gap_ms",
        "raf_gap_ms",
        "scroll_latency_ms",
        "launch_ms",
        "time_ms",
        "latency_ms",
        "extension_peak_memory_mib",
        "xpc_service_peak_memory_mib",
        "peak_footprint_mb",
        "ledger_phys_footprint_peak_mb",
        "ledger_phys_footprint_peak_bytes",
        "peak_memory_mb",
        "footprint_after_load_mb",
        "wired_pages_mb",
        "memory_mb",
        "rss_mb",
        "cpu_time_ms",
        "cpu_time_per_100_items_ms",
        "cpu_seconds_per_100_items",
        "cpu_ms",
        "energy_mj",
        "energy_mwh",
        "power_mw",
        "battery_drain_pct",
        "session_energy_delta_pct",
        "handler_cold_loads_per_minute",
        "frame_gaps_over_threshold_per_minute",
        "artifact_bytes",
        "bundle_bytes",
        "extension_bytes",
        "file_growth_bytes",
        "cache_bytes",
        "storage_bytes",
        "size_bytes",
        "size_mb",
        "native_messages",
        "dom_queries",
        "decode_calls",
        "prompt_count",
        "reclassifications",
        "work_count",
        "terminations",
        "memorystatus_terminations",
        "relaunches_per_min",
        "handler_relaunches_per_min",
        "trim_divergence",
        "state_reuse_delta",
        "max_prob_delta",
        "max_dp",
        "reference_delta",
        "divergence",
    }
)


@dataclass(frozen=True)
class LoadedRecord:
    """One parsed performance record paired with its repository-relative or file label."""

    rel_path: str
    data: dict[str, Any]


def is_number(val: Any) -> TypeGuard[int | float]:
    """Return True for finite non-boolean numeric scalars."""
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def metric_direction(metric: str) -> str:
    """Return 'lower', 'higher', or 'none' for a metric name."""
    cleaned = metric.strip()
    if cleaned in LOWER_IS_BETTER_METRICS:
        return "lower"
    if cleaned in HIGHER_IS_BETTER_METRICS:
        return "higher"
    return "none"


def find_record_identifiers(text: str) -> list[str]:
    """Return labels of forbidden identifiers (email, home path, UUID, device ID) found in text."""
    hits: list[str] = []
    for label, pattern in RECORD_IDENTIFIER_PATTERNS:
        match = pattern.search(text)
        if match:
            hits.append(f"{label} ({match.group(0)})")
    return hits


def find_profile_violations(text: str) -> list[str]:
    """Return labels of forbidden identifiers, file paths, or addresses found in a profile file."""
    hits: list[str] = []
    for label, pattern in PROFILE_FORBIDDEN_PATTERNS:
        match = pattern.search(text)
        if match:
            hits.append(f"{label} ({match.group(0)})")
    return hits


def _is_evidence_path(rel_path: str) -> bool:
    return normalize_rel_path(rel_path).startswith(EVIDENCE_PREFIXES)


def compute_code_tree_hash(
    root: Path,
    *,
    ref: str = "HEAD",
    include_worktree: bool = False,
) -> tuple[str | None, str | None]:
    """Compute a deterministic SHA-256 hash of repository code excluding evidence directories."""
    proc = run_git(root, ["ls-tree", "-r", "-z", ref], check=False)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        return None, f"PERF-09: failed to read git tree at '{ref}': {err}"

    entries: dict[str, str] = {}
    for raw_entry in proc.stdout.split(b"\x00"):
        if not raw_entry or b"\t" not in raw_entry:
            continue
        meta_raw, path_raw = raw_entry.split(b"\t", 1)
        rel_path = normalize_rel_path(path_raw.decode("utf-8"))
        if _is_evidence_path(rel_path):
            continue
        parts = meta_raw.decode("utf-8", errors="replace").split()
        if len(parts) >= 3:
            entries[rel_path] = f"{parts[0]} {parts[2]}"

    if include_worktree and ref == "HEAD":
        dirty = run_git(root, ["status", "--porcelain", "-uall", "-z"], check=False)
        if dirty.returncode == 0:
            tokens = dirty.stdout.decode("utf-8", errors="replace").split("\0")
            idx = 0
            while idx < len(tokens):
                tok = tokens[idx]
                idx += 1
                if len(tok) < 4:
                    continue
                rel_path = normalize_rel_path(tok[3:])
                if (tok[0] in ("R", "C") or tok[1] in ("R", "C")) and idx < len(tokens):
                    idx += 1
                if _is_evidence_path(rel_path):
                    continue
                target = root / rel_path
                if target.is_file():
                    blob_sha = hashlib.sha256(target.read_bytes()).hexdigest()
                    entries[rel_path] = f"worktree sha256:{blob_sha}"
                elif not target.exists():
                    entries.pop(rel_path, None)

    digest = hashlib.sha256()
    for rel_path in sorted(entries):
        digest.update(f"{rel_path}\0{entries[rel_path]}\n".encode())
    return f"sha256:{digest.hexdigest()}", None


def env_key(record: dict[str, Any]) -> tuple[str, str, str, str]:
    """Return canonical matching tuple (device_class, os_key, tools_key, workload)."""
    dev = str(record.get("device_class") or record.get("device") or "").strip()
    os_ver = record.get("os_version")
    tools = record.get("tool_versions")
    workload = str(record.get("workload") or "").strip()
    os_key = json.dumps(os_ver, sort_keys=True) if isinstance(os_ver, dict) else str(os_ver or "").strip()
    tools_key = json.dumps(tools, sort_keys=True) if isinstance(tools, dict) else str(tools or "").strip()
    return (dev, os_key, tools_key, workload)


def record_sort_key(item: LoadedRecord) -> tuple[str, str]:
    """Chronological ordering key for append-only measurement records."""
    return (str(item.data.get("recorded_at_utc") or ""), item.rel_path)


def select_device_baseline(
    records: list[LoadedRecord],
    *,
    device_class: str,
    os_version: Any,
    tool_versions: Any,
    workload: str,
    exclude_rel_path: str | None = None,
    allowed_rel_paths: frozenset[str] | None = None,
) -> LoadedRecord | None:
    """Return the newest accepted record matching exact (device, OS, tools, workload)."""
    target_key = env_key(
        {
            "device_class": device_class,
            "os_version": os_version,
            "tool_versions": tool_versions,
            "workload": workload,
        }
    )
    matching: list[LoadedRecord] = []
    for item in records:
        if exclude_rel_path and item.rel_path == exclude_rel_path:
            continue
        outcome = str(item.data.get("outcome") or "").strip().lower()
        if outcome not in PASSING_OUTCOMES:
            continue
        if allowed_rel_paths is not None and normalize_rel_path(item.rel_path) not in allowed_rel_paths:
            continue
        if env_key(item.data) == target_key:
            matching.append(item)
    if not matching:
        return None
    matching.sort(key=record_sort_key)
    return matching[-1]


def main_history_record_paths(root: Path) -> frozenset[str] | None:
    """Return committed measurement record paths in origin/main (or main) tree (rebase/squash-merge safe)."""
    for candidate_ref in ("origin/main", "main"):
        verify = run_git(root, ["rev-parse", "--verify", f"{candidate_ref}^{{commit}}"], check=False)
        if verify.returncode != 0:
            continue
        proc = run_git(
            root,
            ["ls-tree", "-r", "--name-only", candidate_ref, "--", MEASUREMENTS_DIR_REL.as_posix()],
            check=False,
        )
        if proc.returncode == 0:
            return frozenset(
                normalize_rel_path(ln.strip()) for ln in proc.stdout.decode("utf-8").splitlines() if ln.strip()
            )
    return None


def parse_record_file(path: Path, root: Path) -> tuple[list[LoadedRecord], list[str]]:
    """Parse one JSON or YAML record file into LoadedRecord entries."""
    resolved_path = path.resolve()
    resolved_root = root.resolve()
    rel_label = (
        resolved_path.relative_to(resolved_root).as_posix()
        if resolved_path.is_relative_to(resolved_root)
        else path.name
    )
    try:
        raw_text = path.read_text(encoding="utf-8")
        loaded: Any = json.loads(raw_text) if path.suffix.lower() == ".json" else yaml.safe_load(raw_text)
    except (OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
        return [], [f"PERF-09: failed to parse record file '{rel_label}': {exc}"]
    if isinstance(loaded, list):
        items = loaded
    elif isinstance(loaded, dict) and isinstance(loaded.get("records"), list):
        items = loaded["records"]
    elif isinstance(loaded, dict):
        items = [loaded]
    else:
        return [], [f"PERF-09: record file '{rel_label}' must contain a record object or list"]

    records: list[LoadedRecord] = []
    errors: list[str] = []
    for idx, item in enumerate(items):
        if isinstance(item, dict):
            records.append(LoadedRecord(rel_path=rel_label, data=item))
        else:
            errors.append(f"PERF-09: '{rel_label}' record[{idx}] must be an object")
    return records, errors


def load_measurement_records(records_path: Path, root: Path) -> tuple[list[LoadedRecord], list[str]]:
    """Load JSON/YAML performance record files from a file or directory."""
    if not records_path.exists():
        return [], [f"PERF-09: candidate records path '{records_path}' does not exist"]
    files = (
        [records_path]
        if records_path.is_file()
        else sorted(
            p for p in records_path.rglob("*") if p.is_file() and p.suffix.lower() in (".json", ".yaml", ".yml")
        )
    )
    records: list[LoadedRecord] = []
    errors: list[str] = []
    for file_path in files:
        parsed, file_errs = parse_record_file(file_path, root)
        records.extend(parsed)
        errors.extend(file_errs)
    return records, errors


def lookup_metric_budget(budgets: dict[str, Any], device_class: str, metric: str) -> dict[str, Any] | None:
    """Resolve metric budget entry from budgets.<device> or any bootstrap_tolerances.<workload>."""
    budgets_map = budgets.get("budgets")
    if isinstance(budgets_map, dict):
        dev_map = budgets_map.get(device_class)
        if isinstance(dev_map, dict) and isinstance(dev_map.get(metric), dict):
            return dev_map[metric]
    bt = budgets.get("bootstrap_tolerances")
    if isinstance(bt, dict):
        for wl_map in bt.values():
            if isinstance(wl_map, dict) and isinstance(wl_map.get(metric), dict):
                return wl_map[metric]
    return None


def is_metric_regression(metric: str, delta_pct: float, threshold_pct: float) -> bool:
    """Return True when delta_pct represents a regression past threshold_pct for metric's polarity."""
    direction = metric_direction(metric)
    return delta_pct < -threshold_pct if direction == "higher" else delta_pct > threshold_pct


def check_metric_against_budget(
    *,
    label: str,
    metric: str,
    value: float,
    baseline_val: Any,
    outcome: str,
    budget_entry: dict[str, Any],
) -> list[str]:
    """Check one measured metric value against absolute max and max_regression_pct."""
    errors: list[str] = []
    max_val = budget_entry.get("max")
    max_reg = budget_entry.get("max_regression_pct")
    max_num: float | None = float(max_val) if is_number(max_val) else None
    reg_num: float | None = float(max_reg) if is_number(max_reg) else None

    if max_num is None and reg_num is None:
        return [f"PERF-09: {label} metric '{metric}' references a null budget (section 29.8)"]
    if max_num is not None and value > max_num:
        errors.append(f"PERF-09: {label} metric '{metric}' value {value} exceeds max {max_num}")
    if outcome == "baseline":
        return errors

    if reg_num is not None:
        if baseline_val is None:
            if max_num is None:
                errors.append(
                    f"PERF-09: {label} metric '{metric}' requires numeric 'baseline_value' to evaluate "
                    "max_regression_pct against a null absolute max"
                )
        elif not is_number(baseline_val) or float(baseline_val) <= 0:
            errors.append(f"PERF-09: {label} metric '{metric}' has invalid baseline_value {baseline_val!r}")
        else:
            delta_pct = ((value - float(baseline_val)) / abs(float(baseline_val))) * 100.0
            if is_metric_regression(metric, delta_pct, reg_num):
                errors.append(
                    f"PERF-09: {label} metric '{metric}' computed regression {delta_pct:+.2f}% "
                    f"exceeds max_regression_pct {reg_num}%"
                )
    return errors


def collect_informational_regressions(
    item: LoadedRecord,
    budgets: dict[str, Any],
) -> list[str]:
    """Return informational notices for R1 metric regressions past max_regression_pct (ADR-0073)."""
    notices: list[str] = []
    device_class = str(item.data.get("device_class") or "").strip()
    values = item.data.get("values")
    if not isinstance(values, list):
        return notices
    for val_entry in values:
        if not isinstance(val_entry, dict):
            continue
        metric = str(val_entry.get("metric") or "").strip()
        val_raw = val_entry.get("value")
        base_raw = val_entry.get("baseline_value")
        if not metric or not is_number(val_raw) or not is_number(base_raw) or float(base_raw) <= 0:
            continue
        budget_entry = lookup_metric_budget(budgets, device_class, metric)
        if budget_entry is None:
            continue
        max_reg = budget_entry.get("max_regression_pct")
        if not is_number(max_reg):
            continue
        reg_num = float(max_reg)
        delta_pct = ((float(val_raw) - float(base_raw)) / abs(float(base_raw))) * 100.0
        if is_metric_regression(metric, delta_pct, reg_num):
            notices.append(
                f"PERF-09 INFO [R1 informational, ADR-0073]: '{item.rel_path}' ({device_class}) "
                f"metric '{metric}' regression {delta_pct:+.2f}% exceeds max_regression_pct {reg_num}% "
                "(non-blocking in R1; merge-blocking deferred to R2 PERF-R2-01)"
            )
    return notices


def _validate_cause_field(cause: Any, rel_path: str, metric: str, root: Path) -> list[str]:
    if cause is None:
        return [f"PERF-09: '{rel_path}' metric '{metric}' is past threshold_pct but missing required field 'cause'"]
    if isinstance(cause, str):
        cleaned = cause.strip()
        if not cleaned:
            return [f"PERF-09: '{rel_path}' metric '{metric}' has empty required field 'cause'"]
        if cleaned.lower() in ("unknown", "unknown:", "unknown -"):
            return [
                f"PERF-09: '{rel_path}' metric '{metric}' field 'cause' is 'unknown' without explaining what was tried"
            ]
        has_sha_or_unknown = bool(re.search(r"\b[0-9a-f]{7,40}\b", cleaned)) or "unknown" in cleaned.lower()
        if not has_sha_or_unknown or len(cleaned) < 20:
            msg = (
                f"PERF-09: '{rel_path}' metric '{metric}' string 'cause' must cite a commit SHA or 'unknown' "
                "and explain how it was shown or what was tried"
            )
            return [msg]
        return []
    if not isinstance(cause, dict):
        return [f"PERF-09: '{rel_path}' metric '{metric}' field 'cause' must be a string or object"]

    attributed = str(cause.get("attributed_commit") or cause.get("commit") or "").strip()
    evidence = str(
        cause.get("evidence") or cause.get("how_shown") or cause.get("tried") or cause.get("what_was_tried") or ""
    ).strip()
    errors: list[str] = []
    if not attributed:
        errors.append(f"PERF-09: '{rel_path}' field 'cause' is missing 'attributed_commit' (or 'unknown')")
    if not evidence:
        errors.append(
            f"PERF-09: '{rel_path}' field 'cause' requires non-empty 'evidence' / 'tried' explaining how it was shown"
        )
    profile_file = cause.get("profile_file")
    if profile_file is not None:
        if not isinstance(profile_file, str) or not profile_file.strip():
            errors.append(f"PERF-09: '{rel_path}' field 'cause.profile_file' must be a repo-relative path or null")
        else:
            norm_prof = normalize_rel_path(profile_file.strip())
            if not norm_prof.startswith(f"{PROFILES_DIR_REL.as_posix()}/"):
                errors.append(
                    f"PERF-09: '{rel_path}' field 'cause.profile_file' ('{norm_prof}') must live under "
                    f"'{PROFILES_DIR_REL.as_posix()}/'"
                )
            elif not (root / norm_prof).is_file():
                errors.append(f"PERF-09: '{rel_path}' field 'cause.profile_file' references missing file '{norm_prof}'")
    return errors


def check_simulator_rejection(rec: dict[str, Any], rel_path: str, device_class: str | None) -> list[str]:
    """Reject simulator or non-physical-floor records from filling a required device row (026a-bdd A2)."""
    if rec.get("is_simulator") is True or rec.get("simulated") is True:
        return [f"PERF-09: '{rel_path}' is marked simulated/simulator; simulator records cannot fill a device row"]
    inspect_blobs = [
        str(rec.get("device_model") or ""),
        json.dumps(rec.get("os_version") or "", sort_keys=True),
        json.dumps(rec.get("environment") or "", sort_keys=True),
        str(rec.get("xcode_destination") or ""),
        str(rec.get("platform") or ""),
    ]
    for blob in inspect_blobs:
        match = SIMULATOR_MARKER_RE.search(blob)
        if match is not None:
            return [
                f"PERF-09: '{rel_path}' contains simulator marker '{match.group(0)}'; "
                "simulator records are rejected as a device row"
            ]
    model = str(rec.get("device_model") or "").strip()
    is_blocked_unavailable = str(rec.get("outcome") or "").strip().lower() == "blocked" and model == "unavailable"
    if is_blocked_unavailable:
        return []
    if device_class == FloorDevice.FLOOR_MOBILE.value and model and model not in PHYSICAL_MOBILE_MODELS:
        return [
            f"PERF-09: '{rel_path}' device_model '{model}' is not an admitted physical floor-mobile model "
            f"({', '.join(sorted(PHYSICAL_MOBILE_MODELS))}); simulator or non-floor rows are rejected"
        ]
    if device_class == FloorDevice.FLOOR_MAC.value and model and not PHYSICAL_MAC_MODEL_RE.match(model):
        return [
            f"PERF-09: '{rel_path}' device_model '{model}' is not a physical Apple silicon floor-mac model "
            "(expected Mac<M>,<N>); simulator or non-floor rows are rejected"
        ]
    return []


def _validate_exploratory_check(exploratory: Any, rec: dict[str, Any], rel_path: str) -> list[str]:
    if not isinstance(exploratory, dict):
        return [f"PERF-09: '{rel_path}' field 'exploratory_check' must be an object"]
    errors: list[str] = []
    for req_str in ("scenario", "hypothesis", "outcome"):
        if not isinstance(exploratory.get(req_str), str) or not str(exploratory.get(req_str)).strip():
            errors.append(f"PERF-09: '{rel_path}' exploratory_check missing required field '{req_str}'")
    for id_field in ("measured_commit", "code_tree_hash", "build_digest"):
        exp_val = exploratory.get(id_field)
        if exp_val is not None and str(exp_val).strip() != str(rec.get(id_field) or "").strip():
            errors.append(
                f"PERF-09: '{rel_path}' exploratory_check.{id_field} does not match candidate record {id_field}"
            )
    scenario = str(exploratory.get("scenario") or "").strip()
    if scenario == "repeated_inert_extension_lifecycle_transitions":
        cycles = exploratory.get("cycles")
        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles < 1:
            errors.append(f"PERF-09: '{rel_path}' exploratory_check.cycles must be an integer >= 1")
        if not is_number(exploratory.get("retained_memory_mib")) or float(exploratory["retained_memory_mib"]) < 0:
            errors.append(f"PERF-09: '{rel_path}' exploratory_check.retained_memory_mib must be non-negative numeric")
        for count_key in ("message_count", "expected_message_count"):
            cnt = exploratory.get(count_key)
            if isinstance(cnt, bool) or not isinstance(cnt, int) or cnt < 0:
                errors.append(f"PERF-09: '{rel_path}' exploratory_check.{count_key} must be a non-negative integer")
        if (
            isinstance(exploratory.get("message_count"), int)
            and isinstance(exploratory.get("expected_message_count"), int)
            and exploratory["message_count"] != exploratory["expected_message_count"]
        ):
            errors.append(
                f"PERF-09: '{rel_path}' exploratory_check message_count ({exploratory['message_count']}) "
                f"diverges from expected_message_count ({exploratory['expected_message_count']})"
            )
    exp_outcome = str(exploratory.get("outcome") or "").strip().lower()
    if exp_outcome and exp_outcome not in VALID_RECORD_OUTCOMES:
        errors.append(f"PERF-09: '{rel_path}' exploratory_check has invalid outcome '{exp_outcome}'")
    elif exp_outcome in ("fail", "blocked", "none"):
        errors.append(f"PERF-09: '{rel_path}' exploratory_check has non-passing outcome '{exp_outcome}'")
    return errors


def _validate_blocked_record(rec: dict[str, Any], rel_path: str) -> list[str]:
    """Ensure blocked measurements carry blocked_reason and never fake zero-cost values (026a-bdd B5)."""
    errors: list[str] = []
    reason = rec.get("blocked_reason")
    if not isinstance(reason, str) or not reason.strip():
        errors.append(f"PERF-09: '{rel_path}' has outcome='blocked' without required 'blocked_reason'")
    raw_values = rec.get("values")
    if isinstance(raw_values, list):
        for idx, val_entry in enumerate(raw_values):
            if not isinstance(val_entry, dict):
                continue
            val_num = val_entry.get("value")
            val_out = str(val_entry.get("outcome") or "").strip().lower()
            if val_num is not None or val_out in PASSING_OUTCOMES:
                errors.append(
                    f"PERF-09: '{rel_path}' values[{idx}] records blocked measurement as numeric/passing "
                    "(blocked measurements must never be recorded as zero-cost results)"
                )
    return errors


def _validate_structured_header(rec: dict[str, Any], rel_path: str) -> tuple[str | None, list[str]]:
    errors: list[str] = []
    for hit in find_record_identifiers(json.dumps(rec, sort_keys=True)):
        errors.append(f"PERF-09: '{rel_path}' holds forbidden identifier: {hit}")

    dev = str(rec.get("device_class") or "").strip()
    if dev not in REQUIRED_FLOOR_DEVICE_NAMES:
        errors.append(
            f"PERF-09: '{rel_path}' missing or invalid field 'device_class' ({dev!r}); "
            f"expected one of {', '.join(REQUIRED_FLOOR_DEVICE_NAMES)}"
        )
        dev_out: str | None = None
    else:
        dev_out = dev

    for req_field in ("recorded_at_utc", "workload", "device_model"):
        if not isinstance(rec.get(req_field), str) or not str(rec.get(req_field)).strip():
            errors.append(f"PERF-09: '{rel_path}' missing required field '{req_field}'")
    if not isinstance(rec.get("os_version"), (dict, str)) or not rec.get("os_version"):
        errors.append(f"PERF-09: '{rel_path}' missing required field 'os_version'")
    if not isinstance(rec.get("tool_versions"), dict) or not rec.get("tool_versions"):
        errors.append(f"PERF-09: '{rel_path}' missing required field 'tool_versions'")
    if not FULL_SHA_RE.match(str(rec.get("measured_commit") or "").strip()):
        errors.append(f"PERF-09: '{rel_path}' field 'measured_commit' must be a full 40-char commit SHA")
    if not SHA256_DIGEST_RE.match(str(rec.get("code_tree_hash") or "").strip()):
        errors.append(f"PERF-09: '{rel_path}' field 'code_tree_hash' must be a 'sha256:<64-hex>' digest")
    outcome = str(rec.get("outcome") or "").strip().lower()
    if outcome != "blocked" and not SHA256_DIGEST_RE.match(str(rec.get("build_digest") or "").strip()):
        errors.append(f"PERF-09: '{rel_path}' field 'build_digest' must be a 'sha256:<64-hex>' digest")
    if outcome not in VALID_RECORD_OUTCOMES:
        errors.append(f"PERF-09: '{rel_path}' missing or invalid field 'outcome' ({rec.get('outcome')!r})")
    errors.extend(check_simulator_rejection(rec, rel_path, dev_out))
    return dev_out, errors


def _validate_value_entry(
    val_entry: Any,
    idx: int,
    *,
    rel_path: str,
    device_class: str,
    workload: str,
    record_cause: Any,
    record_baseline_ref: str | None,
    budgets: dict[str, Any],
    baseline_values_by_metric: dict[str, float] | None,
    require_cause_on_threshold: bool,
    enforce_regression_budget: bool,
    root: Path,
) -> list[str]:
    if not isinstance(val_entry, dict):
        return [f"PERF-09: '{rel_path}' values[{idx}] must be an object"]

    errors: list[str] = []
    metric = str(val_entry.get("metric") or "").strip()
    if not metric:
        errors.append(f"PERF-09: '{rel_path}' values[{idx}] missing required field 'metric'")
    for text_field in ("statistic", "unit", "command"):
        if not isinstance(val_entry.get(text_field), str) or not str(val_entry.get(text_field)).strip():
            errors.append(
                f"PERF-09: '{rel_path}' values[{idx}] (metric '{metric or '?'}') missing required field '{text_field}'"
            )

    raw_val = val_entry.get("value")
    if not is_number(raw_val) or float(raw_val) < 0:
        errors.append(
            f"PERF-09: '{rel_path}' values[{idx}] (metric '{metric or '?'}') requires non-negative numeric field 'value'"
        )
        return errors

    raw_samples = val_entry.get("raw_samples")
    if not isinstance(raw_samples, list) or not raw_samples or not all(is_number(s) for s in raw_samples):
        errors.append(
            f"PERF-09: '{rel_path}' values[{idx}] (metric '{metric or '?'}') requires non-empty numeric 'raw_samples'"
        )
    stats = val_entry.get("statistics")
    if not isinstance(stats, dict) or not is_number(stats.get("median")):
        errors.append(
            f"PERF-09: '{rel_path}' values[{idx}] (metric '{metric or '?'}') requires 'statistics' mapping with 'median'"
        )

    raw_thr = val_entry.get("threshold_pct")
    thr_num: float | None = None
    if raw_thr == "none":
        thr_num = None
    elif is_number(raw_thr) and float(raw_thr) >= 0:
        thr_num = float(raw_thr)
    else:
        errors.append(
            f"PERF-09: '{rel_path}' values[{idx}] (metric '{metric or '?'}') missing or invalid field 'threshold_pct'"
        )

    budget_entry = lookup_metric_budget(budgets, device_class, metric) if metric else None
    if metric and budget_entry is None:
        errors.append(f"PERF-09: '{rel_path}' metric '{metric}' is unknown in the budgets catalog")

    # Reject tolerance widening on newly added/candidate records without breaking append-only history
    # when future commits tighten max_regression_pct (Finding B).
    auth_thr: float | None = thr_num
    if budget_entry is not None:
        budget_thr = budget_entry.get("max_regression_pct")
        if is_number(budget_thr):
            auth_thr = float(budget_thr)
            if require_cause_on_threshold and (thr_num is None or thr_num > auth_thr + 1e-6):
                errors.append(
                    f"PERF-09: '{rel_path}' metric '{metric}' threshold_pct {raw_thr!r} widens "
                    f"authoritative budget max_regression_pct {auth_thr} (do not widen tolerances)"
                )

    val_num = float(raw_val)
    if metric.endswith("_mib") and device_class in DEVICE_CAP_MIB and val_num > DEVICE_CAP_MIB[device_class]:
        errors.append(
            f"PERF-09: '{rel_path}' metric '{metric}' value {val_num} MiB exceeds hard cap "
            f"{DEVICE_CAP_MIB[device_class]} MiB"
        )
    if budget_entry is not None and is_number(budget_entry.get("max")) and val_num > float(budget_entry["max"]):
        errors.append(f"PERF-09: '{rel_path}' metric '{metric}' value {val_num} exceeds max {budget_entry['max']}")

    base_rec_ref = val_entry.get("baseline_record")
    base_val = val_entry.get("baseline_value")
    has_per_value_base = base_rec_ref is not None and bool(str(base_rec_ref).strip())
    if baseline_values_by_metric is None and has_per_value_base:
        errors.append(
            f"PERF-09: '{rel_path}' metric '{metric}' sets per-value 'baseline_record' while record-level baseline_record is null"
        )
    if baseline_values_by_metric is not None and metric in baseline_values_by_metric and not has_per_value_base:
        errors.append(
            f"PERF-09: '{rel_path}' metric '{metric}' omits per-value 'baseline_record' despite record-level baseline"
        )
    if has_per_value_base:
        if record_baseline_ref is not None and normalize_rel_path(str(base_rec_ref).strip()) != record_baseline_ref:
            errors.append(
                f"PERF-09: '{rel_path}' metric '{metric}' per-value 'baseline_record' does not match record-level '{record_baseline_ref}'"
            )
        if not is_number(base_val) or float(base_val) <= 0:
            errors.append(
                f"PERF-09: '{rel_path}' metric '{metric}' sets 'baseline_record' without positive 'baseline_value'"
            )
        else:
            bval = float(base_val)
            if baseline_values_by_metric is not None and metric in baseline_values_by_metric:
                expected_bval = baseline_values_by_metric[metric]
                if abs(bval - expected_bval) > 1e-6:
                    errors.append(
                        f"PERF-09: '{rel_path}' metric '{metric}' baseline_value {bval} does not match "
                        f"baseline record value {expected_bval}"
                    )
            delta_pct = ((val_num - bval) / abs(bval)) * 100.0
            if require_cause_on_threshold and auth_thr is not None and abs(delta_pct) > auth_thr:
                effective_cause = val_entry.get("cause") if val_entry.get("cause") is not None else record_cause
                errors.extend(_validate_cause_field(effective_cause, rel_path, metric, root))
            if enforce_regression_budget and budget_entry is not None:
                errors.extend(
                    check_metric_against_budget(
                        label=f"'{rel_path}' (device '{device_class}', workload '{workload}')",
                        metric=metric,
                        value=val_num,
                        baseline_val=bval,
                        outcome="pass",
                        budget_entry=budget_entry,
                    )
                )
    return errors


def _validate_baseline_link(
    item: LoadedRecord,
    records_by_path: dict[str, LoadedRecord],
    root: Path,
) -> tuple[dict[str, float] | None, list[str]]:
    base_ref = item.data.get("baseline_record")
    if base_ref is None or str(base_ref).strip() == "":
        return None, []
    norm_base = normalize_rel_path(str(base_ref).strip())
    if norm_base == normalize_rel_path(item.rel_path):
        return None, [
            f"PERF-09: '{item.rel_path}' references itself as 'baseline_record' (never replace baseline with candidate)"
        ]
    base_item = records_by_path.get(norm_base)
    if base_item is None and (root / norm_base).is_file():
        parsed, load_errs = parse_record_file(root / norm_base, root)
        if load_errs or not parsed:
            return None, load_errs or [f"PERF-09: '{item.rel_path}' references unreadable baseline '{norm_base}'"]
        base_item = parsed[0]
    if base_item is None:
        return None, [f"PERF-09: '{item.rel_path}' references missing baseline_record '{norm_base}'"]
    base_outcome = str(base_item.data.get("outcome") or "").strip().lower()
    if base_outcome not in PASSING_OUTCOMES:
        return None, [
            f"PERF-09: '{item.rel_path}' references non-passing baseline_record '{norm_base}' (outcome={base_outcome!r})"
        ]
    if env_key(base_item.data) != env_key(item.data):
        mismatch_msg = (
            f"PERF-09: '{item.rel_path}' compares against baseline '{norm_base}' with mismatched "
            f"device/OS/tool/workload ({env_key(item.data)} != {env_key(base_item.data)}); "
            "a changed OS or tool version must record a new baseline explicitly, never a comparison"
        )
        return None, [mismatch_msg]
    values_map: dict[str, float] = {}
    for entry in base_item.data.get("values", []):
        if isinstance(entry, dict) and isinstance(entry.get("metric"), str) and is_number(entry.get("value")):
            values_map[entry["metric"].strip()] = float(entry["value"])
    return values_map, []


def validate_structured_record(
    item: LoadedRecord,
    *,
    budgets: dict[str, Any],
    records_by_path: dict[str, LoadedRecord],
    root: Path,
    require_cause_on_threshold: bool,
    enforce_regression_budget: bool,
    require_exploratory: bool = False,
) -> tuple[str | None, list[str]]:
    """Validate one full P09/P01a/026a structured performance record."""
    dev, errors = _validate_structured_header(item.data, item.rel_path)
    outcome = str(item.data.get("outcome") or "").strip().lower()
    if outcome == "blocked":
        errors.extend(_validate_blocked_record(item.data, item.rel_path))
        return dev, errors

    base_values, base_errs = _validate_baseline_link(item, records_by_path, root)
    errors.extend(base_errs)

    workload = str(item.data.get("workload") or "").strip()
    exploratory = item.data.get("exploratory_check")
    if exploratory is not None:
        errors.extend(_validate_exploratory_check(exploratory, item.data, item.rel_path))
    elif require_exploratory or workload in EXPLORATORY_WORKLOADS:
        errors.append(
            f"PERF-09: '{item.rel_path}' is missing required exploratory record ('exploratory_check') "
            f"for workload '{workload or '?'}' on device '{dev or '?'}'"
        )

    raw_values = item.data.get("values")
    if not isinstance(raw_values, list) or not raw_values:
        errors.append(f"PERF-09: '{item.rel_path}' missing non-empty required field 'values'")
        return dev, errors

    if dev is not None:
        record_cause = item.data.get("cause")
        raw_base_ref = item.data.get("baseline_record")
        norm_base_ref = (
            normalize_rel_path(str(raw_base_ref).strip()) if raw_base_ref and str(raw_base_ref).strip() else None
        )
        for idx, val_entry in enumerate(raw_values):
            errors.extend(
                _validate_value_entry(
                    val_entry,
                    idx,
                    rel_path=item.rel_path,
                    device_class=dev,
                    workload=workload,
                    record_cause=record_cause,
                    record_baseline_ref=norm_base_ref,
                    budgets=budgets,
                    baseline_values_by_metric=base_values,
                    require_cause_on_threshold=require_cause_on_threshold,
                    enforce_regression_budget=enforce_regression_budget,
                    root=root,
                )
            )
    return dev, errors


def validate_profiles_dir(root: Path) -> list[str]:
    """Validate every sanitized profile file under performance/profiles/ (A1, B7, Deliver #5)."""
    profiles_dir = root / PROFILES_DIR_REL
    if not profiles_dir.is_dir():
        return []
    errors: list[str] = []
    for file_path in sorted(profiles_dir.rglob("*")):
        if not file_path.is_file():
            continue
        if file_path.name.startswith(".") or file_path.name.lower() == "readme.md":
            continue
        rel = file_path.relative_to(root).as_posix()
        text = file_path.read_text(encoding="utf-8", errors="replace")
        for hit in find_profile_violations(text):
            errors.append(f"PERF-09: profile file '{rel}' holds forbidden {hit}")
    return errors


def _read_device_from_git_blob(root: Path, ref: str, rel_path: str) -> str:
    proc = run_git(root, ["show", f"{ref}:{rel_path}"], check=False)
    if proc.returncode != 0:
        return ""
    try:
        loaded = json.loads(proc.stdout.decode("utf-8"))
        if isinstance(loaded, dict):
            return str(loaded.get("device_class") or loaded.get("device") or "").strip()
    except (UnicodeDecodeError, json.JSONDecodeError):
        pass
    return ""


def check_append_only_evidence(
    root: Path,
    *,
    merge_base: str,
    head: str,
    include_worktree: bool,
) -> tuple[set[str], list[str]]:
    """Reject deletion or rewrite of any existing measurement record or profile file vs merge_base."""
    diff_args = ["diff", "--no-renames", "--name-status", "-z", merge_base]
    if not include_worktree or head != "HEAD":
        diff_args.append(head)
    proc = run_git(root, diff_args, check=False)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        return set(), [f"PERF-09: failed to diff evidence history against {merge_base[:12]}: {err}"]

    added_records: set[str] = set()
    errors: list[str] = []
    tokens = proc.stdout.decode("utf-8", errors="replace").split("\0")
    idx = 0
    while idx + 1 < len(tokens):
        status = tokens[idx].strip()
        rel = normalize_rel_path(tokens[idx + 1])
        idx += 2
        if not status or not rel:
            continue
        is_meas = rel.startswith(f"{MEASUREMENTS_DIR_REL.as_posix()}/") and Path(rel).suffix.lower() in (
            ".json",
            ".yaml",
            ".yml",
        )
        is_prof = (
            rel.startswith(f"{PROFILES_DIR_REL.as_posix()}/")
            and not Path(rel).name.startswith(".")
            and Path(rel).name.lower() != "readme.md"
        )
        if not is_meas and not is_prof:
            continue
        kind = "measurement record" if is_meas else "profile file"
        if status == "D":
            dev = _read_device_from_git_blob(root, merge_base, rel) if is_meas else ""
            dev_note = f" (device '{dev}')" if dev else ""
            errors.append(
                f"PERF-09: deleted existing {kind} '{rel}'{dev_note} relative to {merge_base[:12]}; "
                "performance history is append-only"
            )
        elif status != "A":
            errors.append(
                f"PERF-09: modified/rewrote existing {kind} '{rel}' relative to {merge_base[:12]}; "
                "performance history is append-only"
            )
        elif is_meas:
            added_records.add(rel)

    if include_worktree and head == "HEAD":
        untracked = run_git(root, ["ls-files", "--others", "--exclude-standard", "-z"], check=False)
        if untracked.returncode == 0:
            for raw in untracked.stdout.decode("utf-8", errors="replace").split("\0"):
                rel = normalize_rel_path(raw)
                if rel.startswith(f"{MEASUREMENTS_DIR_REL.as_posix()}/") and Path(rel).suffix.lower() in (
                    ".json",
                    ".yaml",
                    ".yml",
                ):
                    added_records.add(rel)
    return added_records, errors
