"""R1 performance budget, memory ledger (PERF-03), and candidate record validation (PERF-09, Task 018)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeGuard

import yaml

from .device_lab import FloorDevice

MIB_BYTES = 1_048_576
PERF_DIR = Path("perf")
BUDGETS_REL = PERF_DIR / "budgets.yaml"
LEDGER_REL = PERF_DIR / "memory-ledger.yaml"
MEASUREMENTS_DIR_REL = Path("performance/measurements")
REQUIRED_FLOOR_DEVICE_NAMES: tuple[str, ...] = (
    FloorDevice.FLOOR_MOBILE.value,
    FloorDevice.FLOOR_MAC.value,
)
EXPECTED_DISTRIBUTION: dict[str, Any] = {
    "in_app_device_check": "none",
    "ios_required_device_capabilities": ["iphone-performance-gaming-tier"],
    "macos_architectures": ["arm64"],
    "deployment_target": {"ios": "26.0", "ipados": "26.0", "macos": "26.0"},
}
PASSING_OUTCOMES: frozenset[str] = frozenset({"pass", "baseline"})
PROFILE_CAPS_MIB: dict[str, tuple[str, int]] = {
    "ios-decision": ("peak_handler_footprint_mib", 124),
    "macos-decision": ("peak_service_footprint_mib", 730),
}
DEVICE_CAP_MIB: dict[str, int] = {
    FloorDevice.FLOOR_MOBILE.value: 124,
    FloorDevice.FLOOR_MAC.value: 730,
}


@dataclass(frozen=True)
class PerformanceCheckResult:
    """Structured result of running PERF-03 / PERF-09 validation."""

    errors: tuple[str, ...]
    summary: str
    records_validated: int
    devices_seen: tuple[str, ...]


def _is_number(val: Any) -> TypeGuard[int | float]:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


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
        if not _is_number(reg) or reg <= 0:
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


def _parse_record_payload(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    try:
        raw_text = path.read_text(encoding="utf-8")
        loaded: Any = json.loads(raw_text) if path.suffix.lower() == ".json" else yaml.safe_load(raw_text)
    except (OSError, json.JSONDecodeError, yaml.YAMLError) as exc:
        return [], [f"PERF-09: failed to parse candidate record file '{path.name}': {exc}"]
    if isinstance(loaded, list):
        items = loaded
    elif isinstance(loaded, dict) and isinstance(loaded.get("records"), list):
        items = loaded["records"]
    elif isinstance(loaded, dict):
        items = [loaded]
    else:
        return [], [f"PERF-09: candidate record file '{path.name}' must contain a record object or list"]

    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for idx, item in enumerate(items):
        if isinstance(item, dict):
            records.append(item)
        else:
            errors.append(f"PERF-09: '{path.name}' record[{idx}] must be an object")
    return records, errors


def _load_candidate_records(records_path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    if not records_path.exists():
        return [], [f"PERF-09: candidate records path '{records_path}' does not exist"]
    files: list[Path]
    if records_path.is_file():
        files = [records_path]
    else:
        files = sorted(
            p
            for p in records_path.rglob("*")
            if p.is_file() and p.suffix.lower() in (".json", ".yaml", ".yml")
        )
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    for file_path in files:
        parsed, file_errs = _parse_record_payload(file_path)
        records.extend(parsed)
        errors.extend(file_errs)
    return records, errors


def _lookup_metric_budget(budgets: dict[str, Any], device_class: str, metric: str) -> dict[str, Any] | None:
    budgets_map = budgets.get("budgets")
    if isinstance(budgets_map, dict):
        dev_map = budgets_map.get(device_class)
        if isinstance(dev_map, dict) and isinstance(dev_map.get(metric), dict):
            return dev_map[metric]
    bt = budgets.get("bootstrap_tolerances")
    if isinstance(bt, dict):
        bt_map = bt.get("launch_idle")
        if isinstance(bt_map, dict) and isinstance(bt_map.get(metric), dict):
            return bt_map[metric]
    return None


def _validate_metric_budget(
    rec: dict[str, Any],
    idx: int,
    device_class: str,
    metric: str,
    value: float,
    outcome: str,
    budget_entry: dict[str, Any],
) -> list[str]:
    errors: list[str] = []
    max_val = budget_entry.get("max")
    max_reg = budget_entry.get("max_regression_pct")
    max_num: float | None = float(max_val) if _is_number(max_val) else None
    reg_num: float | None = float(max_reg) if _is_number(max_reg) else None

    if max_num is None and reg_num is None:
        null_msg = (
            f"PERF-09: candidate record[{idx}] for '{device_class}' metric '{metric}' "
            "references a null budget (section 29.8)"
        )
        return [null_msg]

    if max_num is not None and value > max_num:
        errors.append(
            f"PERF-09: candidate record[{idx}] for '{device_class}' metric '{metric}' "
            f"value {value} exceeds max {max_num}"
        )

    if outcome == "baseline":
        return errors

    baseline_val = rec.get("baseline_value")
    if reg_num is not None:
        if baseline_val is None:
            if max_num is None:
                errors.append(
                    f"PERF-09: candidate record[{idx}] for '{device_class}' metric '{metric}' "
                    "requires numeric 'baseline_value' to evaluate max_regression_pct against a null absolute max"
                )
        elif not _is_number(baseline_val) or float(baseline_val) <= 0:
            errors.append(
                f"PERF-09: candidate record[{idx}] for '{device_class}' metric '{metric}' "
                f"has invalid baseline_value {baseline_val!r}"
            )
        else:
            computed_reg_pct = ((value - float(baseline_val)) / float(baseline_val)) * 100.0
            if computed_reg_pct > reg_num:
                errors.append(
                    f"PERF-09: candidate record[{idx}] for '{device_class}' metric '{metric}' "
                    f"computed regression {computed_reg_pct:.2f}% exceeds max_regression_pct {reg_num}%"
                )
    return errors


def _validate_single_record(
    rec: dict[str, Any],
    idx: int,
    budgets: dict[str, Any],
) -> tuple[str | None, list[str]]:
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
        budget_entry = _lookup_metric_budget(budgets, raw_device, metric)
        if budget_entry is None:
            errors.append(
                f"PERF-09: candidate record[{idx}] for '{raw_device}' names unknown metric '{metric}'"
            )

    raw_value = rec.get("value")
    if not _is_number(raw_value) or float(raw_value) < 0:
        errors.append(
            f"PERF-09: candidate record[{idx}] for '{raw_device}' requires non-negative numeric 'value'"
        )
    elif budget_entry is not None and outcome in PASSING_OUTCOMES:
        errors.extend(
            _validate_metric_budget(rec, idx, raw_device, metric, float(raw_value), outcome, budget_entry)
        )

    peak_mib = rec.get("peak_mib")
    if peak_mib is not None:
        cap_mib = DEVICE_CAP_MIB[raw_device]
        if not _is_number(peak_mib) or float(peak_mib) < 0:
            errors.append(f"PERF-09: candidate record[{idx}] for '{raw_device}' has invalid peak_mib {peak_mib!r}")
        elif float(peak_mib) > cap_mib:
            errors.append(
                f"PERF-09: candidate record[{idx}] for '{raw_device}' peak_mib {peak_mib} exceeds hard cap {cap_mib} MiB"
            )

    return (raw_device if not errors else None), errors


def check_r1_performance(
    root: Path,
    *,
    records_path: Path | None = None,
    device_class: str | None = None,
    payload_path: Path | None = None,
    require_records: bool = False,
) -> PerformanceCheckResult:
    """Validate R1 budgets, memory ledger, and candidate device records (PERF-03, PERF-09)."""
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
            "(not implemented in task 018 skeleton)"
        )

    required_devices = (
        (device_class,)
        if device_class in REQUIRED_FLOOR_DEVICE_NAMES
        else REQUIRED_FLOOR_DEVICE_NAMES
    )

    effective_records_path = records_path
    if effective_records_path is None:
        default_measurements = root / MEASUREMENTS_DIR_REL
        if default_measurements.is_dir():
            effective_records_path = default_measurements

    if effective_records_path is None:
        if require_records:
            for req_dev in required_devices:
                errors.append(f"PERF-09: missing required device row '{req_dev}' (no candidate record set provided)")
        if errors:
            return PerformanceCheckResult(tuple(errors), "", 0, ())
        return PerformanceCheckResult(
            errors=(),
            summary=(
                "PERF-09: budgets, memory ledger (PERF-03), and distribution settings (DEV-01) OK "
                "(no candidate record set supplied; physical floor-mobile + floor-mac baselines captured in P09)"
            ),
            records_validated=0,
            devices_seen=(),
        )

    records, load_errs = _load_candidate_records(effective_records_path)
    errors.extend(load_errs)
    seen_devices: set[str] = set()
    budget_map = budgets or {}
    for idx, rec in enumerate(records):
        dev, rec_errs = _validate_single_record(rec, idx, budget_map)
        errors.extend(rec_errs)
        if dev is not None:
            seen_devices.add(dev)

    for req_dev in required_devices:
        if req_dev not in seen_devices:
            errors.append(
                f"PERF-09: missing required device row '{req_dev}' in candidate record set "
                f"'{effective_records_path.name}'"
            )

    if errors:
        return PerformanceCheckResult(tuple(errors), "", len(records), tuple(sorted(seen_devices)))
    return PerformanceCheckResult(
        errors=(),
        summary=(
            f"PERF-09: OK (records={len(records)}, devices={','.join(sorted(seen_devices))}, "
            "budgets+ledger+distribution verified)"
        ),
        records_validated=len(records),
        devices_seen=tuple(sorted(seen_devices)),
    )
