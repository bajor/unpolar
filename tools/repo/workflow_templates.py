"""Pure GitHub Actions CI and Nightly workflow template builders and YAML renderer (Task 012)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import yaml

from .affected import module_output_key
from .device_lab import (
    CHECKOUT_ACTION,
    PYTHON_VERSION,
    SETUP_UV_ACTION,
    UV_VERSION,
    WorkflowSurface,
    generate_device_lab_jobs,
)
from .governance import GITHUB_WORKFLOWS_SHA, GITHUB_WORKFLOWS_TAG
from .mutation import REGISTERED_MUTATION_TARGETS
from .ownership import ModuleEntry, ModuleRegistry
from .release_cut import is_module_in_target_release

CACHE_ACTION = "actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9"
UPLOAD_ARTIFACT_ACTION = "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9"
DOWNLOAD_ARTIFACT_ACTION = "actions/download-artifact@37930b1c2abaa49bbe596cd826c3c89aef350131"
SETUP_NODE_ACTION = "actions/setup-node@249970729cb0ef3589644e2896645e5dc5ba9c38"
SETUP_PNPM_ACTION = "pnpm/action-setup@73e46992e05b19abd31f2f3c20e0e7370d762115"
HYGIENE_REUSABLE_ACTION = f"bajor/github-workflows/.github/workflows/hygiene.yml@{GITHUB_WORKFLOWS_SHA}"
NODE_VERSION = "24"

ACTION_VERSION_COMMENTS: dict[str, str] = {
    CACHE_ACTION: "v6.1.0",
    CHECKOUT_ACTION: "v7.0.1",
    SETUP_UV_ACTION: "v10.4.2",
    SETUP_NODE_ACTION: "v6",
    SETUP_PNPM_ACTION: "v6.1.1",
    UPLOAD_ARTIFACT_ACTION: "v7.0.2",
    DOWNLOAD_ARTIFACT_ACTION: "v7.0.0",
    HYGIENE_REUSABLE_ACTION: GITHUB_WORKFLOWS_TAG,
}

FOUNDATION_PORTABLE_GATES: tuple[str, ...] = (
    "GEN-01",
    "OWN-01",
    "REL-01",
    "SKL-01",
    "DOCS-01",
    "OSS-01",
    "LIC-01",
    "SEC-01",
    "PRIV-03",
    "FMT-01",
    "LINT-01",
    "SIZE-01",
    "DEP-01",
    "FREE-01",
    "PERF-03",
    "PERF-05",
    "BUDGET-03",
    "DEV-01",
    "PURE-01",
)
FOUNDATION_SWIFT_GATES: tuple[str, ...] = (
    "FMT-01",
    "LINT-01",
    "PURE-01",
    "PERF-05",
    "DEV-01",
)
POLICY_GATES: tuple[str, ...] = ("POL-01", "PKG-01", "SKL-02")


@dataclass(frozen=True)
class ModuleJobSpec:
    """One generated language-specific module check job."""

    job_id: str
    module_id: str
    language: str
    gates: tuple[str, ...]
    runner: str
    advisory: bool


def in_scope_modules(registry: ModuleRegistry) -> tuple[ModuleEntry, ...]:
    """Return modules admitted under registry.target_release in registry order."""
    return tuple(mod for mod in registry.modules if is_module_in_target_release(mod.release, registry.target_release))


def _uv_setup_steps(*, fetch_depth: int | None = None, with_ts: bool = False) -> list[dict[str, Any]]:
    checkout: dict[str, Any] = {"uses": CHECKOUT_ACTION}
    if fetch_depth is not None:
        checkout["with"] = {"fetch-depth": fetch_depth}
    steps: list[dict[str, Any]] = [
        checkout,
        {
            "uses": SETUP_UV_ACTION,
            "with": {
                "version": UV_VERSION,
                "python-version": PYTHON_VERSION,
                "enable-cache": True,
            },
        },
        {"name": "Sync tooling environment", "run": "uv sync --frozen --no-install-project"},
    ]
    if with_ts:
        steps.extend(
            [
                {"uses": SETUP_PNPM_ACTION},
                {
                    "uses": SETUP_NODE_ACTION,
                    "with": {"node-version": NODE_VERSION, "cache": "pnpm"},
                },
                {"name": "Sync TypeScript workspace dependencies", "run": "make sync-ts"},
            ]
        )
    return steps


def _macos_apple_tools_setup_steps() -> list[dict[str, Any]]:
    """Ensure swiftlint and xcodegen are installed on GitHub-hosted macOS runners via Makefile."""
    return [
        {
            "name": "Sync macOS Apple CLI tools (swiftlint, xcodegen)",
            "run": "make sync-macos-tools",
        },
    ]


def _bundled_models_setup_steps(*, from_plan: bool) -> list[dict[str, Any]]:
    """Restore GitHub Actions bundled-model cache and fetch/verify digest-pinned R1 default models (071a)."""
    cache_key = (
        "unpolar-bundled-models-${{ needs.plan.outputs.bundled_models_lock_sha256 }}"
        if from_plan
        else "unpolar-bundled-models-nightly-${{ github.sha }}"
    )
    return [
        {
            "name": "Restore bundled model cache (071a)",
            "uses": CACHE_ACTION,
            "with": {
                "path": "~/.cache/unpolar/bundled-models",
                "key": cache_key,
                "restore-keys": "unpolar-bundled-models-",
            },
        },
        {
            "name": "Fetch and verify pinned platform default models (MODEL-01, LIC-01)",
            "run": "make fetch-models",
        },
    ]


def _build_plan_job(module_jobs: tuple[ModuleJobSpec, ...]) -> dict[str, Any]:
    outputs: dict[str, str] = {
        "base_sha": "${{ steps.scope.outputs.base_sha }}",
        "diff_scoped": "${{ steps.scope.outputs.diff_scoped }}",
        "run_actionlint": "${{ steps.scope.outputs.run_actionlint }}",
        "run_apple": "${{ steps.scope.outputs.run_apple }}",
        "docs_only": "${{ steps.scope.outputs.docs_only }}",
        "root_set_changed": "${{ steps.scope.outputs.root_set_changed }}",
        "run_swift_checks": "${{ steps.scope.outputs.run_swift_checks }}",
        "run_product_closure": "${{ steps.scope.outputs.run_product_closure }}",
        "run_perf_closure": "${{ steps.scope.outputs.run_perf_closure }}",
        "run_behavioral_evidence": "${{ steps.scope.outputs.run_behavioral_evidence }}",
        "affected_modules": "${{ steps.scope.outputs.affected_modules }}",
        "affected_reasons": "${{ steps.scope.outputs.affected_reasons }}",
        "device_lab_eligible": "${{ steps.scope.outputs.device_lab_eligible }}",
        "device_lab_enabled": "${{ steps.scope.outputs.device_lab_enabled }}",
        "run_device_lab": "${{ steps.scope.outputs.run_device_lab }}",
        "run_perf_evidence": "${{ steps.scope.outputs.run_perf_evidence }}",
        "bundled_models_lock_sha256": "${{ steps.scope.outputs.bundled_models_lock_sha256 }}",
    }
    seen_mods: set[str] = set()
    for spec in module_jobs:
        if spec.module_id in seen_mods:
            continue
        seen_mods.add(spec.module_id)
        key = module_output_key(spec.module_id)
        outputs[key] = f"${{{{ steps.scope.outputs.{key} }}}}"
    return {
        "name": "plan affected scope",
        "runs-on": "ubuntu-latest",
        "timeout-minutes": 5,
        "outputs": outputs,
        "steps": [
            *_uv_setup_steps(fetch_depth=0),
            {
                "id": "scope",
                "name": "Compute fail-fast and diff-scoped CI plan",
                "env": {
                    "EVENT_NAME": "${{ github.event_name }}",
                    "REF_NAME": "${{ github.ref }}",
                    "BEFORE_SHA": "${{ github.event.before }}",
                    "BASE_SHA": "${{ github.event.pull_request.base.sha }}",
                },
                "run": 'make plan EVENT_NAME="$EVENT_NAME" REF_NAME="$REF_NAME" BEFORE_SHA="$BEFORE_SHA" BASE_SHA="$BASE_SHA"',
            },
        ],
    }


def _build_stage1_jobs(*, has_ts: bool) -> dict[str, dict[str, Any]]:
    portable_gates = " ".join(
        (*FOUNDATION_PORTABLE_GATES, "PERF-04", "PIN-01", "SITE-01") if has_ts else FOUNDATION_PORTABLE_GATES
    )
    policy_gates = " ".join(POLICY_GATES)
    return {
        "check-fast-portable": {
            "name": f"make check-fast-portable ({portable_gates})",
            "needs": ["plan"],
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 35,
            "steps": [
                *_uv_setup_steps(fetch_depth=0, with_ts=has_ts),
                {
                    "name": "Run portable foundation checks and tests",
                    "env": {
                        "PLAN_BASE_SHA": "${{ needs.plan.outputs.diff_scoped == 'true' && needs.plan.outputs.base_sha || '' }}",
                    },
                    "run": (
                        'if [ -n "$PLAN_BASE_SHA" ]; then\n'
                        '  make check-fast-portable BASE_SHA="$PLAN_BASE_SHA"\n'
                        "else\n"
                        "  make check-fast-portable BASE_SHA=\n"
                        "fi\n"
                    ),
                },
                *(
                    [
                        {
                            "name": "Verify remote @unpolar/sites release assets and main tag ancestry (PIN-01)",
                            "run": "make check-pins-remote",
                        }
                    ]
                    if has_ts
                    else []
                ),
                {
                    "name": "Upload exact-commit portable test results",
                    "uses": UPLOAD_ARTIFACT_ACTION,
                    "with": {
                        "name": "results-portable-${{ github.sha }}",
                        "path": "build/results/**/*",
                        "if-no-files-found": "error",
                    },
                },
            ],
        },
        "hygiene": {
            "name": "shared secrets and repo-hygiene (HYG-01)",
            "needs": ["plan"],
            "uses": HYGIENE_REUSABLE_ACTION,
            "with": {
                "base_sha": "${{ needs.plan.outputs.diff_scoped == 'true' && needs.plan.outputs.base_sha || '' }}",
            },
        },
        "policy-gate": {
            "name": f"policy gate ({policy_gates})",
            "needs": ["plan"],
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 5,
            "outputs": {
                "needs_maintainer_approval": "${{ steps.gate.outputs.needs_maintainer_approval }}",
            },
            "steps": [
                *_uv_setup_steps(fetch_depth=0),
                {
                    "id": "gate",
                    "name": "Evaluate protected paths from single authoritative file",
                    "env": {"PLAN_BASE_SHA": "${{ needs.plan.outputs.base_sha }}"},
                    "run": 'base_ref="${PLAN_BASE_SHA:-origin/main}"\nmake policy-gate BASE_SHA="$base_ref"\n',
                },
            ],
        },
        "policy-approval": {
            "name": f"maintainer approval for protected paths ({policy_gates})",
            "needs": ["policy-gate"],
            "if": "needs.policy-gate.outputs.needs_maintainer_approval == 'true'",
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 5,
            "environment": "protected-paths",
            "steps": [
                {
                    "name": "Record protected-path approval",
                    "run": 'echo "Protected-path change approved by maintainer."',
                },
            ],
        },
        "actionlint": {
            "name": "make check-workflows (GEN-01 actionlint)",
            "needs": ["plan"],
            "if": "needs.plan.outputs.run_actionlint == 'true'",
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 5,
            "steps": [
                *_uv_setup_steps(),
                {
                    "name": "Validate workflow YAML and actionlint via make target",
                    "run": "make check-workflows",
                },
            ],
        },
    }


def _build_stage2_evidence_jobs(*, has_ts: bool) -> dict[str, dict[str, Any]]:
    stage1_gate = ["plan", "check-fast-portable", "hygiene"]
    return {
        "check-changelog": {
            "name": "make check-changelog (CHG-01)",
            "needs": list(stage1_gate),
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 5,
            "steps": [
                *_uv_setup_steps(fetch_depth=0),
                {
                    "name": "Run component changelog gate",
                    "env": {"PLAN_BASE_SHA": "${{ needs.plan.outputs.base_sha }}"},
                    "run": (
                        'if [ -n "$PLAN_BASE_SHA" ]; then\n'
                        '  make check-changelog BASE_SHA="$PLAN_BASE_SHA"\n'
                        "else\n"
                        "  make check-changelog BASE_SHA=\n"
                        "fi\n"
                    ),
                },
            ],
        },
        "check-behavioral-coverage": {
            "name": "make check-behavioral-coverage (BDD-01)",
            "needs": list(stage1_gate),
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 20,
            "steps": [
                *_uv_setup_steps(fetch_depth=0, with_ts=has_ts),
                {
                    "name": "Download exact-commit portable test results",
                    "uses": DOWNLOAD_ARTIFACT_ACTION,
                    "with": {
                        "name": "results-portable-${{ github.sha }}",
                        "path": "build/results",
                    },
                },
                {
                    "name": "Run changelog-to-behavioral-test coverage gate",
                    "env": {
                        "PLAN_BASE_SHA": "${{ needs.plan.outputs.base_sha }}",
                        "COMMIT": "${{ github.sha }}",
                    },
                    "run": (
                        'if [ -n "$PLAN_BASE_SHA" ]; then\n'
                        '  make check-behavioral-coverage BASE_SHA="$PLAN_BASE_SHA" COMMIT="$COMMIT" '
                        "REUSE_RESULTS=build/results/python-unittest.json\n"
                        "else\n"
                        '  make check-behavioral-coverage BASE_SHA= COMMIT="$COMMIT" '
                        "REUSE_RESULTS=build/results/python-unittest.json\n"
                        "fi\n"
                    ),
                },
            ],
        },
        "check-traceability": {
            "name": "make check-traceability (TRACE-01 TINV-01)",
            "needs": list(stage1_gate),
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 5,
            "steps": [
                *_uv_setup_steps(fetch_depth=0),
                {
                    "name": "Run requirement traceability and test-inventory gate",
                    "env": {"PLAN_BASE_SHA": "${{ needs.plan.outputs.base_sha }}"},
                    "run": (
                        'if [ -n "$PLAN_BASE_SHA" ]; then\n'
                        '  make check-traceability BASE_SHA="$PLAN_BASE_SHA"\n'
                        "else\n"
                        "  make check-traceability BASE_SHA=\n"
                        "fi\n"
                    ),
                },
            ],
        },
    }


def _build_check_fast_swift_job(*, macos_ci_advisory: bool) -> dict[str, Any]:
    gates = " ".join(FOUNDATION_SWIFT_GATES)
    suffix = "; manual macos-26 advisory" if macos_ci_advisory else ""
    if_expr = (
        "github.event_name == 'workflow_dispatch' && needs.plan.outputs.run_swift_checks == 'true'"
        if macos_ci_advisory
        else "needs.plan.outputs.run_swift_checks == 'true'"
    )
    return {
        "name": f"make check-fast-swift ({gates}{suffix})",
        "needs": ["plan", "check-fast-portable", "hygiene"],
        "if": if_expr,
        "runs-on": "macos-26",
        "timeout-minutes": 15,
        "steps": [
            *_uv_setup_steps(fetch_depth=0),
            *_macos_apple_tools_setup_steps(),
            {
                "name": "Run Swift format, lint, and static guards",
                "env": {
                    "PLAN_BASE_SHA": "${{ needs.plan.outputs.diff_scoped == 'true' && needs.plan.outputs.base_sha || '' }}",
                },
                "run": (
                    'if [ -n "$PLAN_BASE_SHA" ]; then\n'
                    '  make check-fast-swift BASE_SHA="$PLAN_BASE_SHA"\n'
                    "else\n"
                    "  make check-fast-swift BASE_SHA=\n"
                    "fi\n"
                ),
            },
        ],
    }


def _build_module_job(spec: ModuleJobSpec) -> dict[str, Any]:
    flag = module_output_key(spec.module_id)
    gates = " ".join(spec.gates)
    suffix = "; manual macos-26 advisory" if spec.advisory else ""
    is_swift = spec.language == "swift"
    needs = (
        ["plan", "check-fast-portable", "hygiene", "check-fast-swift"]
        if is_swift
        else ["plan", "check-fast-portable", "hygiene"]
    )
    if is_swift:
        if_expr = (
            f"github.event_name == 'workflow_dispatch' && !failure() && !cancelled() && needs.plan.outputs.{flag} == 'true'"
            if spec.advisory
            else f"${{{{ !failure() && !cancelled() && needs.plan.outputs.{flag} == 'true' }}}}"
        )
    else:
        if_expr = f"needs.plan.outputs.{flag} == 'true'"
    return {
        "name": f"{spec.module_id}: {spec.language} module-check ({gates}{suffix})",
        "needs": needs,
        "if": if_expr,
        "runs-on": spec.runner,
        "timeout-minutes": 20,
        "steps": [
            *_uv_setup_steps(with_ts=spec.language == "typescript"),
            {
                "name": f"Run {spec.module_id} ({spec.language}) module check",
                "run": f"make module-check MODULE={spec.module_id} LANG={spec.language}",
            },
            {
                "name": f"Upload {spec.module_id} ({spec.language}) test results",
                "uses": UPLOAD_ARTIFACT_ACTION,
                "with": {
                    "name": f"results-{spec.job_id}-${{{{ github.sha }}}}",
                    "path": f"build/results/{spec.module_id}/**/*",
                    "if-no-files-found": "error",
                },
            },
        ],
    }


def _visual_report_steps() -> list[dict[str, Any]]:
    """Shared CI and Nightly steps generating and uploading per-app visual review reports (P12)."""
    return [
        {
            "id": "visual-reports",
            "name": "Generate per-app visual review reports and squint copies (P12)",
            "run": "make check-visual-reports",
        },
        {
            "name": "Upload per-app visual review reports and captures (P12)",
            "if": "${{ !cancelled() && (steps.visual-reports.outcome == 'success' || steps.visual-reports.outcome == 'failure') }}",
            "uses": UPLOAD_ARTIFACT_ACTION,
            "with": {
                "name": "visual-verification-reports",
                "path": "build/visual-verification/",
                "if-no-files-found": "error",
            },
        },
    ]


def _apple_advisory_gate(*, macos_ci_advisory: bool) -> tuple[str, str]:
    suffix = "; manual macos-26 advisory" if macos_ci_advisory else ""
    if_expr = (
        "github.event_name == 'workflow_dispatch' && !failure() && !cancelled() && needs.plan.outputs.run_apple == 'true'"
        if macos_ci_advisory
        else "${{ !failure() && !cancelled() && needs.plan.outputs.run_apple == 'true' }}"
    )
    return suffix, if_expr


def _xcresult_upload_step(*, step_id: str, title: str, artifact_prefix: str) -> dict[str, Any]:
    return {
        "name": title,
        "if": f"${{{{ !cancelled() && (steps.{step_id}.outcome == 'success' || steps.{step_id}.outcome == 'failure') }}}}",
        "uses": UPLOAD_ARTIFACT_ACTION,
        "with": {
            "name": f"{artifact_prefix}-${{{{ github.sha }}}}",
            "path": "build/xcresult/**/*",
            "if-no-files-found": "error",
        },
    }


def _build_check_apple_job(*, macos_ci_advisory: bool, has_ts: bool) -> dict[str, Any]:
    suffix, if_expr = _apple_advisory_gate(macos_ci_advisory=macos_ci_advisory)
    return {
        "name": f"make apple-test, check-apple and model-size-built (APL-01 DEV-01 MODEL-02{suffix})",
        "needs": ["plan", "check-fast-portable", "hygiene", "check-fast-swift"],
        "if": if_expr,
        "runs-on": "macos-26",
        "timeout-minutes": 45,
        "steps": [
            *_uv_setup_steps(with_ts=has_ts),
            *_macos_apple_tools_setup_steps(),
            *_bundled_models_setup_steps(from_plan=True),
            {
                "id": "apple-test",
                "name": "Run explicit-destination Apple build and test suites (APL-01)",
                "env": {"COMMIT": "${{ github.sha }}"},
                "run": 'make apple-test COMMIT="$COMMIT"',
            },
            _xcresult_upload_step(
                step_id="apple-test",
                title="Upload APL-01 iOS Simulator and macOS xcresult artifacts",
                artifact_prefix="xcresult-apl-01",
            ),
            {"name": "Build and verify Apple target skeletons (warnings as errors)", "run": "make check-apple"},
            {"name": "Verify built iOS and macOS model bundles and caps (MODEL-02)", "run": "make model-size-built"},
            {
                "id": "ux-reports",
                "name": "Generate per-app UX verification reports (P10)",
                "run": "make check-ux-reports",
            },
            {
                "name": "Upload per-app UX verification reports and captures (P10)",
                "if": "${{ !cancelled() && (steps.ux-reports.outcome == 'success' || steps.ux-reports.outcome == 'failure') }}",
                "uses": UPLOAD_ARTIFACT_ACTION,
                "with": {
                    "name": "ux-verification-reports",
                    "path": "build/ux-verification/",
                    "if-no-files-found": "error",
                },
            },
            *_visual_report_steps(),
        ],
    }


def _build_apple_smoke_job(*, macos_ci_advisory: bool, has_ts: bool) -> dict[str, Any]:
    suffix, if_expr = _apple_advisory_gate(macos_ci_advisory=macos_ci_advisory)
    return {
        "name": f"make apple-smoke (SMK-01{suffix})",
        "needs": ["plan", "check-fast-portable", "hygiene", "check-fast-swift", "check-apple"],
        "if": if_expr,
        "runs-on": "macos-26",
        "timeout-minutes": 35,
        "steps": [
            *_uv_setup_steps(with_ts=has_ts),
            *_macos_apple_tools_setup_steps(),
            *_bundled_models_setup_steps(from_plan=True),
            {
                "id": "apple-smoke",
                "name": "Run observable Apple smoke journeys (SMK-01)",
                "env": {"COMMIT": "${{ github.sha }}"},
                "run": 'make apple-smoke COMMIT="$COMMIT"',
            },
            _xcresult_upload_step(
                step_id="apple-smoke",
                title="Upload SMK-01 xcresult and raw smoke logs",
                artifact_prefix="xcresult-smk-01",
            ),
        ],
    }


def _build_behavioral_evidence_fanin_job(module_jobs: tuple[ModuleJobSpec, ...]) -> dict[str, Any]:
    needs = ["plan", "check-fast-portable", "hygiene", *(spec.job_id for spec in module_jobs)]
    return {
        "name": "behavioral test result verification on exact commit (BDD-01)",
        "needs": needs,
        "if": "${{ !failure() && !cancelled() && needs.plan.outputs.run_behavioral_evidence == 'true' }}",
        "runs-on": "ubuntu-latest",
        "timeout-minutes": 10,
        "steps": [
            *_uv_setup_steps(fetch_depth=0),
            {
                "name": "Download exact-commit test result artifacts",
                "uses": DOWNLOAD_ARTIFACT_ACTION,
                "with": {
                    "pattern": "results-*-${{ github.sha }}",
                    "path": "build/results",
                    "merge-multiple": False,
                },
            },
            {
                "name": "Verify exact-commit behavioral coverage evidence",
                "env": {
                    "PLAN_BASE_SHA": "${{ needs.plan.outputs.base_sha }}",
                    "COMMIT": "${{ github.sha }}",
                },
                "run": (
                    'if [ -n "$PLAN_BASE_SHA" ]; then\n'
                    '  make check-behavioral-evidence BASE_SHA="$PLAN_BASE_SHA" COMMIT="$COMMIT"\n'
                    "else\n"
                    '  make check-behavioral-evidence BASE_SHA= COMMIT="$COMMIT"\n'
                    "fi\n"
                ),
            },
        ],
    }


def _build_ci_gate_job(all_job_ids: list[str]) -> dict[str, Any]:
    return {
        "name": "ci-gate",
        "if": "always()",
        "needs": all_job_ids,
        "runs-on": "ubuntu-latest",
        "timeout-minutes": 5,
        "steps": [
            *_uv_setup_steps(),
            {
                "name": "Verify all required and selected jobs succeeded",
                "env": {
                    "NEEDS_JSON": "${{ toJSON(needs) }}",
                    "PLAN_JSON": "${{ toJSON(needs.plan.outputs) }}",
                    "POLICY_JSON": "${{ toJSON(needs.policy-gate.outputs) }}",
                },
                "run": "make ci-gate",
            },
        ],
    }


def build_ci_workflow_doc(
    registry: ModuleRegistry,
    module_jobs: tuple[ModuleJobSpec, ...],
    *,
    macos_ci_advisory: bool,
    device_lab_enabled: bool,
) -> dict[str, Any]:
    """Assemble the complete release-aware CI workflow dictionary from registry and module specs."""
    in_scope = in_scope_modules(registry)
    has_swift = any("swift" in mod.languages for mod in in_scope)
    has_ts = any("typescript" in mod.languages for mod in in_scope)
    has_swift_platform = any(mod.kind == "platform" and "swift" in mod.languages for mod in in_scope)

    jobs: dict[str, dict[str, Any]] = {"plan": _build_plan_job(module_jobs)}
    jobs.update(_build_stage1_jobs(has_ts=has_ts))
    jobs.update(_build_stage2_evidence_jobs(has_ts=has_ts))
    if has_swift:
        jobs["check-fast-swift"] = _build_check_fast_swift_job(macos_ci_advisory=macos_ci_advisory)
    for spec in module_jobs:
        jobs[spec.job_id] = _build_module_job(spec)
    if has_swift_platform:
        jobs["check-apple"] = _build_check_apple_job(macos_ci_advisory=macos_ci_advisory, has_ts=has_ts)
        jobs["apple-smoke"] = _build_apple_smoke_job(macos_ci_advisory=macos_ci_advisory, has_ts=has_ts)
    if module_jobs:
        jobs["check-behavioral-evidence"] = _build_behavioral_evidence_fanin_job(module_jobs)
    jobs.update(generate_device_lab_jobs(surface=WorkflowSurface.CI, enabled=device_lab_enabled))
    jobs["ci-gate"] = _build_ci_gate_job(list(jobs.keys()))

    return {
        "name": "CI",
        "on": {
            "pull_request": None,
            "push": {"branches": ["main", "perf/**", "bump/**"]},
            "workflow_dispatch": None,
        },
        "permissions": {"contents": "read"},
        "concurrency": {
            "group": "${{ github.workflow }}-${{ github.ref }}",
            "cancel-in-progress": "${{ github.ref != 'refs/heads/main' }}",
        },
        "env": {"UNPOLAR_RELEASE": registry.target_release},
        "jobs": jobs,
    }


def build_nightly_workflow_doc(
    registry: ModuleRegistry,
    *,
    macos_ci_advisory: bool = True,
    device_lab_enabled: bool,
) -> dict[str, Any]:
    """Assemble the scheduled R1 Nightly workflow shell (tasks 025, P11, P03b, 017b extend this)."""
    in_scope = in_scope_modules(registry)
    has_swift = any("swift" in mod.languages for mod in in_scope)
    has_ts = any("typescript" in mod.languages for mod in in_scope)
    jobs: dict[str, dict[str, Any]] = {
        "check-all-portable": {
            "name": "nightly portable verification (GEN-01 OWN-01 REL-01 DOCS-01 SKL-01 HYG-01 LIC-01 SEC-01 URL-01 CHG-01 BDD-01 TRACE-01 TINV-01)",
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 60,
            "steps": [
                *_uv_setup_steps(fetch_depth=0, with_ts=has_ts),
                {"name": "Run full portable checks", "run": "make check-all-portable PROP_BUDGET=nightly"},
                {"name": "Verify live AI instruction URLs (URL-01)", "run": "make check-ai-instruction-urls-live"},
            ],
        },
        "check-arch-diagram": {
            "name": "nightly architecture diagram check (DIAG-01; advisory)",
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 10,
            "steps": [
                *_uv_setup_steps(),
                {"name": "Check committed architecture diagram against manifests", "run": "make check-arch-diagram"},
            ],
        },
        "check-visual": {
            "name": "nightly typography and visual review check (STYLE-01; advisory)",
            "runs-on": "macos-26",
            "timeout-minutes": 45,
            "steps": [
                *_uv_setup_steps(with_ts=has_ts),
                *_macos_apple_tools_setup_steps(),
                *_bundled_models_setup_steps(from_plan=False),
                *(
                    [
                        {
                            "name": "Build and verify web-extension resources (PERF-04, SITE-01)",
                            "run": "make check-web-extension",
                        }
                    ]
                    if has_ts
                    else []
                ),
                {"name": "Run AST-based per-app typography check", "run": "make visual-check"},
                *_visual_report_steps(),
            ],
        },
        "nightly-formal-canary": {
            "name": "nightly formal TLC toolchain canary (FORM-01)",
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 30,
            "steps": [
                *_uv_setup_steps(),
                {
                    "id": "formal-canary",
                    "name": "Run pinned TLC bounded state-machine canary (FORM-01)",
                    "run": "make check-formal-canary",
                },
                {
                    "name": "Upload FORM-01 canary proof artifacts",
                    "if": "${{ !cancelled() && (steps.formal-canary.outcome == 'success' || steps.formal-canary.outcome == 'failure') }}",
                    "uses": UPLOAD_ARTIFACT_ACTION,
                    "with": {
                        "name": "formal-canary-${{ github.sha }}",
                        "path": "build/formal/**/*",
                        "if-no-files-found": "error",
                    },
                },
            ],
        },
    }
    in_scope_by_id = {mod.id: mod for mod in in_scope}
    ts_mutation_targets = [
        target
        for (mod_id, lang), target in REGISTERED_MUTATION_TARGETS.items()
        if lang == "typescript" and mod_id in in_scope_by_id and "typescript" in in_scope_by_id[mod_id].languages
    ]
    if ts_mutation_targets:
        ts_steps: list[dict[str, Any]] = [
            *_uv_setup_steps(with_ts=True),
            *(
                {
                    "id": f"mut-ts-{target.module_id}",
                    "name": f"Run TypeScript mutation suite for {target.module_id} (MUT-01)",
                    "run": f"make module-mutation MODULE={target.module_id} LANG=typescript",
                }
                for target in ts_mutation_targets
            ),
            {
                "name": "Upload MUT-01 TypeScript mutation artifacts",
                "if": "${{ !cancelled() }}",
                "uses": UPLOAD_ARTIFACT_ACTION,
                "with": {
                    "name": "mutation-ts-${{ github.sha }}",
                    "path": "build/mutation/**/*",
                    "if-no-files-found": "error",
                },
            },
        ]
        jobs["nightly-mutation-ts"] = {
            "name": "nightly TypeScript mutation suite (MUT-01)",
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 60,
            "steps": ts_steps,
        }
    swift_mutation_targets = [
        target
        for (mod_id, lang), target in REGISTERED_MUTATION_TARGETS.items()
        if lang == "swift" and mod_id in in_scope_by_id and "swift" in in_scope_by_id[mod_id].languages
    ]
    if swift_mutation_targets:
        swift_steps: list[dict[str, Any]] = [
            *_uv_setup_steps(),
            *(
                {
                    "id": f"mut-swift-{target.module_id}",
                    "name": f"Run Swift mutation suite for {target.module_id} (MUT-01)",
                    "run": f"make module-mutation MODULE={target.module_id} LANG=swift",
                }
                for target in swift_mutation_targets
            ),
            {
                "name": "Upload MUT-01 Swift mutation artifacts",
                "if": "${{ !cancelled() }}",
                "uses": UPLOAD_ARTIFACT_ACTION,
                "with": {
                    "name": "mutation-swift-${{ github.sha }}",
                    "path": "build/mutation/**/*",
                    "if-no-files-found": "warn",
                },
            },
        ]
        jobs["nightly-mutation-swift"] = {
            "name": "nightly Swift mutation suite (MUT-01; advisory muter qualification)",
            "runs-on": "macos-26",
            "timeout-minutes": 90,
            "continue-on-error": True,
            "steps": swift_steps,
        }
    if has_swift:
        suffix = "; manual macos-26 advisory" if macos_ci_advisory else ""
        macos_job: dict[str, Any] = {
            "name": f"nightly macOS verification (FMT-01 LINT-01 TYPE-01 PROP-01 APL-01 SMK-01 DEV-01 MODEL-02{suffix})",
            "runs-on": "macos-26",
            "timeout-minutes": 90,
            "steps": [
                *_uv_setup_steps(fetch_depth=0, with_ts=has_ts),
                *_macos_apple_tools_setup_steps(),
                *_bundled_models_setup_steps(from_plan=False),
                {
                    "name": "Run full macOS checks (nightly property budget)",
                    "run": "make check-all-macos PROP_BUDGET=nightly",
                },
                {
                    "name": "Verify built iOS and macOS model bundles and caps (MODEL-02)",
                    "run": "make model-size-built",
                },
                {
                    "id": "nightly-apple-smoke",
                    "name": "Run nightly Apple smoke journeys (SMK-01)",
                    "env": {"COMMIT": "${{ github.sha }}"},
                    "run": 'make apple-smoke COMMIT="$COMMIT"',
                },
                _xcresult_upload_step(
                    step_id="nightly-apple-smoke",
                    title="Upload nightly SMK-01 xcresult artifacts",
                    artifact_prefix="xcresult-nightly-smk-01",
                ),
            ],
        }
        if macos_ci_advisory:
            macos_job["if"] = "github.event_name == 'workflow_dispatch'"
        jobs["check-all-macos"] = macos_job
    jobs.update(generate_device_lab_jobs(surface=WorkflowSurface.NIGHTLY, enabled=device_lab_enabled))
    return {
        "name": "Nightly",
        "on": {"schedule": [{"cron": "0 2 * * *"}], "workflow_dispatch": None},
        "permissions": {"contents": "read"},
        "concurrency": {"group": "${{ github.workflow }}-${{ github.ref }}", "cancel-in-progress": False},
        "env": {"UNPOLAR_TIER": "nightly", "UNPOLAR_RELEASE": registry.target_release},
        "jobs": jobs,
    }


def _annotate_pinned_action_comments(rendered: str) -> str:
    lines: list[str] = []
    for line in rendered.splitlines():
        updated = line
        for action_ref, version_tag in ACTION_VERSION_COMMENTS.items():
            if f"uses: {action_ref}" in line and "#" not in line:
                updated = f"{line} # {version_tag}"
                break
        lines.append(updated)
    return "\n".join(lines) + "\n"


def render_workflow_yaml(doc: dict[str, Any], header_lines: tuple[str, ...]) -> str:
    """Render a workflow dictionary to deterministic 2-space YAML with pinned action version comments."""

    class _WorkflowDumper(yaml.SafeDumper):
        def increase_indent(self, flow: bool = False, indentless: bool = False) -> Any:
            return super().increase_indent(flow, False)

    def _repr_str(dumper: yaml.SafeDumper, data: str) -> yaml.ScalarNode:
        if "\n" in data:
            return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="|")
        return dumper.represent_scalar("tag:yaml.org,2002:str", data)

    def _repr_none(dumper: yaml.SafeDumper, _data: None) -> yaml.ScalarNode:
        return dumper.represent_scalar("tag:yaml.org,2002:null", "")

    _WorkflowDumper.add_representer(str, _repr_str)
    _WorkflowDumper.add_representer(type(None), _repr_none)

    body = yaml.dump(
        doc,
        Dumper=_WorkflowDumper,
        sort_keys=False,
        default_flow_style=False,
        indent=2,
        width=160,
        allow_unicode=False,
    )
    return "\n".join(header_lines) + "\n" + _annotate_pinned_action_comments(body)
