"""R1 performance budgets, memory ledger (PERF-03), and live/committed candidate checks (PERF-09, Task 018 / P09)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .affected import compute_affected_for_repo
from .changelog import resolve_merge_base
from .git_ops import normalize_rel_path
from .perf_history import (
    DEVICE_CAP_MIB,
    MEASUREMENTS_DIR_REL,
    PASSING_OUTCOMES,
    R1_REQUIRED_PERF_DEVICES,
    REQUIRED_FLOOR_DEVICE_NAMES,
    LoadedRecord,
    check_append_only_evidence,
    check_metric_against_budget,
    collect_informational_regressions,
    compute_code_tree_hash,
    is_number,
    load_measurement_records,
    lookup_metric_budget,
    main_history_record_paths,
    record_sort_key,
    select_device_baseline,
    validate_profiles_dir,
    validate_structured_record,
)

MIB_BYTES = 1_048_576
PERF_DIR = Path("perf")
BUDGETS_REL = PERF_DIR / "budgets.yaml"
LEDGER_REL = PERF_DIR / "memory-ledger.yaml"
LIVE_CI_DEFAULT_DIR_REL = Path("build/perf")
EXPECTED_DISTRIBUTION: dict[str, Any] = {
    "in_app_device_check": "none",
    "ios_required_device_capabilities": ["iphone-performance-gaming-tier"],
    "macos_architectures": ["arm64"],
    "deployment_target": {"ios": "26.0", "ipados": "26.0", "macos": "26.0"},
}
PROFILE_CAPS_MIB: dict[str, tuple[str, int]] = {
    "ios-decision": ("peak_handler_footprint_mib", 124),
    "macos-decision": ("peak_service_footprint_mib", 730),
}


@dataclass(frozen=True)
class PerformanceCheckResult:
    """Structured result of running PERF-03 / PERF-09 validation."""

    errors: tuple[str, ...]
    summary: str
    records_validated: int
    devices_seen: tuple[str, ...]
    status: str = "pass"


def _load_yaml_mapping(path: Path, label: str) -> tuple[dict[str, Any] | None, list[str]]:
    if not path.is_file():
        return None, [f"PERF-09: missing required file '{label}'"]
    try:
        parsed: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return None, [f"PERF-09: {label} failed to parse ({exc})"]
    if not isinstance(parsed, dict):
        return None, [f"PERF-09: {label} must be a YAML mapping"]
    return parsed, []


def _validate_distribution(budgets: dict[str, Any]) -> list[str]:
    dist = budgets.get("distribution")
    if not isinstance(dist, dict):
        return [f"PERF-09: {BUDGETS_REL.as_posix()} is missing 'distribution' mapping (DEV-01)"]
    errors: list[str] = []
    for key, expected in EXPECTED_DISTRIBUTION.items():
        actual = dist.get(key)
        if actual != expected:
            errors.append(
                f"PERF-09: {BUDGETS_REL.as_posix()} distribution.{key} is {actual!r}, expected {expected!r} (DEV-01)"
            )
    return errors


def _validate_bootstrap_tolerances(budgets: dict[str, Any]) -> list[str]:
    bt = budgets.get("bootstrap_tolerances")
    if not isinstance(bt, dict) or not isinstance(bt.get("launch_idle"), dict):
        return [f"PERF-09: {BUDGETS_REL.as_posix()} is missing 'bootstrap_tolerances.launch_idle' for P09"]
    launch_idle = bt["launch_idle"]
    errors: list[str] = []
    for metric in ("app_launch_cold_ms", "app_launch_warm_ms", "app_idle_memory_mib"):
        entry = launch_idle.get(metric)
        if not isinstance(entry, dict):
            errors.append(f"PERF-09: bootstrap_tolerances.launch_idle missing '{metric}'")
            continue
        reg = entry.get("max_regression_pct")
        if not is_number(reg) or reg <= 0:
            errors.append(
                f"PERF-09: bootstrap_tolerances.launch_idle.{metric}.max_regression_pct must be > 0"
            )
    return errors


def _validate_caps_and_device_budgets(budgets: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    caps = budgets.get("caps")
    if not isinstance(caps, dict):
        errors.append(f"PERF-09: {BUDGETS_REL.as_posix()} is missing 'caps' mapping")
    else:
        for profile, (field, expected_mib) in PROFILE_CAPS_MIB.items():
            prof_cfg = caps.get(profile)
            actual = prof_cfg.get(field) if isinstance(prof_cfg, dict) else None
            if actual != expected_mib:
                errors.append(
                    f"PERF-09: {BUDGETS_REL.as_posix()} caps.{profile}.{field} is {actual!r}, expected {expected_mib}"
                )

    dev_budgets = budgets.get("budgets")
    if not isinstance(dev_budgets, dict):
        errors.append(f"PERF-09: {BUDGETS_REL.as_posix()} is missing 'budgets' mapping")
        return errors

    mob_section = dev_budgets.get("floor-mobile")
    mob_mem_entry = mob_section.get("extension_peak_memory_mib") if isinstance(mob_section, dict) else None
    mob_mem = mob_mem_entry.get("max") if isinstance(mob_mem_entry, dict) else None

    mac_section = dev_budgets.get("floor-mac")
    mac_mem_entry = mac_section.get("xpc_service_peak_memory_mib") if isinstance(mac_section, dict) else None
    mac_mem = mac_mem_entry.get("max") if isinstance(mac_mem_entry, dict) else None
    if mob_mem != 124:
        errors.append(f"PERF-09: budgets.floor-mobile.extension_peak_memory_mib.max is {mob_mem!r}, expected 124")
    if mac_mem != 730:
        errors.append(f"PERF-09: budgets.floor-mac.xpc_service_peak_memory_mib.max is {mac_mem!r}, expected 730")
    return errors


def validate_budgets(root: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """Validate budgets configuration structure, MiB caps, locked distribution, and bootstrap tolerances."""
    budgets, errors = _load_yaml_mapping(root / BUDGETS_REL, BUDGETS_REL.as_posix())
    if errors or budgets is None:
        return None, errors
    if budgets.get("schema") != 1 or isinstance(budgets.get("schema"), bool):
        errors.append(f"PERF-09: {BUDGETS_REL.as_posix()} 'schema' must be 1")
    if budgets.get("memory_unit") != "MiB":
        errors.append(f"PERF-09: {BUDGETS_REL.as_posix()} 'memory_unit' must be 'MiB' (ADR-0072)")
    errors.extend(_validate_distribution(budgets))
    errors.extend(_validate_bootstrap_tolerances(budgets))
    errors.extend(_validate_caps_and_device_budgets(budgets))
    return budgets, errors


def _validate_ledger_profile(profile_id: str, raw_profile: Any, expected_cap_mib: int) -> list[str]:
    if not isinstance(raw_profile, dict):
        return [f"PERF-03: {LEDGER_REL.as_posix()} missing profile '{profile_id}'"]
    errors: list[str] = []
    cap_mib = raw_profile.get("peak_cap_mib")
    if cap_mib != expected_cap_mib or isinstance(cap_mib, bool):
        errors.append(
            f"PERF-03: {LEDGER_REL.as_posix()} profiles.{profile_id}.peak_cap_mib is {cap_mib!r}, "
            f"expected {expected_cap_mib}"
        )
    entries = raw_profile.get("entries")
    if not isinstance(entries, list) or not entries:
        return [*errors, f"PERF-03: {LEDGER_REL.as_posix()} profiles.{profile_id}.entries must be non-empty"]

    steady_bytes = 0
    max_transient_bytes = 0
    has_handler_baseline = False
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f"PERF-03: {profile_id}.entries[{idx}] must be a mapping")
            continue
        entry_id = str(entry.get("id", "")).strip()
        if entry_id == "handler-baseline":
            has_handler_baseline = True
            standalone = entry.get("measured_standalone_bytes")
            if not isinstance(standalone, int) or isinstance(standalone, bool) or standalone <= 0:
                errors.append(f"PERF-03: {profile_id}.handler-baseline requires positive measured_standalone_bytes")
        raw_max = entry.get("max_bytes")
        charge = str(entry.get("charge", "")).strip()
        if raw_max is None:
            continue
        if not isinstance(raw_max, int) or isinstance(raw_max, bool) or raw_max < 0:
            errors.append(f"PERF-03: {profile_id}.{entry_id or idx} has invalid max_bytes {raw_max!r}")
            continue
        if charge == "steady":
            steady_bytes += raw_max
        elif charge == "transient":
            max_transient_bytes = max(max_transient_bytes, raw_max)
        else:
            errors.append(f"PERF-03: {profile_id}.{entry_id or idx} has invalid charge '{charge}'")

    if not has_handler_baseline:
        errors.append(f"PERF-03: {profile_id} is missing required 'handler-baseline' entry")
    total_bytes = steady_bytes + max_transient_bytes
    cap_bytes = expected_cap_mib * MIB_BYTES
    if total_bytes > cap_bytes:
        errors.append(
            f"PERF-03: {profile_id} ledger sum ({total_bytes} B) exceeds peak_cap_mib "
            f"({expected_cap_mib} MiB = {cap_bytes} B)"
        )
    return errors


def validate_memory_ledger(root: Path) -> list[str]:
    """Validate product memory ledger against binary MiB hard caps (PERF-03)."""
    ledger, errors = _load_yaml_mapping(root / LEDGER_REL, LEDGER_REL.as_posix())
    if errors or ledger is None:
        return errors
    if ledger.get("schema") != 1 or isinstance(ledger.get("schema"), bool):
        errors.append(f"PERF-03: {LEDGER_REL.as_posix()} 'schema' must be 1")
    if ledger.get("memory_unit") != "MiB":
        errors.append(f"PERF-03: {LEDGER_REL.as_posix()} 'memory_unit' must be 'MiB' (ADR-0072)")
    profiles = ledger.get("profiles")
    if not isinstance(profiles, dict):
        return [*errors, f"PERF-03: {LEDGER_REL.as_posix()} is missing 'profiles' mapping"]
    for profile_id, (_, expected_cap) in PROFILE_CAPS_MIB.items():
        errors.extend(_validate_ledger_profile(profile_id, profiles.get(profile_id), expected_cap))
    return errors


def _validate_legacy_flat_record(
    rec: dict[str, Any],
    idx: int,
    budgets: dict[str, Any],
) -> tuple[str | None, list[str]]:
    """Preserve Task 018 flat candidate record schema validation for backward compatibility."""
    raw_device = str(rec.get("device_class") or rec.get("device") or "").strip()
    if raw_device not in REQUIRED_FLOOR_DEVICE_NAMES:
        msg = (
            f"PERF-09: candidate record[{idx}] has invalid or missing device_class '{raw_device}' "
            f"(expected one of {', '.join(REQUIRED_FLOOR_DEVICE_NAMES)})"
        )
        return None, [msg]

    errors: list[str] = []
    raw_outcome = rec.get("outcome")
    if not isinstance(raw_outcome, str) or not raw_outcome.strip():
        errors.append(f"PERF-09: candidate record[{idx}] for '{raw_device}' is missing explicit 'outcome'")
        outcome = ""
    else:
        outcome = raw_outcome.strip().lower()
        if outcome not in PASSING_OUTCOMES:
            errors.append(
                f"PERF-09: candidate record[{idx}] for '{raw_device}' has non-passing outcome '{outcome}'"
            )

    metric = str(rec.get("metric") or "").strip()
    if not metric:
        errors.append(f"PERF-09: candidate record[{idx}] for '{raw_device}' is missing required 'metric'")
        budget_entry = None
    else:
        budget_entry = lookup_metric_budget(budgets, raw_device, metric)
        if budget_entry is None:
            errors.append(f"PERF-09: candidate record[{idx}] for '{raw_device}' names unknown metric '{metric}'")

    raw_value = rec.get("value")
    if not is_number(raw_value) or float(raw_value) < 0:
        errors.append(f"PERF-09: candidate record[{idx}] for '{raw_device}' requires non-negative numeric 'value'")
    elif budget_entry is not None and outcome in PASSING_OUTCOMES:
        errors.extend(
            check_metric_against_budget(
                label=f"candidate record[{idx}] for '{raw_device}'",
                metric=metric,
                value=float(raw_value),
                baseline_val=rec.get("baseline_value"),
                outcome=outcome,
                budget_entry=budget_entry,
            )
        )

    peak_mib = rec.get("peak_mib")
    if peak_mib is not None:
        cap_mib = DEVICE_CAP_MIB[raw_device]
        if not is_number(peak_mib) or float(peak_mib) < 0:
            errors.append(f"PERF-09: candidate record[{idx}] for '{raw_device}' has invalid peak_mib {peak_mib!r}")
        elif float(peak_mib) > cap_mib:
            errors.append(
                f"PERF-09: candidate record[{idx}] for '{raw_device}' peak_mib {peak_mib} exceeds hard cap {cap_mib} MiB"
            )
    return (raw_device if not errors else None), errors


def _evaluate_docs_only_scope(
    root: Path,
    *,
    base: str | None,
    head: str,
    include_worktree: bool = True,
) -> tuple[bool, list[str]]:
    """Determine P09 docs-only / pre-app scope exclusively via tools/repo affected (Task 009)."""
    selection, errs = compute_affected_for_repo(
        root,
        base=base,
        head=head,
        include_worktree=include_worktree if base is None else False,
    )
    if errs or selection is None:
        # When --base is omitted (e.g., local repo without origin/main), fall through to full check
        # only for missing default merge base; propagate OWN-01 / graph / explicit --base errors.
        if base is None and errs and all("missing merge base" in err.lower() for err in errs):
            return False, []
        return False, errs or ["PERF-09: affected-change selection failed"]
    return selection.docs_only, []


def _attach_live_baseline(
    data: dict[str, Any],
    history_records: list[LoadedRecord],
    main_record_paths: frozenset[str] | None,
) -> dict[str, Any]:
    dev = str(data.get("device_class") or "").strip()
    if data.get("baseline_record") is not None or dev not in REQUIRED_FLOOR_DEVICE_NAMES:
        return data
    matched_base = select_device_baseline(
        history_records,
        device_class=dev,
        os_version=data.get("os_version"),
        tool_versions=data.get("tool_versions"),
        workload=str(data.get("workload") or "").strip(),
        allowed_rel_paths=main_record_paths,
    )
    if matched_base is None:
        return data
    base_map = {
        str(v.get("metric")).strip(): float(v["value"])
        for v in matched_base.data.get("values", [])
        if isinstance(v, dict) and is_number(v.get("value"))
    }
    enriched_vals: list[Any] = []
    for val_item in data.get("values", []):
        if isinstance(val_item, dict):
            copy_val = dict(val_item)
            m_name = str(copy_val.get("metric") or "").strip()
            if m_name in base_map and copy_val.get("baseline_record") is None:
                copy_val["baseline_record"] = matched_base.rel_path
                copy_val["baseline_value"] = base_map[m_name]
            enriched_vals.append(copy_val)
        else:
            enriched_vals.append(val_item)
    return {**data, "baseline_record": matched_base.rel_path, "values": enriched_vals}


def _evaluate_live_ci_records(
    root: Path,
    *,
    budgets: dict[str, Any],
    records_path: Path,
    required_devices: tuple[str, ...],
    enforce_regression_budget: bool = False,
    head: str = "HEAD",
    include_worktree: bool = True,
) -> tuple[list[str], list[str], int, set[str]]:
    loaded, load_errs = load_measurement_records(records_path, root)
    errors: list[str] = [*load_errs]
    notices: list[str] = []
    seen_devices: set[str] = set()

    history_dir = root / MEASUREMENTS_DIR_REL
    history_records, _ = load_measurement_records(history_dir, root) if history_dir.is_dir() else ([], [])
    records_by_path = {item.rel_path: item for item in history_records}
    main_paths = main_history_record_paths(root)
    expected_tree_hash: str | None = None
    if any("values" in item.data for item in loaded):
        expected_tree_hash, tree_err = compute_code_tree_hash(root, ref=head, include_worktree=False)
        if tree_err:
            errors.append(tree_err)

    for idx, item in enumerate(loaded):
        if "values" in item.data:
            enriched = LoadedRecord(
                rel_path=item.rel_path,
                data=_attach_live_baseline(item.data, history_records, main_paths),
            )
            parsed_dev, rec_errs = validate_structured_record(
                enriched,
                budgets=budgets,
                records_by_path=records_by_path,
                root=root,
                require_cause_on_threshold=False,
                enforce_regression_budget=enforce_regression_budget,
            )
            if expected_tree_hash is not None:
                rec_tree = str(enriched.data.get("code_tree_hash") or "").strip()
                if rec_tree != expected_tree_hash:
                    rec_errs.append(
                        f"PERF-09: live CI record '{item.rel_path}' code_tree_hash '{rec_tree}' "
                        f"does not match current code_tree_hash '{expected_tree_hash}'"
                    )
            outcome = str(enriched.data.get("outcome") or "").strip().lower()
            if outcome in ("blocked", "none"):
                rec_errs.append(f"PERF-09: '{item.rel_path}' has blocked/none outcome '{outcome}'")
            elif enforce_regression_budget and outcome not in PASSING_OUTCOMES:
                rec_errs.append(f"PERF-09: '{item.rel_path}' has non-passing outcome '{outcome}'")
            if not enforce_regression_budget:
                notices.extend(collect_informational_regressions(enriched, budgets))
            errors.extend(rec_errs)
            if parsed_dev is not None and not rec_errs:
                seen_devices.add(parsed_dev)
        else:
            parsed_dev, rec_errs = _validate_legacy_flat_record(item.data, idx, budgets)
            errors.extend(rec_errs)
            if parsed_dev is not None:
                seen_devices.add(parsed_dev)

    for req_dev in required_devices:
        if req_dev not in seen_devices:
            errors.append(
                f"PERF-09: missing required device row '{req_dev}' in candidate record set '{records_path.name}'"
            )
    return errors, notices, len(loaded), seen_devices


def _check_committed_history_mode(
    root: Path,
    *,
    budgets: dict[str, Any],
    required_devices: tuple[str, ...],
    base: str | None,
    head: str,
    include_worktree: bool,
) -> PerformanceCheckResult:
    docs_only, scope_errs = _evaluate_docs_only_scope(
        root, base=base, head=head, include_worktree=include_worktree
    )
    if scope_errs:
        return PerformanceCheckResult(tuple(scope_errs), "", 0, (), "fail")
    if docs_only:
        return PerformanceCheckResult(
            errors=(),
            summary="PERF-09: not-applicable (docs-only change; no device runs required, ADR-0064)",
            records_validated=0,
            devices_seen=(),
            status="not-applicable",
        )

    errors: list[str] = []
    added_records: set[str] | None = None
    merge_base, mb_err = resolve_merge_base(root, base=base, head=head, gate_id="PERF-09")
    if base is not None and (mb_err or merge_base is None):
        return PerformanceCheckResult((mb_err or "PERF-09: failed to resolve --base",), "", 0, (), "fail")
    if merge_base is not None:
        added_records, append_errs = check_append_only_evidence(
            root, merge_base=merge_base, head=head, include_worktree=include_worktree
        )
        errors.extend(append_errs)

    errors.extend(validate_profiles_dir(root))
    measurements_dir = root / MEASUREMENTS_DIR_REL
    if not measurements_dir.is_dir():
        for req_dev in required_devices:
            errors.append(
                f"PERF-09: missing required device '{req_dev}' (directory '{MEASUREMENTS_DIR_REL.as_posix()}' missing)"
            )
        return PerformanceCheckResult(tuple(errors), "", 0, (), "fail")

    loaded, load_errs = load_measurement_records(measurements_dir, root)
    errors.extend(load_errs)
    records_by_path = {item.rel_path: item for item in loaded}

    for item in loaded:
        require_cause = added_records is None or item.rel_path in added_records
        _, rec_errs = validate_structured_record(
            item,
            budgets=budgets,
            records_by_path=records_by_path,
            root=root,
            require_cause_on_threshold=require_cause,
            enforce_regression_budget=False,
        )
        errors.extend(rec_errs)

    expected_tree_hash, tree_err = compute_code_tree_hash(root, ref=head, include_worktree=include_worktree)
    if tree_err or expected_tree_hash is None:
        errors.append(tree_err or "PERF-09: failed to compute code tree hash")
        return PerformanceCheckResult(tuple(errors), "", len(loaded), (), "fail")

    main_paths = main_history_record_paths(root)
    seen_devices: set[str] = set()
    informational_notices: list[str] = []
    for req_dev in required_devices:
        dev_records = [item for item in loaded if str(item.data.get("device_class") or "").strip() == req_dev]
        if not dev_records:
            errors.append(
                f"PERF-09: missing required committed measurement record for device '{req_dev}' in "
                f"'{MEASUREMENTS_DIR_REL.as_posix()}/'"
            )
            continue

        workloads = sorted(
            {str(item.data.get("workload") or "").strip() for item in dev_records if item.data.get("workload")}
        )
        for workload in workloads:
            wl_records = [r for r in dev_records if str(r.data.get("workload") or "").strip() == workload]
            exact_records = [
                r for r in wl_records if str(r.data.get("code_tree_hash") or "").strip() == expected_tree_hash
            ]
            if not exact_records:
                errors.append(
                    f"PERF-09: device '{req_dev}' workload '{workload}' has no committed record matching "
                    f"current code_tree_hash '{expected_tree_hash}' (existing records are for other code)"
                )
                continue

            exact_records.sort(key=record_sort_key)
            newest = exact_records[-1]
            newest_outcome = str(newest.data.get("outcome") or "").strip().lower()
            if newest_outcome in ("blocked", "none"):
                errors.append(
                    f"PERF-09: newest record '{newest.rel_path}' for device '{req_dev}' workload '{workload}' "
                    f"has blocked/none outcome '{newest_outcome}'"
                )

            earlier_pool = [r for r in loaded if record_sort_key(r) < record_sort_key(newest)]
            expected_base = select_device_baseline(
                earlier_pool,
                device_class=req_dev,
                os_version=newest.data.get("os_version"),
                tool_versions=newest.data.get("tool_versions"),
                workload=workload,
                exclude_rel_path=newest.rel_path,
                allowed_rel_paths=main_paths,
            )
            declared_base = newest.data.get("baseline_record")
            if expected_base is not None:
                norm_declared = normalize_rel_path(str(declared_base).strip()) if declared_base else ""
                if not norm_declared:
                    errors.append(
                        f"PERF-09: newest record '{newest.rel_path}' for '{req_dev}' omits baseline_record "
                        f"despite matching accepted baseline '{expected_base.rel_path}'"
                    )
                elif norm_declared != normalize_rel_path(expected_base.rel_path):
                    errors.append(
                        f"PERF-09: newest record '{newest.rel_path}' for '{req_dev}' compares against "
                        f"'{norm_declared}' instead of expected accepted main baseline '{expected_base.rel_path}'"
                    )

            # ADR-0073: R1 slowdown deltas past max_regression_pct are informational (non-blocking)
            # once cause is recorded; merge-blocking regression enforcement moves to R2 PERF-R2-01.
            _, newest_budget_errs = validate_structured_record(
                newest,
                budgets=budgets,
                records_by_path=records_by_path,
                root=root,
                require_cause_on_threshold=True,
                enforce_regression_budget=False,
            )
            informational_notices.extend(collect_informational_regressions(newest, budgets))
            for err in newest_budget_errs:
                if err not in errors:
                    errors.append(err)
            if not newest_budget_errs and newest_outcome not in ("blocked", "none"):
                seen_devices.add(req_dev)

    if errors:
        return PerformanceCheckResult(tuple(errors), "", len(loaded), tuple(sorted(seen_devices)), "fail")
    summary = (
        f"PERF-09: OK (mode=committed-history, records={len(loaded)}, "
        f"devices={','.join(sorted(seen_devices))}, code_tree_hash={expected_tree_hash[:19]}...)"
    )
    if informational_notices:
        summary = summary + "\n" + "\n".join(informational_notices)
    return PerformanceCheckResult(
        errors=(),
        summary=summary,
        records_validated=len(loaded),
        devices_seen=tuple(sorted(seen_devices)),
        status="pass",
    )


def check_r1_performance(
    root: Path,
    *,
    records_path: Path | None = None,
    device_class: str | None = None,
    payload_path: Path | None = None,
    require_records: bool = False,
    live_ci: bool = False,
    check_committed_history: bool = False,
    base: str | None = None,
    head: str = "HEAD",
    include_worktree: bool = True,
) -> PerformanceCheckResult:
    """Validate R1 budgets, memory ledger (PERF-03), and live/committed device history (PERF-09)."""
    if live_ci and check_committed_history:
        return PerformanceCheckResult(
            ("PERF-09: --live-ci and --check-committed-history are mutually exclusive modes",),
            "",
            0,
            (),
            "fail",
        )
    budgets, budget_errs = validate_budgets(root)
    ledger_errs = validate_memory_ledger(root)
    errors: list[str] = [*budget_errs, *ledger_errs]

    if device_class is not None and device_class not in REQUIRED_FLOOR_DEVICE_NAMES:
        errors.append(
            f"PERF-09: invalid DEVICE_CLASS '{device_class}' "
            f"(expected one of {', '.join(REQUIRED_FLOOR_DEVICE_NAMES)})"
        )
    if payload_path is not None:
        errors.append(
            "PERF-09: sealed release PAYLOAD validation is activated in task P17/063 "
            "(not implemented in R1 bootstrap)"
        )

    r1_required_devices = (
        (device_class,) if device_class in REQUIRED_FLOOR_DEVICE_NAMES else R1_REQUIRED_PERF_DEVICES
    )
    legacy_required_devices = (
        (device_class,) if device_class in REQUIRED_FLOOR_DEVICE_NAMES else REQUIRED_FLOOR_DEVICE_NAMES
    )
    if errors or budgets is None:
        return PerformanceCheckResult(tuple(errors), "", 0, (), "fail")

    if check_committed_history:
        return _check_committed_history_mode(
            root,
            budgets=budgets,
            required_devices=r1_required_devices,
            base=base,
            head=head,
            include_worktree=include_worktree,
        )

    if live_ci or records_path is not None:
        if base is not None:
            docs_only, scope_errs = _evaluate_docs_only_scope(
                root, base=base, head=head, include_worktree=False
            )
            if scope_errs:
                return PerformanceCheckResult(tuple(scope_errs), "", 0, (), "fail")
            if docs_only:
                return PerformanceCheckResult(
                    errors=(),
                    summary="PERF-09: not-applicable (docs-only change; no device runs required, ADR-0064)",
                    records_validated=0,
                    devices_seen=(),
                    status="not-applicable",
                )
        target_records = records_path or (root / LIVE_CI_DEFAULT_DIR_REL)
        live_required = r1_required_devices if live_ci else legacy_required_devices
        live_errs, live_notices, count, seen = _evaluate_live_ci_records(
            root,
            budgets=budgets,
            records_path=target_records,
            required_devices=live_required,
            enforce_regression_budget=not live_ci,
            head=head,
            include_worktree=include_worktree,
        )
        if live_errs:
            return PerformanceCheckResult(tuple(live_errs), "", count, tuple(sorted(seen)), "fail")
        live_summary = (
            f"PERF-09: OK (mode=live-ci, records={count}, devices={','.join(sorted(seen))}, "
            "budgets+ledger+distribution verified)"
        )
        if live_notices:
            live_summary = live_summary + "\n" + "\n".join(live_notices)
        return PerformanceCheckResult(
            errors=(),
            summary=live_summary,
            records_validated=count,
            devices_seen=tuple(sorted(seen)),
            status="pass",
        )

    hygiene_errs = validate_profiles_dir(root)
    measurements_dir = root / MEASUREMENTS_DIR_REL
    loaded: list[LoadedRecord] = []
    seen_devices: set[str] = set()
    if measurements_dir.is_dir():
        loaded, load_errs = load_measurement_records(measurements_dir, root)
        hygiene_errs.extend(load_errs)
        records_by_path = {item.rel_path: item for item in loaded}
        for item in loaded:
            dev, rec_errs = validate_structured_record(
                item,
                budgets=budgets,
                records_by_path=records_by_path,
                root=root,
                require_cause_on_threshold=True,
                enforce_regression_budget=False,
            )
            hygiene_errs.extend(rec_errs)
            if dev is not None:
                seen_devices.add(dev)
        if require_records or loaded:
            for req_dev in r1_required_devices:
                if req_dev not in seen_devices:
                    hygiene_errs.append(
                        f"PERF-09: missing required device row '{req_dev}' in '{MEASUREMENTS_DIR_REL.as_posix()}/'"
                    )
    elif require_records:
        for req_dev in r1_required_devices:
            hygiene_errs.append(f"PERF-09: missing required device row '{req_dev}' (no candidate record set provided)")

    if hygiene_errs:
        return PerformanceCheckResult(tuple(hygiene_errs), "", len(loaded), tuple(sorted(seen_devices)), "fail")
    return PerformanceCheckResult(
        errors=(),
        summary=(
            f"PERF-09: OK (records={len(loaded)}, devices={','.join(sorted(seen_devices)) or 'none'}, "
            "budgets+ledger+distribution+history-hygiene verified)"
        ),
        records_validated=len(loaded),
        devices_seen=tuple(sorted(seen_devices)),
        status="pass",
    )
