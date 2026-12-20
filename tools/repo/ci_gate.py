"""Evaluate aggregate GitHub Actions ci-gate status from job needs/outputs (GEN-01, P14)."""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .apple_verify import PROJECT_SPEC_REL, XCODEPROJ_REL
from .device_lab import REQUIRED_FLOOR_DEVICES, device_lab_job_id
from .git_ops import normalize_rel_path, run_git
from .hooks_audit import CI_WORKFLOW_REL

UNCONDITIONAL_JOBS: tuple[str, ...] = (
    "plan",
    "check-fast-portable",
    "check-changelog",
    "check-behavioral-coverage",
    "check-traceability",
    "hygiene",
    "policy-gate",
)
DEVICE_LAB_JOBS: tuple[str, ...] = tuple(device_lab_job_id(device) for device in REQUIRED_FLOOR_DEVICES)
SCRUBBED_HOOK_ENV_VARS: tuple[str, ...] = (
    "BASE_SHA",
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "STAGED",
)


def staged_apple_paths_require_check(staged_paths: Sequence[str]) -> bool:
    """Return True if any staged path affects Apple targets, project spec, or CI workflow."""
    project_spec = PROJECT_SPEC_REL.as_posix()
    xcodeproj_prefix = f"{XCODEPROJ_REL.as_posix()}/"
    for raw in staged_paths:
        norm = normalize_rel_path(raw)
        if norm.startswith(("platform/apple/", xcodeproj_prefix)) or norm in (project_spec, CI_WORKFLOW_REL):
            return True
    return False


def git_hook_scrub_vars(root: Path) -> tuple[str, ...]:
    """Return Git local hook env vars plus Make/hook vars to scrub before running xcodebuild."""
    proc = run_git(root, ["rev-parse", "--local-env-vars"], check=False)
    git_vars = [line.strip() for line in proc.stdout.decode("utf-8", errors="replace").splitlines() if line.strip()]
    return tuple(dict.fromkeys([*git_vars, *SCRUBBED_HOOK_ENV_VARS]))


def _parse_json_object(name: str, raw: str | None) -> tuple[dict[str, Any] | None, str | None]:
    if not raw or not raw.strip():
        return None, f"ci-gate failed: required environment variable {name} is missing or empty"
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, f"ci-gate failed: {name} is invalid JSON ({exc})"
    if not isinstance(parsed, dict):
        return None, f"ci-gate failed: {name} must decode to a JSON object"
    return parsed, None


def _require_job_success(needs: dict[str, Any], job_id: str, reason: str) -> str | None:
    info = needs.get(job_id)
    result = info.get("result") if isinstance(info, dict) else None
    if result == "success":
        return None
    return f"ci-gate failed: {reason} `{job_id}` had result `{result}`"


def evaluate_ci_gate(
    *,
    needs: dict[str, Any],
    plan_outputs: dict[str, Any],
    policy_outputs: dict[str, Any],
) -> list[str]:
    """Return errors if any required or selected GitHub Actions job failed or was skipped."""
    bad = {
        job: info.get("result")
        for job, info in needs.items()
        if not isinstance(info, dict) or info.get("result") not in ("success", "skipped")
    }
    if bad:
        return [f"ci-gate failed: {bad}"]

    required: list[tuple[str, str]] = [(job_id, "unconditional job") for job_id in UNCONDITIONAL_JOBS]
    if policy_outputs.get("needs_maintainer_approval") == "true":
        required.append(("policy-approval", "protected-path approval required but"))
    if plan_outputs.get("run_actionlint") == "true":
        required.append(("actionlint", "selected job"))
    if "check-behavioral-evidence" in needs and plan_outputs.get("run_behavioral_evidence") == "true":
        required.append(("check-behavioral-evidence", "selected evidence fan-in job"))
    for job_id in sorted(needs):
        for suffix in ("-ts", "-python"):
            if job_id.endswith(suffix):
                mod_id = job_id[: -len(suffix)]
                flag = f"run_{mod_id.replace('-', '_')}"
                if plan_outputs.get(flag) == "true":
                    required.append((job_id, f"selected module job ({flag}=true)"))
    # Advisory R1 macos-26 jobs (check-fast-swift, *-swift, check-apple) skip cleanly when
    # not dispatched on PR/push (CI-R2-01); any failure when manually run is still caught by `bad`.
    if plan_outputs.get("run_device_lab") == "true":
        required.extend((job_id, "selected device-lab job") for job_id in DEVICE_LAB_JOBS)

    return [err for job_id, reason in required if (err := _require_job_success(needs, job_id, reason)) is not None]


def run_ci_gate_from_env() -> list[str]:
    """Read NEEDS_JSON, PLAN_JSON, and POLICY_JSON from environment and evaluate ci-gate."""
    needs, err_needs = _parse_json_object("NEEDS_JSON", os.environ.get("NEEDS_JSON"))
    plan, err_plan = _parse_json_object("PLAN_JSON", os.environ.get("PLAN_JSON"))
    policy, err_policy = _parse_json_object("POLICY_JSON", os.environ.get("POLICY_JSON"))
    parse_errors = [err for err in (err_needs, err_plan, err_policy) if err is not None]
    if parse_errors or needs is None or plan is None or policy is None:
        return parse_errors
    return evaluate_ci_gate(needs=needs, plan_outputs=plan, policy_outputs=policy)
