"""Evaluate aggregate GitHub Actions ci-gate status from job needs/outputs (GEN-01, P14)."""

from __future__ import annotations

import json
import os
from typing import Any

UNCONDITIONAL_JOBS: tuple[str, ...] = (
    "plan",
    "check-fast-portable",
    "check-changelog",
    "check-behavioral-coverage",
    "hygiene",
    "policy-gate",
)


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

    errors: list[str] = []
    for required_job in UNCONDITIONAL_JOBS:
        info = needs.get(required_job)
        result = info.get("result") if isinstance(info, dict) else None
        if result != "success":
            errors.append(
                f"ci-gate failed: unconditional job `{required_job}` had result `{result}`"
            )

    if policy_outputs.get("needs_maintainer_approval") == "true":
        approval = needs.get("policy-approval")
        approval_result = approval.get("result") if isinstance(approval, dict) else None
        if approval_result != "success":
            errors.append(
                "ci-gate failed: protected-path approval required but "
                f"`policy-approval` had result `{approval_result}`"
            )

    if plan_outputs.get("run_actionlint") == "true":
        lint_info = needs.get("actionlint")
        lint_result = lint_info.get("result") if isinstance(lint_info, dict) else None
        if lint_result != "success":
            errors.append(
                f"ci-gate failed: selected job `actionlint` had result `{lint_result}`"
            )

    return errors


def run_ci_gate_from_env() -> list[str]:
    """Read NEEDS_JSON, PLAN_JSON, and POLICY_JSON from environment and evaluate ci-gate."""
    needs, err_needs = _parse_json_object("NEEDS_JSON", os.environ.get("NEEDS_JSON"))
    plan, err_plan = _parse_json_object("PLAN_JSON", os.environ.get("PLAN_JSON"))
    policy, err_policy = _parse_json_object("POLICY_JSON", os.environ.get("POLICY_JSON"))
    parse_errors = [err for err in (err_needs, err_plan, err_policy) if err is not None]
    if parse_errors or needs is None or plan is None or policy is None:
        return parse_errors
    return evaluate_ci_gate(needs=needs, plan_outputs=plan, policy_outputs=policy)
