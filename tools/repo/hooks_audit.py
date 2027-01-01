"""Audit git hooks and GitHub Actions workflows for make-target delegation (GEN-01, P14)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from .device_lab import check_ci_device_lab_jobs
from .git_ops import list_index_files, read_staged_blobs_batch
from .governance import check_hygiene_pin_parity
from .ownership import load_module_registry
from .policy import PROTECTED_PATHS_REL, load_policy_config

MAKEFILE_TARGET_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)\s*:")
PINNED_USES_RE = re.compile(r"^([^@\s]+)@[0-9a-f]{40}$")
ALLOWED_STEP_USES_REPOS: frozenset[str] = frozenset(
    {
        "actions/cache",
        "actions/checkout",
        "actions/upload-artifact",
        "actions/download-artifact",
        "actions/setup-node",
        "astral-sh/setup-uv",
        "pnpm/action-setup",
    }
)
ALLOWED_STEP_USES_PREFIX = "bajor/github-workflows/"
ALLOWED_SHELLS: frozenset[str] = frozenset({"bash", "sh"})
ALLOWED_WORKFLOW_ENV_KEYS: frozenset[str] = frozenset(
    {
        "UNPOLAR_RELEASE",
        "UNPOLAR_TIER",
        "EVENT_NAME",
        "REF_NAME",
        "BEFORE_SHA",
        "BASE_SHA",
        "PLAN_BASE_SHA",
        "COMMIT",
        "NEEDS_JSON",
        "PLAN_JSON",
        "POLICY_JSON",
    }
)
VERIFICATION_HISTORY_PREFIX = "verification/history/"
CI_WORKFLOW_REL = ".github/workflows/ci.yml"
ADVISORY_CONTINUE_ON_ERROR_JOBS: frozenset[tuple[str, str]] = frozenset(
    {(".github/workflows/nightly.yml", "nightly-mutation-swift")}
)
SHARED_HYGIENE_RE = re.compile(r"^bajor/github-workflows/\.github/workflows/hygiene\.yml@[0-9a-f]{40}$")
FORBIDDEN_HOOK_TARGETS: frozenset[str] = frozenset({"check-r1-performance", "visual-check", "check-perf-reports"})
FORBIDDEN_CI_E2E_RE = re.compile(
    r"\b(?:npx\s+(?:--no-install\s+)?e2e|pnpm\s+(?:exec|dlx)\s+e2e|make\s+check-e2e(?:-[a-z0-9_-]+)?)\b",
    re.IGNORECASE,
)
PRE_PUSH_HOOK_REL = ".githooks/pre-push"
HOOK_ALLOWED_BOILERPLATE: tuple[re.Pattern[str], ...] = (
    re.compile(r"^set\s+-[euo]+(?:\s+pipefail)?$"),
    re.compile(r'^REPO_ROOT="\$\(git rev-parse --show-toplevel\)"$'),
    re.compile(r'^if \[ "\$\(git config --get core\.hooksPath 2>/dev/null \|\| true\)" = "\.githooks" \]; then$'),
    re.compile(r'^echo "ERROR:.*core\.hooksPath.*" >&2$'),
    re.compile(r"^exit 1$"),
    re.compile(r"^fi$"),
    re.compile(r'^cd "\$REPO_ROOT"$'),
    re.compile(r'^if \[ "\$\{UNPOLAR_HOOK_NO_CHAIN:-0\}" != "1" \]; then$'),
    re.compile(r'^GIT_COMMON_PATH="\$\(git rev-parse --git-common-dir\)"$'),
    re.compile(r'^COMMON_HOOK="\$GIT_COMMON_PATH/hooks/pre-push"$'),
    re.compile(r'^if \[ -x "\$COMMON_HOOK" \] && grep -q \'\^# Entire CLI hooks\' "\$COMMON_HOOK" 2>/dev/null; then$'),
    re.compile(r'^exec "\$COMMON_HOOK" "\$@"$'),
)
SHELL_CONTROL_LINES: tuple[re.Pattern[str], ...] = (
    re.compile(r"^if\s+\[\s+-[nz]\s+\"\$[A-Za-z_][A-Za-z0-9_]*\"\s+\];\s+then$"),
    re.compile(r"^else$"),
    re.compile(r"^fi$"),
    re.compile(r"^base_ref=\"\$\{PLAN_BASE_SHA:-origin/main\}\"$"),
)
POLICY_APPROVAL_LINE = 'echo "Protected-path change approved by maintainer."'
POLICY_APPROVAL_ENV = "protected-paths"
POLICY_APPROVAL_IF = "needs.policy-gate.outputs.needs_maintainer_approval == 'true'"
DUPLICATE_POLICY_KEY_RE = re.compile(
    r"(?m)^\s*(?:protected_paths|verification_skills|protected_registry_fields)\s*[:=]"
)
ALLOWED_UV_SYNC_LINES: frozenset[str] = frozenset(
    {
        "uv sync --frozen --no-install-project",
        "uv sync --frozen --no-install-project --link-mode=copy",
    }
)
STRICT_MAKE_LINE_RE = re.compile(
    r"^make\s+([A-Za-z0-9][A-Za-z0-9_.-]*)"
    r"(?:\s+(?:STAGED|BASE_SHA|BEFORE_SHA|EVENT_NAME|REF_NAME|COMMIT|DEVICE_CLASS|INSTALL_ACTIONLINT|MODULE|LANG|MODULE_LANG|FORMAT|PROP_BUDGET|MODE|PAYLOAD|RESULTS_DIR|REUSE_RESULTS|REGISTRY|CHECK_COMMITTED_HISTORY|LIVE_CI|ENFORCE_REGRESSIONS|REQUIRE_EXPLORATORY|RECORDS)="
    r'(?:[A-Za-z0-9_./:-]*|"\$[A-Za-z_][A-Za-z0-9_]*"|"\$\{[A-Za-z_][A-Za-z0-9_]*\}"))*$'
)
ARTIFACT_UPLOAD_PREFIX = "build/"


def _load_makefile_targets(text: str) -> set[str]:
    targets: set[str] = set()
    for line in text.splitlines():
        match = MAKEFILE_TARGET_RE.match(line)
        if match is not None and not match.group(1).startswith("."):
            targets.add(match.group(1))
    return targets


def _extract_make_target(stripped_line: str) -> str | None:
    """Match strictly anchored `make <target> [ALLOWED_VAR=SAFE_VALUE ...]` with zero shell metacharacters."""
    match = STRICT_MAKE_LINE_RE.match(stripped_line)
    return match.group(1) if match is not None else None


def _is_allowed_hook_boilerplate(stripped: str) -> bool:
    return any(pattern.match(stripped) is not None for pattern in HOOK_ALLOWED_BOILERPLATE)


def _audit_single_hook(rel_path: str, text: str, make_targets: set[str]) -> list[str]:
    errors: list[str] = []
    invoked_targets: set[str] = set()
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or _is_allowed_hook_boilerplate(stripped):
            continue
        target = _extract_make_target(stripped)
        if target is None:
            errors.append(
                f"GEN-01: {rel_path}:{lineno}: hook contains inline check logic ('{stripped}'); "
                "delegate checks to a make target"
            )
            continue
        invoked_targets.add(target)
        if target in FORBIDDEN_HOOK_TARGETS:
            errors.append(f"GEN-01: {rel_path}:{lineno}: hook invokes excluded ADR-0064 target 'make {target}'")
        elif target not in make_targets:
            errors.append(f"GEN-01: {rel_path}:{lineno}: hook invokes undefined make target '{target}'")
    if not invoked_targets:
        errors.append(f"GEN-01: {rel_path}: hook invokes no make target")
    if rel_path == PRE_PUSH_HOOK_REL and "check-e2e" in make_targets and "check-e2e" not in invoked_targets:
        errors.append(
            f"GEN-01: {rel_path}: pre-push hook must delegate local E2E gate SMK-02 via 'make check-e2e' (ADR-0079)"
        )
    return errors


def _is_allowed_workflow_run_line(job_id: str, stripped: str, make_targets: set[str]) -> str | None:
    if FORBIDDEN_CI_E2E_RE.search(stripped):
        return (
            f"invokes local-only SMK-02 E2E check ('{stripped}'); "
            "SMK-02 (make check-e2e / npx e2e) is Stage P local pre-push only and forbidden in CI (ADR-0079)"
        )
    if any(pattern.match(stripped) is not None for pattern in SHELL_CONTROL_LINES):
        return None
    if stripped in ALLOWED_UV_SYNC_LINES:
        return None
    if job_id == "policy-approval" and stripped == POLICY_APPROVAL_LINE:
        return None
    target = _extract_make_target(stripped)
    if target is not None:
        if target not in make_targets:
            return f"invokes undefined make target '{target}'"
        return None
    return f"contains inline check logic ('{stripped}'); delegate checks to a make target"


def _check_shell_value(rel_path: str, scope: str, shell: Any) -> list[str]:
    if shell is None:
        return []
    if not isinstance(shell, str) or shell.strip() not in ALLOWED_SHELLS:
        msg = f"GEN-01: {rel_path}: {scope} uses disallowed shell '{shell}'; only plain 'bash' or 'sh' is permitted"
        return [msg]
    return []


def _check_env_mapping(rel_path: str, scope: str, env_map: Any) -> list[str]:
    if env_map is None:
        return []
    if not isinstance(env_map, dict):
        return [f"GEN-01: {rel_path}: {scope} env must be a mapping"]
    errors: list[str] = []
    for key in env_map:
        key_str = str(key)
        if key_str not in ALLOWED_WORKFLOW_ENV_KEYS:
            errors.append(f"GEN-01: {rel_path}: {scope} sets non-allowlisted env key '{key_str}'")
    return errors


def _check_continue_on_error(rel_path: str, scope: str, value: Any) -> list[str]:
    if value is None or value is False:
        return []
    return [f"GEN-01: {rel_path}: {scope} sets continue-on-error={value!r} on a blocking gate"]


def _audit_workflow_step(
    rel_path: str,
    job_id: str,
    step: Any,
    make_targets: set[str],
) -> list[str]:
    if not isinstance(step, dict):
        return [f"GEN-01: {rel_path}: job '{job_id}' contains malformed step"]
    errors: list[str] = []
    step_name = str(step.get("name") or step.get("uses") or "unnamed")
    scope = f"job '{job_id}' step '{step_name}'"
    errors.extend(_check_continue_on_error(rel_path, scope, step.get("continue-on-error")))
    errors.extend(_check_shell_value(rel_path, scope, step.get("shell")))
    errors.extend(_check_env_mapping(rel_path, scope, step.get("env")))
    uses = step.get("uses")
    if isinstance(uses, str):
        uses_match = PINNED_USES_RE.match(uses.strip())
        if uses_match is None:
            errors.append(f"GEN-01: {rel_path}: job '{job_id}' step '{step_name}' uses unpinned action '{uses}'")
        else:
            repo = uses_match.group(1)
            if repo not in ALLOWED_STEP_USES_REPOS and not repo.startswith(ALLOWED_STEP_USES_PREFIX):
                errors.append(
                    f"GEN-01: {rel_path}: job '{job_id}' step '{step_name}' uses non-allowlisted action '{uses}'"
                )
    run_cmd = step.get("run")
    if not isinstance(run_cmd, str):
        return errors
    for raw_line in run_cmd.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        problem = _is_allowed_workflow_run_line(job_id, stripped, make_targets)
        if problem is not None:
            errors.append(f"GEN-01: {rel_path}: job '{job_id}' step '{step_name}' {problem}")
    return errors


def _job_run_lines(job: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    steps = job.get("steps", [])
    if not isinstance(steps, list):
        return lines
    for step in steps:
        if isinstance(step, dict) and isinstance(step.get("run"), str):
            lines.extend(line.strip() for line in step["run"].splitlines() if line.strip())
    return lines


def _has_exact_commit_env(job: dict[str, Any]) -> bool:
    steps = job.get("steps", [])
    return isinstance(steps, list) and any(
        isinstance(step, dict)
        and isinstance(step.get("env"), dict)
        and step["env"].get("COMMIT") == "${{ github.sha }}"
        for step in steps
    )


def _audit_evidence_job(rel_path: str, jobs: dict[str, Any], job_id: str, target_name: str) -> list[str]:
    job = jobs.get(job_id)
    if not isinstance(job, dict):
        return [f"GEN-01: {rel_path}: missing required evidence job '{job_id}'"]
    errors: list[str] = []
    if job.get("if") is not None:
        errors.append(f"GEN-01: {rel_path}: required evidence job '{job_id}' must run unconditionally")
    run_lines = _job_run_lines(job)
    if not any(_extract_make_target(line) == target_name for line in run_lines):
        errors.append(f"GEN-01: {rel_path}: job '{job_id}' must invoke 'make {target_name}'")
    if job_id == "check-behavioral-coverage" and not (
        any('COMMIT="$COMMIT"' in line for line in run_lines) and _has_exact_commit_env(job)
    ):
        errors.append(
            f"GEN-01: {rel_path}: job '{job_id}' must verify exact commit via "
            'env COMMIT="${{ github.sha }}" and COMMIT="$COMMIT"'
        )
    return errors


def _audit_ci_gate_needs(rel_path: str, jobs: dict[str, Any]) -> list[str]:
    ci_gate_job = jobs.get("ci-gate")
    if not isinstance(ci_gate_job, dict):
        return [f"GEN-01: {rel_path}: missing required aggregate job 'ci-gate'"]
    raw_needs = ci_gate_job.get("needs", [])
    needs_set = set(raw_needs) if isinstance(raw_needs, list) else set()
    expected_needs = {str(job_id) for job_id in jobs if str(job_id) != "ci-gate"}
    missing = sorted(expected_needs - needs_set)
    if not missing:
        return []
    return [f"GEN-01: {rel_path}: job 'ci-gate' is missing needs entries: {', '.join(missing)}"]


def _audit_ci_evidence_requirements(rel_path: str, jobs: dict[str, Any]) -> list[str]:
    if rel_path != CI_WORKFLOW_REL:
        return []
    return [
        *_audit_evidence_job(rel_path, jobs, "check-changelog", "check-changelog"),
        *_audit_evidence_job(rel_path, jobs, "check-behavioral-coverage", "check-behavioral-coverage"),
        *_audit_evidence_job(rel_path, jobs, "check-traceability", "check-traceability"),
        *check_ci_device_lab_jobs(rel_path, jobs),
        *_audit_ci_gate_needs(rel_path, jobs),
    ]


def _compile_module_path_patterns(module_paths: tuple[str, ...]) -> list[tuple[str, re.Pattern[str]]]:
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for mod_path in sorted(set(module_paths)):
        if "/" in mod_path:
            regex = re.compile(rf"(?<![A-Za-z0-9_./-]){re.escape(mod_path)}(?:/|(?![A-Za-z0-9_.-]))")
        else:
            regex = re.compile(rf"(?<![A-Za-z0-9_./-]){re.escape(mod_path)}/")
        patterns.append((mod_path, regex))
    return patterns


def _iter_workflow_value_strings(value: Any, *, key_name: str = "") -> list[str]:
    if isinstance(value, str):
        if key_name == "path" and value.strip().startswith(ARTIFACT_UPLOAD_PREFIX):
            return []
        return [value]
    if isinstance(value, list):
        items: list[str] = []
        for elem in value:
            items.extend(_iter_workflow_value_strings(elem, key_name=key_name))
        return items
    if isinstance(value, dict):
        items = []
        for k, v in value.items():
            items.extend(_iter_workflow_value_strings(v, key_name=str(k)))
        return items
    return []


def _audit_ci_triggers_and_plan(rel_path: str, doc: dict[str, Any], jobs: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    triggers = doc.get("on") if "on" in doc else doc.get(True)
    if isinstance(triggers, dict):
        for trig_name, trig_cfg in triggers.items():
            if not isinstance(trig_cfg, dict):
                continue
            for bad_key in ("paths", "paths-ignore"):
                if bad_key in trig_cfg:
                    errors.append(
                        f"GEN-01: {rel_path}: trigger '{trig_name}' defines handwritten '{bad_key}' filter; "
                        "module selection must come only from tools/repo affected"
                    )
    plan_job = jobs.get("plan")
    if not isinstance(plan_job, dict) or not any(
        _extract_make_target(line) == "plan" for line in _job_run_lines(plan_job)
    ):
        errors.append(f"GEN-01: {rel_path}: job 'plan' must delegate affected selection to 'make plan'")
    return errors


def _collect_job_step_texts(job_id: str, job: dict[str, Any]) -> list[tuple[str, str]]:
    texts: list[tuple[str, str]] = []
    if isinstance(job.get("if"), str):
        texts.append((f"job '{job_id}' if", job["if"]))
    texts.extend((f"job '{job_id}' env", text) for text in _iter_workflow_value_strings(job.get("env")))
    steps = job.get("steps", [])
    if not isinstance(steps, list):
        return texts
    for step in steps:
        if not isinstance(step, dict):
            continue
        step_name = str(step.get("name") or step.get("uses") or "unnamed")
        scope = f"job '{job_id}' step '{step_name}'"
        for field in ("if", "run", "with", "env"):
            texts.extend(
                (f"{scope} {field}", text) for text in _iter_workflow_value_strings(step.get(field), key_name=field)
            )
    return texts


def _audit_ci_selection_single_source(
    rel_path: str,
    doc: dict[str, Any],
    jobs: dict[str, Any],
    module_paths: tuple[str, ...],
) -> list[str]:
    """Enforce Task 009 A2: no handwritten module path lists in CI; selection comes from make plan."""
    if rel_path != CI_WORKFLOW_REL:
        return []
    errors = _audit_ci_triggers_and_plan(rel_path, doc, jobs)
    path_patterns = _compile_module_path_patterns(module_paths)
    for job_id, job in jobs.items():
        if not isinstance(job, dict):
            continue
        for scope, text in _collect_job_step_texts(str(job_id), job):
            for mod_path, regex in path_patterns:
                if regex.search(text):
                    errors.append(
                        f"GEN-01: {rel_path}: {scope} holds handwritten module path '{mod_path}'; "
                        "module selection must come only from structured tools/repo affected outputs"
                    )
                    break
    return errors


def _find_policy_gate_step_id(gate_job: dict[str, Any]) -> tuple[bool, str | None]:
    steps = gate_job.get("steps")
    if not isinstance(steps, list):
        return False, None
    for step in steps:
        if not isinstance(step, dict) or not isinstance(step.get("run"), str):
            continue
        lines = [line.strip() for line in step["run"].splitlines() if line.strip()]
        if any(_extract_make_target(line) == "policy-gate" for line in lines):
            raw_id = step.get("id")
            step_id = raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else None
            return True, step_id
    return False, None


def _strip_gh_expr_wrapper(expr: str) -> str:
    trimmed = expr.strip()
    if trimmed.startswith("${{") and trimmed.endswith("}}"):
        return trimmed[3:-2].strip()
    return trimmed


def _audit_policy_gate_job(rel_path: str, jobs: dict[str, Any]) -> list[str]:
    gate_job = jobs.get("policy-gate")
    if not isinstance(gate_job, dict):
        return [f"POL-01: {rel_path}: missing required job 'policy-gate'"]
    errors: list[str] = []
    if gate_job.get("if") is not None:
        errors.append(f"POL-01: {rel_path}: job 'policy-gate' must run unconditionally")
    found_step, step_id = _find_policy_gate_step_id(gate_job)
    if not found_step:
        errors.append(f"POL-01: {rel_path}: job 'policy-gate' must invoke 'make policy-gate'")
    elif step_id is None:
        errors.append(f"POL-01: {rel_path}: job 'policy-gate' step running 'make policy-gate' must set an 'id'")
    outputs = gate_job.get("outputs")
    raw_out = outputs.get("needs_maintainer_approval") if isinstance(outputs, dict) else None
    if not isinstance(raw_out, str) or not step_id:
        errors.append(f"POL-01: {rel_path}: job 'policy-gate' must expose output 'needs_maintainer_approval'")
    else:
        expected_re = re.compile(
            rf"^\$\{{\{{\s*steps\.{re.escape(step_id)}\.outputs\.needs_maintainer_approval\s*\}}\}}$"
        )
        if expected_re.fullmatch(raw_out.strip()) is None:
            errors.append(
                f"POL-01: {rel_path}: job 'policy-gate' output 'needs_maintainer_approval' must bind to steps.{step_id}.outputs.needs_maintainer_approval"
            )
    return errors


def _audit_policy_approval_job(rel_path: str, jobs: dict[str, Any]) -> list[str]:
    approval_job = jobs.get("policy-approval")
    if not isinstance(approval_job, dict):
        return [f"POL-01: {rel_path}: missing required job 'policy-approval'"]
    errors: list[str] = []
    raw_needs = approval_job.get("needs")
    needs_list = [raw_needs] if isinstance(raw_needs, str) else (raw_needs if isinstance(raw_needs, list) else [])
    if "policy-gate" not in needs_list:
        errors.append(f"POL-01: {rel_path}: job 'policy-approval' must depend on 'policy-gate'")
    normalized_cond = _strip_gh_expr_wrapper(str(approval_job.get("if") or ""))
    if normalized_cond != POLICY_APPROVAL_IF:
        errors.append(f"POL-01: {rel_path}: job 'policy-approval' must gate strictly on '{POLICY_APPROVAL_IF}'")
    env_cfg = approval_job.get("environment")
    env_name = env_cfg.get("name") if isinstance(env_cfg, dict) else env_cfg
    if env_name != POLICY_APPROVAL_ENV:
        errors.append(f"POL-01: {rel_path}: job 'policy-approval' must target environment '{POLICY_APPROVAL_ENV}'")
    return errors


def _audit_ci_policy_single_source(
    rel_path: str,
    text: str,
    jobs: dict[str, Any],
    protected_patterns: tuple[str, ...],
) -> list[str]:
    """Enforce Task 013 A1: CI runs policy-gate/policy-approval and never hardcodes protected patterns."""
    if rel_path != CI_WORKFLOW_REL:
        return []
    errors = [*_audit_policy_gate_job(rel_path, jobs), *_audit_policy_approval_job(rel_path, jobs)]
    if DUPLICATE_POLICY_KEY_RE.search(text):
        errors.append(
            f"POL-01: {rel_path}: hardcodes policy pattern list; read {PROTECTED_PATHS_REL.as_posix()} via make policy-gate"
        )
    for pat in protected_patterns:
        regex = re.compile(rf"(?<![A-Za-z0-9_./-]){re.escape(pat)}(?![A-Za-z0-9_./-])")
        if regex.search(text):
            errors.append(
                f"POL-01: {rel_path}: hardcodes protected pattern '{pat}'; "
                f"read {PROTECTED_PATHS_REL.as_posix()} via make policy-gate"
            )
    return errors


def _audit_single_workflow(
    rel_path: str,
    text: str,
    make_targets: set[str],
    *,
    module_paths: tuple[str, ...] = (),
    protected_patterns: tuple[str, ...] = (),
) -> list[str]:
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        return [f"GEN-01: {rel_path}: invalid workflow YAML ({exc})"]
    if not isinstance(doc, dict):
        return [f"GEN-01: {rel_path}: workflow root must be a YAML mapping"]
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return [f"GEN-01: {rel_path}: workflow defines no jobs"]

    errors: list[str] = []
    errors.extend(_check_env_mapping(rel_path, "workflow", doc.get("env")))
    wf_defaults = doc.get("defaults")
    if isinstance(wf_defaults, dict) and isinstance(wf_defaults.get("run"), dict):
        errors.extend(_check_shell_value(rel_path, "workflow defaults.run", wf_defaults["run"].get("shell")))
    for job_id, job in jobs.items():
        if not isinstance(job, dict):
            continue
        runs_on = job.get("runs-on")
        runs_on_items = [runs_on] if isinstance(runs_on, str) else (runs_on if isinstance(runs_on, list) else [])
        if any(str(label).strip().lower() == "self-hosted" for label in runs_on_items):
            errors.append(
                f"GEN-01: {rel_path}: job '{job_id}' uses forbidden self-hosted runner "
                "(ADR-0092 requires GitHub-hosted runners only)"
            )
        if not ((rel_path, str(job_id)) in ADVISORY_CONTINUE_ON_ERROR_JOBS and job.get("continue-on-error") is True):
            errors.extend(_check_continue_on_error(rel_path, f"job '{job_id}'", job.get("continue-on-error")))
        errors.extend(_check_env_mapping(rel_path, f"job '{job_id}'", job.get("env")))
        job_defaults = job.get("defaults")
        if isinstance(job_defaults, dict) and isinstance(job_defaults.get("run"), dict):
            errors.extend(
                _check_shell_value(rel_path, f"job '{job_id}' defaults.run", job_defaults["run"].get("shell"))
            )
        job_uses = job.get("uses")
        if isinstance(job_uses, str):
            if not SHARED_HYGIENE_RE.match(job_uses.strip()):
                errors.append(
                    f"GEN-01: {rel_path}: job '{job_id}' reusable workflow '{job_uses}' is not the pinned "
                    "bajor/github-workflows hygiene check"
                )
            elif "check-hygiene" not in make_targets:
                errors.append(f"GEN-01: {rel_path}: job '{job_id}' lacks local make target 'check-hygiene'")
            continue
        steps = job.get("steps", [])
        if isinstance(steps, list):
            for step in steps:
                errors.extend(_audit_workflow_step(rel_path, str(job_id), step, make_targets))
    errors.extend(_audit_ci_evidence_requirements(rel_path, jobs))
    errors.extend(_audit_ci_selection_single_source(rel_path, doc, jobs, module_paths))
    errors.extend(_audit_ci_policy_single_source(rel_path, text, jobs, protected_patterns))
    return errors


def _find_verification_history_files(root: Path, *, staged: bool) -> list[str]:
    if staged:
        return sorted(p for p in list_index_files(root) if p.startswith(VERIFICATION_HISTORY_PREFIX))
    history_dir = root / "verification" / "history"
    if not history_dir.is_dir():
        return []
    return sorted(p.relative_to(root).as_posix() for p in history_dir.rglob("*") if p.is_file())


def _load_staged_audit_inputs(root: Path) -> tuple[str | None, dict[str, str], dict[str, str]]:
    index_files = sorted(list_index_files(root))
    hook_paths = [p for p in index_files if p.startswith(".githooks/") and not Path(p).name.startswith(".")]
    wf_paths = [p for p in index_files if p.startswith(".github/workflows/") and p.lower().endswith((".yml", ".yaml"))]
    blobs = read_staged_blobs_batch(root, ["Makefile", *hook_paths, *wf_paths])
    makefile_raw = blobs.get("Makefile")
    makefile_text = makefile_raw.decode("utf-8", errors="replace") if makefile_raw is not None else None
    hooks = {p: blobs[p].decode("utf-8", errors="replace") for p in hook_paths if p in blobs}
    workflows = {p: blobs[p].decode("utf-8", errors="replace") for p in wf_paths if p in blobs}
    return makefile_text, hooks, workflows


def _load_worktree_audit_inputs(root: Path) -> tuple[str | None, dict[str, str], dict[str, str]]:
    makefile_path = root / "Makefile"
    makefile_text = makefile_path.read_text(encoding="utf-8", errors="replace") if makefile_path.is_file() else None
    hooks_dir = root / ".githooks"
    hooks = (
        {
            p.relative_to(root).as_posix(): p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(hooks_dir.iterdir())
            if p.is_file() and not p.name.startswith(".")
        }
        if hooks_dir.is_dir()
        else {}
    )
    wf_dir = root / ".github" / "workflows"
    workflows = (
        {
            p.relative_to(root).as_posix(): p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml")))
            if p.is_file()
        }
        if wf_dir.is_dir()
        else {}
    )
    return makefile_text, hooks, workflows


def check_hooks_and_ci(
    root: Path,
    *,
    staged: bool = False,
) -> tuple[list[str], dict[str, int]]:
    """Verify hooks and CI workflows delegate all checks to Makefile targets or pinned shared checks."""
    makefile_text, hooks, workflows = _load_staged_audit_inputs(root) if staged else _load_worktree_audit_inputs(root)
    if makefile_text is None:
        return ["GEN-01: Makefile is missing at repository root"], {}
    make_targets = _load_makefile_targets(makefile_text)
    if not hooks:
        return ["GEN-01: no hook scripts found under .githooks/"], {}
    if not workflows:
        return ["GEN-01: no workflow files found under .github/workflows/"], {}

    errors: list[str] = []
    for history_rel in _find_verification_history_files(root, staged=staged):
        errors.append(f"GEN-01: {history_rel}: standalone verification-history files are forbidden (ADR-0064)")
    registry, reg_errs = load_module_registry(root, staged=staged)
    module_paths = tuple(mod.path for mod in registry.modules) if not reg_errs and registry is not None else ()
    policy_cfg, policy_errs = load_policy_config(root, staged=staged)
    protected_patterns = policy_cfg.all_protected_patterns if not policy_errs and policy_cfg is not None else ()
    for rel_path, text in sorted(hooks.items()):
        errors.extend(_audit_single_hook(rel_path, text, make_targets))
    has_e2e_config = ("e2e.config.ts" in list_index_files(root)) if staged else (root / "e2e.config.ts").is_file()
    if has_e2e_config:
        if "check-e2e" not in make_targets:
            errors.append("GEN-01: Makefile: missing required SMK-02 target 'check-e2e' (ADR-0079)")
        if PRE_PUSH_HOOK_REL not in hooks:
            errors.append(
                f"GEN-01: {PRE_PUSH_HOOK_REL}: missing required pre-push hook delegating 'make check-e2e' (ADR-0079)"
            )
    for rel_path, text in sorted(workflows.items()):
        errors.extend(
            _audit_single_workflow(
                rel_path,
                text,
                make_targets,
                module_paths=module_paths,
                protected_patterns=protected_patterns,
            )
        )
    if CI_WORKFLOW_REL in workflows:
        errors.extend(check_hygiene_pin_parity(root, staged=staged))

    return errors, {
        "hooks_checked": len(hooks),
        "workflows_checked": len(workflows),
        "make_targets": len(make_targets),
    }
