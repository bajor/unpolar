"""Dedicated PERF-03 (memory ledger) and BUDGET-03 (budget measurement citations) validators (Task 022)."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

from .git_ops import list_index_files, read_staged_blobs_batch
from .ownership import load_module_registry
from .pins import DECISIONKIT_IDENTITY, PACKAGE_RESOLVED_REL

MIB_BYTES = 1_048_576
BUDGETS_REL = Path("perf/budgets.yaml")
LEDGER_REL = Path("perf/memory-ledger.yaml")
PROFILE_CAPS_MIB: dict[str, tuple[str, int]] = {
    "ios-decision": ("peak_handler_footprint_mib", 124),
    "macos-decision": ("peak_service_footprint_mib", 730),
}
ALLOWED_LEDGER_CHARGES: frozenset[str] = frozenset({"steady", "transient", "mapped"})
MEASUREMENT_PREFIXES: tuple[str, ...] = (
    "docs/architecture/measurements/",
    "performance/measurements/",
)
LATENCY_TARGET_ADR = "docs/architecture/adr/0057-five-seconds-per-post.md"


class BudgetValidationMode(Enum):
    """Validation strictness for PERF-03 and BUDGET-03."""

    FOUNDATION = "foundation"
    RELEASE = "release"


@dataclass(frozen=True)
class PerfValidatorResult:
    """Structured result for PERF-03 or BUDGET-03 checks."""

    gate: str
    errors: tuple[str, ...]
    unmeasured: tuple[str, ...]
    summary: str
    applicable: bool = True


def _perf_root_required(root: Path, rel_path: Path, *, staged: bool) -> bool:
    """Return True when the repository declares perf files in the module registry or already tracks them."""
    registry, reg_errs = load_module_registry(root, staged=staged)
    if not reg_errs and registry is not None:
        if any(mod.id == "perf" for mod in registry.modules):
            return True
        if rel_path.as_posix() in registry.root_set:
            return True
    if staged:
        return rel_path.as_posix() in set(list_index_files(root))
    return (root / rel_path).is_file()


def _read_repo_text(root: Path, rel_path: Path, *, staged: bool) -> str | None:
    rel_str = rel_path.as_posix()
    if staged:
        raw = read_staged_blobs_batch(root, [rel_str]).get(rel_str)
        return raw.decode("utf-8", errors="replace") if raw is not None else None
    target = root / rel_path
    return target.read_text(encoding="utf-8") if target.is_file() else None


def _path_exists_in_repo(root: Path, rel_str: str, *, index_files: set[str] | None) -> bool:
    clean = rel_str.split("#", 1)[0].strip()
    if not clean or clean.startswith("/") or ".." in Path(clean).parts:
        return False
    if index_files is not None:
        return clean in index_files
    return (root / clean).is_file()


def _load_yaml_doc(root: Path, rel_path: Path, *, gate: str, staged: bool) -> tuple[dict[str, Any] | None, list[str]]:
    text = _read_repo_text(root, rel_path, staged=staged)
    if text is None:
        return None, [f"{gate}: missing required file '{rel_path.as_posix()}'"]
    try:
        parsed: Any = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return None, [f"{gate}: {rel_path.as_posix()} failed to parse ({exc})"]
    if not isinstance(parsed, dict):
        return None, [f"{gate}: {rel_path.as_posix()} must be a YAML mapping"]
    return parsed, []


def _validate_cache_entry(profile_id: str, entry_id: str, entry: dict[str, Any]) -> list[str]:
    kind = str(entry.get("kind", "")).strip().lower()
    if kind != "cache" and "cache" not in entry_id.lower():
        return []
    cache_type = str(entry.get("bounded_cache_type", "")).strip()
    source = str(entry.get("source", "")).strip().lower()
    if not cache_type and "bounded" not in source:
        return [
            f"PERF-03: {profile_id}.{entry_id} cache entry must declare 'bounded_cache_type' "
            "or cite the shared bounded cache type in 'source'"
        ]
    return []


def _validate_ledger_entry(
    profile_id: str,
    idx: int,
    entry: Any,
    *,
    seen_ids: set[str],
    known_modules: set[str],
    mode: BudgetValidationMode,
) -> tuple[int, int, bool, list[str], list[str]]:
    """Validate one ledger entry; return (steady_delta, transient_bytes, is_baseline, errors, unmeasured)."""
    if not isinstance(entry, dict):
        return 0, 0, False, [f"PERF-03: {profile_id}.entries[{idx}] must be a mapping"], []
    errors: list[str] = []
    unmeasured: list[str] = []
    entry_id = str(entry.get("id", "")).strip()
    if not entry_id:
        errors.append(f"PERF-03: {profile_id}.entries[{idx}] is missing non-empty 'id'")
        entry_id = f"entries[{idx}]"
    elif entry_id in seen_ids:
        errors.append(f"PERF-03: {profile_id} defines duplicate entry id '{entry_id}'")
    else:
        seen_ids.add(entry_id)

    owner_module = str(entry.get("owner_module", "")).strip()
    if not owner_module:
        errors.append(f"PERF-03: {profile_id}.{entry_id} is missing 'owner_module'")
    elif known_modules and owner_module not in known_modules:
        errors.append(f"PERF-03: {profile_id}.{entry_id} references unknown owner_module '{owner_module}'")

    source = str(entry.get("source", "")).strip()
    if not source:
        errors.append(f"PERF-03: {profile_id}.{entry_id} is missing non-empty 'source'")

    is_baseline = entry_id == "handler-baseline"
    is_engine = entry_id == "decision-engine"
    if is_baseline:
        standalone = entry.get("measured_standalone_bytes")
        if not isinstance(standalone, int) or isinstance(standalone, bool) or standalone <= 0:
            errors.append(f"PERF-03: {profile_id}.handler-baseline requires positive measured_standalone_bytes")

    errors.extend(_validate_cache_entry(profile_id, entry_id, entry))

    charge = str(entry.get("charge", "")).strip()
    if charge not in ALLOWED_LEDGER_CHARGES:
        errors.append(
            f"PERF-03: {profile_id}.{entry_id} has invalid charge '{charge}' "
            f"(expected one of {', '.join(sorted(ALLOWED_LEDGER_CHARGES))})"
        )
        return 0, 0, is_baseline, errors, unmeasured

    raw_max = entry.get("max_bytes")
    if raw_max is None:
        if is_engine:
            label = f"{profile_id}.{entry_id}"
            unmeasured.append(label)
            if mode is BudgetValidationMode.RELEASE:
                errors.append(f"PERF-03: {label} has unmeasured max_bytes=null (forbidden in release mode)")
            fallback = entry.get("ledger_sum_bytes")
            if not isinstance(fallback, int) or isinstance(fallback, bool) or fallback <= 0:
                errors.append(f"PERF-03: {label} with max_bytes=null must declare positive integer ledger_sum_bytes")
                return 0, 0, is_baseline, errors, unmeasured
            return fallback, 0, is_baseline, errors, unmeasured
        if charge != "mapped":
            label = f"{profile_id}.{entry_id}"
            unmeasured.append(label)
            if mode is BudgetValidationMode.RELEASE:
                errors.append(f"PERF-03: {label} has unmeasured max_bytes=null (forbidden in release mode)")
        return 0, 0, is_baseline, errors, unmeasured

    if not isinstance(raw_max, int) or isinstance(raw_max, bool) or raw_max < 0:
        errors.append(f"PERF-03: {profile_id}.{entry_id} has invalid max_bytes {raw_max!r}")
        return 0, 0, is_baseline, errors, unmeasured

    if charge == "steady":
        return raw_max, 0, is_baseline, errors, unmeasured
    if charge == "transient":
        return 0, raw_max, is_baseline, errors, unmeasured
    return 0, 0, is_baseline, errors, unmeasured


def _has_pinned_decisionkit(root: Path, *, staged: bool) -> bool:
    raw = _read_repo_text(root, Path(PACKAGE_RESOLVED_REL), staged=staged)
    return raw is not None and f'"{DECISIONKIT_IDENTITY}"' in raw


def _validate_ledger_profile(
    profile_id: str,
    raw_profile: Any,
    expected_cap_mib: int,
    *,
    known_modules: set[str],
    mode: BudgetValidationMode,
    root: Path,
    index_files: set[str] | None,
    require_engine_charge: bool = False,
) -> tuple[list[str], list[str], int]:
    if not isinstance(raw_profile, dict):
        return [f"PERF-03: {LEDGER_REL.as_posix()} missing profile '{profile_id}'"], [], 0
    errors: list[str] = []
    unmeasured: list[str] = []
    cap_mib = raw_profile.get("peak_cap_mib")
    if cap_mib != expected_cap_mib or isinstance(cap_mib, bool):
        errors.append(
            f"PERF-03: {LEDGER_REL.as_posix()} profiles.{profile_id}.peak_cap_mib is {cap_mib!r}, "
            f"expected {expected_cap_mib}"
        )
    entries = raw_profile.get("entries")
    if not isinstance(entries, list) or not entries:
        return [*errors, f"PERF-03: {LEDGER_REL.as_posix()} profiles.{profile_id}.entries must be non-empty"], [], 0

    steady_bytes = 0
    max_transient_bytes = 0
    has_handler_baseline = False
    seen_ids: set[str] = set()
    for idx, entry in enumerate(entries):
        s_delta, t_bytes, is_base, entry_errs, entry_unm = _validate_ledger_entry(
            profile_id,
            idx,
            entry,
            seen_ids=seen_ids,
            known_modules=known_modules,
            mode=mode,
        )
        steady_bytes += s_delta
        max_transient_bytes = max(max_transient_bytes, t_bytes)
        has_handler_baseline = has_handler_baseline or is_base
        errors.extend(entry_errs)
        unmeasured.extend(entry_unm)

    if not has_handler_baseline:
        errors.append(f"PERF-03: {profile_id} is missing required 'handler-baseline' entry")

    baseline_entry = next(
        (e for e in entries if isinstance(e, dict) and str(e.get("id", "")).strip() == "handler-baseline"),
        None,
    )
    engine_entry = next(
        (e for e in entries if isinstance(e, dict) and str(e.get("id", "")).strip() == "decision-engine"),
        None,
    )
    if engine_entry is not None:
        if str(engine_entry.get("charge", "")).strip() != "steady":
            errors.append(
                f"PERF-03: {profile_id}.decision-engine.charge must be 'steady' so the pinned engine peak enters cap accounting"
            )
        if baseline_entry is not None and baseline_entry.get("max_bytes") != 0:
            errors.append(
                f"PERF-03: {profile_id}.handler-baseline.max_bytes must be 0 when 'decision-engine' is present "
                "(engine_peak_mib already includes the runtime baseline; preserve measured_standalone_bytes)"
            )
        ev_path = engine_entry.get("evidence_path")
        if (
            isinstance(ev_path, str)
            and ev_path.strip()
            and not _path_exists_in_repo(root, ev_path.strip(), index_files=index_files)
        ):
            errors.append(f"PERF-03: {profile_id}.decision-engine.evidence_path '{ev_path}' does not exist")
        eng_max = engine_entry.get("max_bytes")
        eng_sum = engine_entry.get("ledger_sum_bytes")
        eng_inc = engine_entry.get("incremental_load_reservation_bytes")
        if isinstance(eng_max, int) and isinstance(eng_sum, int) and eng_max < eng_sum:
            errors.append(
                f"PERF-03: {profile_id}.decision-engine.max_bytes ({eng_max}) must be >= ledger_sum_bytes ({eng_sum})"
            )
        if not isinstance(eng_inc, int) or isinstance(eng_inc, bool) or eng_inc <= 0:
            errors.append(f"PERF-03: {profile_id}.decision-engine.incremental_load_reservation_bytes must be positive")

    engine_peak = raw_profile.get("engine_peak_bytes", 0)
    if isinstance(engine_peak, bool) or not isinstance(engine_peak, int) or engine_peak < 0:
        errors.append(f"PERF-03: {profile_id}.engine_peak_bytes must be a non-negative integer")
        engine_peak = 0
    if "decision-engine" in seen_ids and engine_peak > 0:
        errors.append(
            f"PERF-03: {profile_id} must not set both 'decision-engine' entry and non-zero 'engine_peak_bytes'"
        )

    baseline_zeroed = baseline_entry is not None and baseline_entry.get("max_bytes") == 0
    if require_engine_charge or baseline_zeroed:
        has_engine_bytes = False
        if engine_entry is not None:
            em = engine_entry.get("max_bytes")
            es = engine_entry.get("ledger_sum_bytes")
            has_engine_bytes = (isinstance(em, int) and not isinstance(em, bool) and em > 0) or (
                em is None and isinstance(es, int) and not isinstance(es, bool) and es > 0
            )
        if not has_engine_bytes and engine_peak <= 0:
            errors.append(
                f"PERF-03: {profile_id} must declare a non-zero 'decision-engine' entry or 'engine_peak_bytes' "
                "when DecisionKit is pinned or handler-baseline.max_bytes is 0"
            )

    total_bytes = steady_bytes + engine_peak + max_transient_bytes
    cap_bytes = expected_cap_mib * MIB_BYTES
    if total_bytes > cap_bytes:
        errors.append(
            f"PERF-03: {profile_id} ledger sum ({total_bytes} B) exceeds peak_cap_mib "
            f"({expected_cap_mib} MiB = {cap_bytes} B)"
        )
    return errors, unmeasured, total_bytes


def check_memory_ledger(
    root: Path,
    *,
    staged: bool = False,
    mode: BudgetValidationMode = BudgetValidationMode.FOUNDATION,
) -> PerfValidatorResult:
    """Validate perf/memory-ledger.yaml against binary MiB hard caps (PERF-03)."""
    if not _perf_root_required(root, LEDGER_REL, staged=staged):
        return PerfValidatorResult(
            gate="PERF-03",
            errors=(),
            unmeasured=(),
            summary="PERF-03: not-applicable (no perf ledger declared in module registry)",
            applicable=False,
        )

    ledger, errors = _load_yaml_doc(root, LEDGER_REL, gate="PERF-03", staged=staged)
    if errors or ledger is None:
        return PerfValidatorResult("PERF-03", tuple(errors), (), "")

    if ledger.get("schema") != 1 or isinstance(ledger.get("schema"), bool):
        errors.append(f"PERF-03: {LEDGER_REL.as_posix()} 'schema' must be 1")
    if ledger.get("memory_unit") != "MiB":
        errors.append(f"PERF-03: {LEDGER_REL.as_posix()} 'memory_unit' must be 'MiB' (ADR-0072)")

    profiles = ledger.get("profiles")
    if not isinstance(profiles, dict):
        errors.append(f"PERF-03: {LEDGER_REL.as_posix()} is missing 'profiles' mapping")
        return PerfValidatorResult("PERF-03", tuple(errors), (), "")

    registry, reg_errs = load_module_registry(root, staged=staged)
    known_modules = {mod.id for mod in registry.modules} if not reg_errs and registry is not None else set()
    validate_owners = "platform-apple" in known_modules

    unmeasured: list[str] = []
    profile_totals: list[str] = []
    index_files = set(list_index_files(root)) if staged else None
    require_engine_charge = _has_pinned_decisionkit(root, staged=staged)
    for profile_id, (_, expected_cap) in PROFILE_CAPS_MIB.items():
        p_errs, p_unm, total_bytes = _validate_ledger_profile(
            profile_id,
            profiles.get(profile_id),
            expected_cap,
            known_modules=known_modules if validate_owners else set(),
            mode=mode,
            root=root,
            index_files=index_files,
            require_engine_charge=require_engine_charge,
        )
        errors.extend(p_errs)
        unmeasured.extend(p_unm)
        profile_totals.append(f"{profile_id}={total_bytes}B/{expected_cap}MiB")

    if errors:
        return PerfValidatorResult("PERF-03", tuple(errors), tuple(unmeasured), "")
    unm_note = f", unmeasured={len(unmeasured)}" if unmeasured else ""
    return PerfValidatorResult(
        gate="PERF-03",
        errors=(),
        unmeasured=tuple(unmeasured),
        summary=f"PERF-03: OK (mode={mode.value}, {', '.join(profile_totals)}{unm_note})",
    )


def _normalize_cites(raw: Any) -> list[str]:
    if isinstance(raw, str):
        cleaned = raw.strip()
        return [cleaned] if cleaned else []
    if isinstance(raw, list):
        return [str(item).strip() for item in raw if isinstance(item, str) and str(item).strip()]
    return []


def _validate_citation_path(
    root: Path,
    field_path: str,
    cite: str,
    *,
    allow_latency_adr: bool,
    index_files: set[str] | None,
) -> str | None:
    clean = cite.split("#", 1)[0].strip()
    if allow_latency_adr:
        if clean != LATENCY_TARGET_ADR:
            return (
                f"BUDGET-03: {BUDGETS_REL.as_posix()} {field_path} must cite owner target ADR '{LATENCY_TARGET_ADR}' "
                f"(got '{cite}')"
            )
    elif not clean.startswith(MEASUREMENT_PREFIXES):
        allowed = " or ".join(f"'{p}'" for p in MEASUREMENT_PREFIXES)
        return (
            f"BUDGET-03: {BUDGETS_REL.as_posix()} {field_path} citation '{cite}' must live under {allowed} (ADR-0067)"
        )
    if not _path_exists_in_repo(root, clean, index_files=index_files):
        return f"BUDGET-03: {BUDGETS_REL.as_posix()} {field_path} cites missing record '{cite}'"
    return None


def _walk_cited_budget_entries(
    root: Path,
    section_name: str,
    node: Any,
    *,
    mode: BudgetValidationMode,
    index_files: set[str] | None,
) -> tuple[list[str], list[str], int]:
    """Validate `{value, cites}` entries under capture_profile / decision_runtime."""
    if not isinstance(node, dict):
        return [f"BUDGET-03: {BUDGETS_REL.as_posix()} '{section_name}' must be a mapping"], [], 0
    errors: list[str] = []
    unmeasured: list[str] = []
    checked = 0
    for key, val in node.items():
        field_path = f"{section_name}.{key}"
        if not isinstance(val, dict):
            continue
        if "value" in val:
            checked += 1
            raw_value = val.get("value")
            if val.get("unmeasured") is True or raw_value is None:
                unmeasured.append(field_path)
                if mode is BudgetValidationMode.RELEASE:
                    reason = "carries unmeasured=true" if val.get("unmeasured") is True else "has null value"
                    errors.append(
                        f"BUDGET-03: {BUDGETS_REL.as_posix()} {field_path} {reason} (forbidden in release mode)"
                    )
                continue
            cites = _normalize_cites(val.get("cites"))
            if not cites:
                errors.append(
                    f"BUDGET-03: {BUDGETS_REL.as_posix()} {field_path} sets value={raw_value!r} without 'cites'"
                )
                continue
            allow_adr = field_path == "decision_runtime.item_latency_p95_max_ms"
            for cite in cites:
                err = _validate_citation_path(
                    root,
                    field_path,
                    cite,
                    allow_latency_adr=allow_adr,
                    index_files=index_files,
                )
                if err is not None:
                    errors.append(err)
        elif "cites" in val:
            cites = _normalize_cites(val.get("cites"))
            if not cites:
                errors.append(f"BUDGET-03: {BUDGETS_REL.as_posix()} {field_path}.cites must be non-empty")
            for cite in cites:
                checked += 1
                err = _validate_citation_path(
                    root,
                    f"{field_path}.cites",
                    cite,
                    allow_latency_adr=False,
                    index_files=index_files,
                )
                if err is not None:
                    errors.append(err)
    return errors, unmeasured, checked


def check_budgets(
    root: Path,
    *,
    staged: bool = False,
    mode: BudgetValidationMode = BudgetValidationMode.FOUNDATION,
) -> PerfValidatorResult:
    """Validate perf/budgets.yaml measurement citations and unmeasured flags (BUDGET-03)."""
    if not _perf_root_required(root, BUDGETS_REL, staged=staged):
        return PerfValidatorResult(
            gate="BUDGET-03",
            errors=(),
            unmeasured=(),
            summary="BUDGET-03: not-applicable (no perf budgets declared in module registry)",
            applicable=False,
        )

    budgets, errors = _load_yaml_doc(root, BUDGETS_REL, gate="BUDGET-03", staged=staged)
    if errors or budgets is None:
        return PerfValidatorResult("BUDGET-03", tuple(errors), (), "")

    index_files = set(list_index_files(root)) if staged else None
    unmeasured: list[str] = []
    checked = 0

    root_meas = str(budgets.get("measurement", "")).strip()
    if not root_meas:
        errors.append(f"BUDGET-03: {BUDGETS_REL.as_posix()} is missing top-level 'measurement' citation")
    else:
        checked += 1
        err = _validate_citation_path(
            root,
            "measurement",
            root_meas,
            allow_latency_adr=False,
            index_files=index_files,
        )
        if err is not None:
            errors.append(err)

    for section in ("capture_profile", "decision_runtime"):
        if section not in budgets:
            errors.append(f"BUDGET-03: {BUDGETS_REL.as_posix()} is missing required section '{section}'")
            continue
        sec_errs, sec_unm, sec_checked = _walk_cited_budget_entries(
            root,
            section,
            budgets[section],
            mode=mode,
            index_files=index_files,
        )
        errors.extend(sec_errs)
        unmeasured.extend(sec_unm)
        checked += sec_checked

    if errors:
        return PerfValidatorResult("BUDGET-03", tuple(errors), tuple(unmeasured), "")
    unm_note = f", unmeasured={len(unmeasured)}" if unmeasured else ""
    return PerfValidatorResult(
        gate="BUDGET-03",
        errors=(),
        unmeasured=tuple(unmeasured),
        summary=f"BUDGET-03: OK (mode={mode.value}, citations_checked={checked}{unm_note})",
    )


def configure_perf_validator_parser(parser: argparse.ArgumentParser) -> None:
    """Register shared CLI flags for check-memory-ledger and check-budgets."""
    parser.add_argument("--staged", action="store_true", help="Validate staged git index content")
    parser.add_argument(
        "--mode",
        choices=[m.value for m in BudgetValidationMode],
        default=BudgetValidationMode.FOUNDATION.value,
        help="Validation mode: foundation (allows null/unmeasured) or release (forbids null/unmeasured)",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON result payload")


def _emit_result(result: PerfValidatorResult, *, as_json: bool) -> int:
    if as_json:
        print(
            json.dumps(
                {
                    "gate": result.gate,
                    "ok": not result.errors,
                    "applicable": result.applicable,
                    "summary": result.summary,
                    "unmeasured": list(result.unmeasured),
                    "errors": list(result.errors),
                },
                indent=2,
            )
        )
    elif result.errors:
        for err in result.errors:
            print(err, file=sys.stderr)
    else:
        print(result.summary)
    return 1 if result.errors else 0


def run_check_memory_ledger_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-memory-ledger` (PERF-03)."""
    res = check_memory_ledger(root, staged=args.staged, mode=BudgetValidationMode(args.mode))
    return _emit_result(res, as_json=args.json)


def run_check_budgets_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-budgets` (BUDGET-03)."""
    res = check_budgets(root, staged=args.staged, mode=BudgetValidationMode(args.mode))
    return _emit_result(res, as_json=args.json)
