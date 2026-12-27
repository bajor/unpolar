"""Device-lab workflow template generator, eligibility policy, and @device selector (P15, ADR-0064, ADR-0065)."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import yaml

from .affected import select_affected
from .behavioral_coverage import compute_affected_closure
from .behavioral_tags import ScopeTag, discover_tests_in_tree
from .git_ops import list_changed_files, list_diff_paths
from .ownership import ModuleRegistry, OwnerKind, classify_path, load_module_registry

# Local-only physical device execution behind tools/device-lock (ADR-0092; self-hosted runners 017b/017c withdrawn).
DEVICE_LAB_ENABLED = False
DEVICE_LOCK_CLI = "tools/device-lock"
DEVICE_LAB_PYTHON_BIN = ".venv/bin/python"
WORKLOADS_MANIFEST_REL = Path("perf/workloads.yaml")
PERF_EVIDENCE_JOB_ID = "check-r1-performance"
CHECKOUT_ACTION = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"
SETUP_UV_ACTION = "astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951"
UV_VERSION = "0.11.7"
PYTHON_VERSION = "3.12"
CI_PERF_EVIDENCE_NEEDS: tuple[str, ...] = (
    "plan",
    "check-fast-portable",
    "hygiene",
)


class FloorDevice(Enum):
    """Required physical floor devices for R1 device-lab execution (ADR-0065)."""

    FLOOR_MOBILE = "floor-mobile"
    FLOOR_MAC = "floor-mac"


REQUIRED_FLOOR_DEVICES: tuple[FloorDevice, ...] = (
    FloorDevice.FLOOR_MOBILE,
    FloorDevice.FLOOR_MAC,
)


class WorkflowSurface(Enum):
    """Workflow surfaces that own device-lab job templates."""

    CI = "ci"
    NIGHTLY = "nightly"
    RELEASE = "release"


@dataclass(frozen=True)
class DeviceLabEligibility:
    """Eligibility and activation decision for GitHub Actions device-lab jobs."""

    surface: WorkflowSurface
    eligible: bool
    enabled: bool
    run_device_lab: bool
    docs_only: bool
    reason: str


@dataclass(frozen=True)
class DeviceLabSelection:
    """Selected delivered workloads, @device tests, and lockfile-wrapped command."""

    device: FloorDevice
    surface: WorkflowSurface
    eligible: bool
    enabled: bool
    docs_only: bool
    affected_modules: tuple[str, ...]
    delivered_workloads: tuple[str, ...]
    device_tests: tuple[str, ...]
    lock_command: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize selection for CLI JSON output and test assertions."""
        return {
            "device": self.device.value,
            "surface": self.surface.value,
            "eligible": self.eligible,
            "enabled": self.enabled,
            "docs_only": self.docs_only,
            "affected_modules": list(self.affected_modules),
            "delivered_workloads": list(self.delivered_workloads),
            "device_tests": list(self.device_tests),
            "lock_command": self.lock_command,
            "reason": self.reason,
        }


def device_lab_job_id(device: FloorDevice) -> str:
    """Return canonical GitHub Actions job ID for a required floor device."""
    return f"device-lab-{device.value}"


def device_lab_runner_labels(device: FloorDevice) -> list[str]:
    """Return canonical self-hosted device-lab runner labels (section 24.3)."""
    return ["self-hosted", "macOS", "ARM64", "device-lab", device.value]


def device_lab_concurrency(device: FloorDevice) -> dict[str, Any]:
    """Return per-device GitHub Actions concurrency group settings."""
    return {
        "group": f"device-lab-{device.value}",
        "cancel-in-progress": False,
    }


def _normalize_branch_ref(ref_name: str) -> str:
    stripped = ref_name.strip()
    if stripped.startswith("refs/heads/"):
        return stripped[len("refs/heads/") :]
    return stripped


def _is_ci_device_lab_ref(ref_name: str) -> bool:
    branch = _normalize_branch_ref(ref_name)
    return branch == "main" or branch.startswith(("perf/", "bump/"))


RELEASE_TAG_RE = re.compile(r"^v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")


def is_release_tag_ref(ref_name: str) -> bool:
    """Return True only for semver release tags (`refs/tags/vX.Y.Z...` or bare `vX.Y.Z...`)."""
    stripped = ref_name.strip()
    if stripped.startswith("refs/heads/"):
        return False
    if stripped.startswith("refs/tags/"):
        stripped = stripped[len("refs/tags/") :]
    return bool(RELEASE_TAG_RE.fullmatch(stripped))


def _is_release_tag_ref(ref_name: str) -> bool:
    return is_release_tag_ref(ref_name)


def is_docs_only_change(changed_files: list[str], registry: ModuleRegistry) -> bool:
    """Return True when tools/repo/affected classifies changed_files as docs-only."""
    selection, errors = select_affected(changed_files, registry)
    if errors or selection is None:
        return False
    return selection.docs_only


def evaluate_device_lab_eligibility(
    *,
    surface: WorkflowSurface,
    event_name: str,
    ref_name: str,
    docs_only: bool,
    enabled: bool = DEVICE_LAB_ENABLED,
) -> DeviceLabEligibility:
    """Decide whether device-lab jobs are eligible and active for a workflow run."""
    normalized_event = event_name.strip()
    if docs_only:
        return DeviceLabEligibility(
            surface=surface,
            eligible=False,
            enabled=enabled,
            run_device_lab=False,
            docs_only=True,
            reason="docs-only changes never run device-lab checks (ADR-0064)",
        )
    eligible, reason = _surface_eligibility(surface, normalized_event, ref_name)
    return DeviceLabEligibility(
        surface=surface,
        eligible=eligible,
        enabled=enabled,
        run_device_lab=eligible and enabled,
        docs_only=False,
        reason=reason,
    )


def _surface_eligibility(
    surface: WorkflowSurface,
    event_name: str,
    ref_name: str,
) -> tuple[bool, str]:
    if surface is WorkflowSurface.CI:
        if event_name in ("pull_request", "pull_request_target"):
            return False, "pull_request runs hosted PR checks only (ADR-0064)"
        if event_name in ("push", "workflow_dispatch") and _is_ci_device_lab_ref(ref_name):
            return True, f"ci surface allows {ref_name} (main/perf/*/bump/*)"
        return False, f"ci surface excludes event='{event_name}' ref='{ref_name}'"
    if surface is WorkflowSurface.NIGHTLY:
        if event_name in ("schedule", "workflow_dispatch"):
            return True, f"nightly surface allows event='{event_name}'"
        return False, f"nightly surface excludes event='{event_name}'"
    if event_name == "workflow_dispatch" or (event_name == "push" and _is_release_tag_ref(ref_name)):
        return True, f"release surface allows event='{event_name}' ref='{ref_name}'"
    return False, f"release surface excludes event='{event_name}' ref='{ref_name}'"


def load_delivered_workloads(root: Path, device: FloorDevice) -> tuple[tuple[str, ...], list[str]]:
    """Load delivered workload IDs for a floor device from perf/workloads.yaml when present."""
    manifest_path = root / WORKLOADS_MANIFEST_REL
    if not manifest_path.is_file():
        return (), []
    try:
        loaded: Any = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        return (), [f"PERF-09: {WORKLOADS_MANIFEST_REL.as_posix()} failed to parse ({exc})"]
    if not isinstance(loaded, dict):
        return (), [f"PERF-09: {WORKLOADS_MANIFEST_REL.as_posix()} must be a YAML mapping"]
    raw_items = loaded.get("workloads", [])
    if not isinstance(raw_items, list):
        return (), [f"PERF-09: {WORKLOADS_MANIFEST_REL.as_posix()} 'workloads' must be a list"]
    workloads: list[str] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        if item.get("delivered") is not True:
            continue
        devices = item.get("devices")
        if isinstance(devices, list) and device.value not in devices:
            continue
        workload_id = str(item.get("id", "")).strip()
        if workload_id:
            workloads.append(workload_id)
    return tuple(sorted(dict.fromkeys(workloads))), []


def build_device_lab_lock_command(
    device: FloorDevice,
    *,
    workloads: tuple[str, ...] = (),
    device_tests: tuple[str, ...] = (),
    base_sha: str = "",
    commit: str = "",
) -> str:
    """Build canonical tools/device-lock wrapped command for delivered workloads and @device tests."""
    inner_parts: list[str] = [
        DEVICE_LAB_PYTHON_BIN,
        "tools/repo",
        "check-device-lab",
        "--locked",
        "--device",
        device.value,
    ]
    if base_sha:
        inner_parts.extend(["--base", base_sha])
    if commit:
        inner_parts.extend(["--commit", commit])
    for workload_id in workloads:
        inner_parts.extend(["--workload", workload_id])
    for test_id in device_tests:
        inner_parts.extend(["--device-test", test_id])
    inner_cmd = " ".join(shlex.quote(part) for part in inner_parts)
    return f"{DEVICE_LOCK_CLI} acquire --device {device.value} -- {inner_cmd}"


def _is_test_in_closure(
    file_path: str,
    registry: ModuleRegistry,
    affected_modules: frozenset[str],
    include_root: bool,
) -> bool:
    classification, _ = classify_path(file_path, registry)
    if classification is None:
        return True
    if classification.owner_kind is OwnerKind.ROOT:
        return include_root
    return classification.module_id in affected_modules


def _select_affected_device_tests(
    root: Path,
    registry: ModuleRegistry,
    affected_modules: frozenset[str],
    include_root: bool,
) -> tuple[tuple[str, ...], list[str]]:
    tests, parse_errs = discover_tests_in_tree(root)
    if parse_errs:
        return (), parse_errs
    selected = [
        test.test_id
        for test in tests
        if ScopeTag.DEVICE in test.scope_tags
        and _is_test_in_closure(test.file_path, registry, affected_modules, include_root)
    ]
    return tuple(sorted(dict.fromkeys(selected))), []


def _resolve_selection_changed_files(
    root: Path,
    *,
    base: str | None,
    head: str,
    changed_files: list[str] | None,
) -> list[str]:
    if changed_files is not None:
        return list(changed_files)
    if base:
        return list_diff_paths(root, base=base, head=head, include_deleted=True)
    return list_changed_files(root, include_deleted=True)


def select_device_lab_targets(
    root: Path,
    *,
    device: FloorDevice,
    surface: WorkflowSurface = WorkflowSurface.CI,
    event_name: str = "push",
    ref_name: str = "refs/heads/main",
    base: str | None = None,
    head: str = "HEAD",
    changed_files: list[str] | None = None,
    enabled: bool = DEVICE_LAB_ENABLED,
) -> tuple[DeviceLabSelection | None, list[str]]:
    """Select delivered workloads and affected @device tests for one required floor device."""
    registry, reg_errs = load_module_registry(root)
    if reg_errs or registry is None:
        return None, reg_errs
    resolved = _resolve_selection_changed_files(root, base=base, head=head, changed_files=changed_files)
    docs_only = is_docs_only_change(resolved, registry)
    eligibility = evaluate_device_lab_eligibility(
        surface=surface, event_name=event_name, ref_name=ref_name, docs_only=docs_only, enabled=enabled
    )
    if docs_only:
        return DeviceLabSelection(
            device=device,
            surface=surface,
            eligible=False,
            enabled=enabled,
            docs_only=True,
            affected_modules=("docs",),
            delivered_workloads=(),
            device_tests=(),
            lock_command="",
            reason=eligibility.reason,
        ), []

    affected_modules, include_root = compute_affected_closure(resolved, registry, [])
    workloads, wl_errs = load_delivered_workloads(root, device)
    device_tests, test_errs = _select_affected_device_tests(root, registry, affected_modules, include_root)
    if wl_errs or test_errs:
        return None, [*wl_errs, *test_errs]
    lock_cmd = build_device_lab_lock_command(
        device, workloads=workloads, device_tests=device_tests, base_sha=base or ""
    )
    return DeviceLabSelection(
        device=device,
        surface=surface,
        eligible=eligibility.eligible,
        enabled=enabled,
        docs_only=False,
        affected_modules=tuple(sorted(affected_modules)),
        delivered_workloads=workloads,
        device_tests=device_tests,
        lock_command=lock_cmd,
        reason=eligibility.reason,
    ), []


def _build_hosted_perf_evidence_job(*, surface: WorkflowSurface) -> dict[str, Any]:
    """Build portable GitHub-hosted ubuntu-latest PERF-09 evidence verification job (ADR-0092)."""
    steps: list[dict[str, Any]] = [
        {"uses": CHECKOUT_ACTION, "with": {"fetch-depth": 0}},
        {
            "uses": SETUP_UV_ACTION,
            "with": {"version": UV_VERSION, "python-version": PYTHON_VERSION, "enable-cache": True},
        },
        {"name": "Sync tooling environment", "run": "uv sync --frozen --no-install-project"},
    ]
    if surface is WorkflowSurface.CI:
        steps.extend(
            [
                {
                    "name": "Verify R1 performance budgets, workloads, and history hygiene (PERF-09)",
                    "if": "${{ needs.plan.outputs.run_perf_evidence != 'true' }}",
                    "run": "make check-r1-performance",
                },
                {
                    "name": "Verify committed R1 performance evidence freshness and verdicts (PERF-09)",
                    "if": "${{ needs.plan.outputs.run_perf_evidence == 'true' }}",
                    "env": {"PLAN_BASE_SHA": "${{ needs.plan.outputs.base_sha }}"},
                    "run": (
                        'if [ -n "$PLAN_BASE_SHA" ]; then\n'
                        '  make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA="$PLAN_BASE_SHA"\n'
                        "else\n"
                        "  make check-r1-performance CHECK_COMMITTED_HISTORY=1 BASE_SHA=\n"
                        "fi\n"
                    ),
                },
            ]
        )
        return {
            "name": "make check-r1-performance (PERF-09; hosted evidence verification)",
            "needs": list(CI_PERF_EVIDENCE_NEEDS),
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 10,
            "steps": steps,
        }
    steps.append(
        {
            "name": "Verify committed R1 performance evidence on nightly schedule (PERF-09)",
            "run": "make check-r1-performance CHECK_COMMITTED_HISTORY=1",
        }
    )
    return {
        "name": "nightly PERF-09 committed evidence verification (PERF-09)",
        "runs-on": "ubuntu-latest",
        "timeout-minutes": 10,
        "steps": steps,
    }


def generate_device_lab_jobs(
    *,
    surface: WorkflowSurface = WorkflowSurface.CI,
    enabled: bool = DEVICE_LAB_ENABLED,
) -> dict[str, dict[str, Any]]:
    """Generate GitHub-hosted PERF-09 evidence verification job (zero self-hosted runners, ADR-0092)."""
    _ = enabled
    return {PERF_EVIDENCE_JOB_ID: _build_hosted_perf_evidence_job(surface=surface)}


def _diff_hosted_perf_job(
    rel_path: str,
    job_id: str,
    actual: Any,
    expected_job: dict[str, Any],
) -> list[str]:
    if not isinstance(actual, dict):
        return [f"GEN-01: {rel_path}: missing required hosted PERF-09 evidence job '{job_id}'"]
    drifted = [
        field
        for field in ("needs", "runs-on", "timeout-minutes", "steps")
        if actual.get(field) != expected_job.get(field)
    ]
    return [
        f"GEN-01: {rel_path}: job '{job_id}' field '{field}' drifted from canonical tools/repo/device_lab.py template"
        for field in drifted
    ]


def check_ci_device_lab_jobs(
    rel_path: str,
    jobs: dict[str, Any],
    *,
    enabled: bool = DEVICE_LAB_ENABLED,
) -> list[str]:
    """Verify .github/workflows/ci.yml carries exact hosted PERF-09 evidence job with zero self-hosted runners."""
    expected = generate_device_lab_jobs(surface=WorkflowSurface.CI, enabled=enabled)
    errors: list[str] = []
    for job_id, expected_job in expected.items():
        errors.extend(_diff_hosted_perf_job(rel_path, job_id, jobs.get(job_id), expected_job))
    return errors


def run_device_lab(
    root: Path,
    *,
    device: FloorDevice,
    base: str | None = None,
    commit: str | None = None,
    workloads: tuple[str, ...] = (),
    device_tests: tuple[str, ...] = (),
    locked: bool = False,
    enabled: bool = DEVICE_LAB_ENABLED,
) -> tuple[int, list[str], str]:
    """Local physical-device runner behind tools/device-lock (ADR-0092)."""
    selection, errors = select_device_lab_targets(
        root,
        device=device,
        surface=WorkflowSurface.CI,
        base=base,
        enabled=enabled,
    )
    if errors or selection is None:
        return 1, errors, ""
    lock_path = root / DEVICE_LOCK_CLI
    if not locked and not lock_path.is_file():
        missing_lock_msg = (
            f"PERF-09: missing canonical OS lockfile wrapper '{DEVICE_LOCK_CLI}' "
            f"required before running '{device.value}' checks (ADR-0092)"
        )
        return 1, [missing_lock_msg], ""
    planned_workloads = workloads or selection.delivered_workloads
    if not planned_workloads:
        return 1, [f"PERF-09: no delivered workloads configured for '{device.value}' in perf/workloads.yaml"], ""

    from .perf_runner import run_physical_benchmark

    messages: list[str] = []
    for workload_id in planned_workloads:
        res = run_physical_benchmark(root, device=device, workload=workload_id)
        if res.exit_code != 0:
            return res.exit_code, [res.message], "\n".join(messages)
        messages.append(res.message)
    _ = commit, device_tests
    return 0, [], "\n".join(messages)
