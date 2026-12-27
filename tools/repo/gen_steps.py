"""Release-aware GitHub Actions workflow generator and GEN-01 drift checker (Task 012)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .device_lab import DEVICE_LAB_ENABLED
from .git_ops import read_staged_blobs_batch
from .ownership import REGISTRY_FILENAME, ModuleEntry, ModuleRegistry, load_module_registry
from .release_scope import (
    FORBIDDEN_ALWAYS_MODULES,
    validate_env_release_scope,
)
from .workflow_templates import (
    FOUNDATION_PORTABLE_GATES,
    POLICY_GATES,
    ModuleJobSpec,
    build_ci_workflow_doc,
    build_nightly_workflow_doc,
    in_scope_modules,
    render_workflow_yaml,
)

CI_WORKFLOW_REL = ".github/workflows/ci.yml"
NIGHTLY_WORKFLOW_REL = ".github/workflows/nightly.yml"
ENFORCEMENT_DOC_REL = "docs/architecture/20-enforcement.md"

# R1 advisory macOS policy (owner instruction 2026-12-18; restored to mandatory in R2 card CI-R2-01).
DEFAULT_MACOS_CI_ADVISORY = True

LANG_JOB_SUFFIX: dict[str, str] = {
    "swift": "swift",
    "typescript": "ts",
    "python": "python",
}

GATE_ID_RE = re.compile(r"\b[A-Z]+-\d+\b")
CATALOG_ROW_RE = re.compile(r"^\|\s*([A-Z]+-\d+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")

FOUNDATION_STAGE_B_GATES: frozenset[str] = frozenset(
    {
        *FOUNDATION_PORTABLE_GATES,
        *POLICY_GATES,
        "HYG-01",
        "CHG-01",
        "BDD-01",
        "TRACE-01",
        "TINV-01",
    }
)
MODULE_EXTRA_GATES: dict[tuple[str, str], tuple[str, ...]] = {
    ("shared-contracts", "swift"): ("CON-01", "PROP-01"),
    ("shared-contracts", "typescript"): ("CON-01", "PROP-01"),
    ("platform-web-extension", "typescript"): ("PERF-04", "SITE-01", "PROP-01"),
    ("model-management", "swift"): ("MODEL-03", "MODEL-04", "PERF-08", "DEC-01", "DEC-02", "PROP-01"),
    ("consent", "swift"): ("LEGAL-01", "PROP-01"),
    ("filter-settings", "swift"): ("SITE-01", "FILTER-01", "PRIV-03", "PROP-01"),
    ("content-filtering", "swift"): ("PERF-06", "FILTER-01", "DEC-02", "BUDGET-04", "PROP-01"),
    ("content-filtering", "typescript"): ("PERF-06", "SITE-01"),
    ("website", "typescript"): ("WEB-01",),
}

R1_FORBIDDEN_WORKFLOW_MARKERS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("feedback-collection", re.compile(r"\bfeedback[-_]collection\b", re.IGNORECASE)),
    ("training-export", re.compile(r"\btraining[-_]export\b", re.IGNORECASE)),
    ("device-sync", re.compile(r"\bdevice[-_]sync\b", re.IGNORECASE)),
    ("unpolar-training", re.compile(r"\bunpolar[-_]training\b", re.IGNORECASE)),
    ("unpolar-premium", re.compile(r"\bunpolar[-_]premium\b", re.IGNORECASE)),
    ("CloudKit", re.compile(r"\bCloudKit\b")),
    ("StoreKit", re.compile(r"\bStoreKit\b")),
    (
        "R2/R3 excluded gate",
        re.compile(
            r"\b(?:PAIR-01|VIEW-01|PRIV-01|DATA-01|CON-02|CFG-01|CAT-01|TOOL-01|"
            r"RUN-01|MEAS-0[123]|PERF-07|SITE-02|MODEL-0[679]|DEC-03|TOK-02|BUILD-01)\b"
        ),
    ),
)


@dataclass(frozen=True)
class GeneratedWorkflowBundle:
    """Rendered deterministic CI and Nightly workflow files plus coverage metadata."""

    ci_yaml: str
    nightly_yaml: str
    ci_doc: dict[str, Any]
    nightly_doc: dict[str, Any]
    module_jobs: tuple[ModuleJobSpec, ...]
    applicable_stage_b_gates: tuple[str, ...]
    covered_stage_b_gates: tuple[str, ...]


def _read_text_input(root: Path, rel_path: str, *, staged: bool) -> str | None:
    if staged:
        raw = read_staged_blobs_batch(root, [rel_path]).get(rel_path)
        return raw.decode("utf-8", errors="replace") if raw is not None else None
    target = root / rel_path
    return target.read_text(encoding="utf-8", errors="replace") if target.is_file() else None


def parse_stage_b_catalog_gates(root: Path, *, staged: bool = False) -> tuple[frozenset[str], list[str]]:
    """Parse gate IDs whose stage column includes B from docs/architecture/20-enforcement.md."""
    text = _read_text_input(root, ENFORCEMENT_DOC_REL, staged=staged)
    if text is None:
        return frozenset(), []
    stage_b: set[str] = set()
    for line in text.splitlines():
        match = CATALOG_ROW_RE.match(line.strip())
        if match is None:
            continue
        if re.search(r"\bB\b", match.group(5)):
            stage_b.add(match.group(1).strip())
    if not stage_b:
        return frozenset(), [f"GEN-01: no stage-B gates parsed from '{ENFORCEMENT_DOC_REL}'"]
    return frozenset(stage_b), []


def _check_registry_release_boundaries(registry: ModuleRegistry) -> list[str]:
    errors: list[str] = []
    for mod in registry.modules:
        if mod.id in FORBIDDEN_ALWAYS_MODULES or "premium" in mod.id.split("-"):
            errors.append(
                f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: "
                "forbidden collection/sync/external/training/Premium module in workflow generation"
            )
    return errors


def _gates_for_module_job(mod: ModuleEntry, language: str) -> tuple[str, ...]:
    gates: list[str] = ["TYPE-01", "TEST-01"]
    for gate in MODULE_EXTRA_GATES.get((mod.id, language), ()):
        if gate not in gates:
            gates.append(gate)
    return tuple(gates)


def _build_module_job_specs(
    in_scope: tuple[ModuleEntry, ...],
    *,
    macos_ci_advisory: bool,
) -> tuple[ModuleJobSpec, ...]:
    specs: list[ModuleJobSpec] = []
    for mod in in_scope:
        for lang in mod.languages:
            is_swift = lang == "swift"
            specs.append(
                ModuleJobSpec(
                    job_id=f"{mod.id}-{LANG_JOB_SUFFIX[lang]}",
                    module_id=mod.id,
                    language=lang,
                    gates=_gates_for_module_job(mod, lang),
                    runner="macos-26" if is_swift else "ubuntu-latest",
                    advisory=is_swift and macos_ci_advisory,
                )
            )
    return tuple(specs)


def compute_applicable_stage_b_gates(
    root: Path,
    registry: ModuleRegistry,
    module_jobs: tuple[ModuleJobSpec, ...],
    *,
    staged: bool = False,
) -> tuple[frozenset[str], list[str]]:
    """Compute the authoritative set of currently applicable Stage-B gates for registry."""
    catalog_stage_b, parse_errs = parse_stage_b_catalog_gates(root, staged=staged)
    if parse_errs:
        return frozenset(), parse_errs

    applicable: set[str] = set(FOUNDATION_STAGE_B_GATES)
    in_scope = in_scope_modules(registry)
    if any(mod.kind == "platform" and "swift" in mod.languages for mod in in_scope):
        applicable.update({"APL-01", "SMK-01", "DEV-01"})
    if any("typescript" in mod.languages for mod in in_scope):
        applicable.add("PERF-04")
    for spec in module_jobs:
        applicable.update(spec.gates)
    if catalog_stage_b:
        applicable &= catalog_stage_b
    return frozenset(applicable), []


def _validate_generated_workflows(
    registry: ModuleRegistry,
    ci_doc: dict[str, Any],
    ci_yaml: str,
    nightly_yaml: str,
    applicable_stage_b: frozenset[str],
) -> tuple[tuple[str, ...], list[str]]:
    errors: list[str] = []
    covered: set[str] = set()
    for job_id, job in ci_doc.get("jobs", {}).items():
        job_name = str(job.get("name", ""))
        found_gates = GATE_ID_RE.findall(job_name)
        covered.update(found_gates)
        if job_id not in ("plan", "ci-gate") and not found_gates:
            errors.append(f"GEN-01: generated job '{job_id}' name '{job_name}' does not identify executed gate IDs")

    missing_stage_b = sorted(applicable_stage_b - covered)
    if missing_stage_b:
        errors.append(f"GEN-01: generated workflow is missing applicable stage-B gate(s): {', '.join(missing_stage_b)}")

    if registry.target_release == "R1":
        for rel_name, text in ((CI_WORKFLOW_REL, ci_yaml), (NIGHTLY_WORKFLOW_REL, nightly_yaml)):
            for label, pattern in R1_FORBIDDEN_WORKFLOW_MARKERS:
                if pattern.search(text):
                    errors.append(f"REL-01: generated {rel_name} pulls forbidden R2/R3 scope '{label}' into R1")

    for rel_name, text in ((CI_WORKFLOW_REL, ci_yaml), (NIGHTLY_WORKFLOW_REL, nightly_yaml)):
        try:
            reparsed = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            errors.append(f"GEN-01: generated {rel_name} failed YAML validation ({exc})")
        else:
            if not isinstance(reparsed, dict) or not isinstance(reparsed.get("jobs"), dict):
                errors.append(f"GEN-01: generated {rel_name} must parse to a workflow mapping with jobs")

    return tuple(sorted(covered)), errors


def build_workflows(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
    env: Mapping[str, str] | None = None,
    macos_ci_advisory: bool = DEFAULT_MACOS_CI_ADVISORY,
    device_lab_enabled: bool = DEVICE_LAB_ENABLED,
) -> tuple[GeneratedWorkflowBundle | None, list[str]]:
    """Build deterministic CI and Nightly workflows from the module registry and gate catalog."""
    registry, reg_errs = load_module_registry(root, staged=staged, registry_path=registry_path)
    if reg_errs or registry is None:
        return None, reg_errs

    scope_errs = [*validate_env_release_scope(registry, env=env), *_check_registry_release_boundaries(registry)]
    if scope_errs:
        return None, scope_errs

    module_jobs = _build_module_job_specs(in_scope_modules(registry), macos_ci_advisory=macos_ci_advisory)
    applicable_stage_b, cat_errs = compute_applicable_stage_b_gates(root, registry, module_jobs, staged=staged)
    if cat_errs:
        return None, cat_errs

    ci_doc = build_ci_workflow_doc(
        registry,
        module_jobs,
        macos_ci_advisory=macos_ci_advisory,
        device_lab_enabled=device_lab_enabled,
    )

    nightly_doc = build_nightly_workflow_doc(
        registry,
        macos_ci_advisory=macos_ci_advisory,
        device_lab_enabled=device_lab_enabled,
    )
    ci_header = (
        "# Generated from the live module registry by `tools/repo gen-steps` (GEN-01). Do not edit by hand.",
        f"# Scope: target_release={registry.target_release}, target_tier={registry.target_tier}, "
        "foundation_bootstrap (claims_r1_readiness=false).",
    )
    nightly_header = (
        "# Generated from the live module registry by `tools/repo gen-steps` (GEN-01). Do not edit by hand.",
        "# Nightly workflow for R1: DIAG-01 (P03b), STYLE-01 (P11), MUT-01 (025), and FORM-01 (025) active; tasks 061b and 017b plug in here.",
    )
    ci_yaml = render_workflow_yaml(ci_doc, ci_header)
    nightly_yaml = render_workflow_yaml(nightly_doc, nightly_header)

    covered, val_errs = _validate_generated_workflows(registry, ci_doc, ci_yaml, nightly_yaml, applicable_stage_b)
    if val_errs:
        return None, val_errs

    return (
        GeneratedWorkflowBundle(
            ci_yaml=ci_yaml,
            nightly_yaml=nightly_yaml,
            ci_doc=ci_doc,
            nightly_doc=nightly_doc,
            module_jobs=module_jobs,
            applicable_stage_b_gates=tuple(sorted(applicable_stage_b)),
            covered_stage_b_gates=covered,
        ),
        [],
    )


def _display_rel(root: Path, default_rel: str, explicit_path: Path | None) -> str:
    if explicit_path is None:
        return default_rel
    return explicit_path.relative_to(root).as_posix() if explicit_path.is_relative_to(root) else str(explicit_path)


def _read_existing_workflow(root: Path, rel_path: str, *, staged: bool, explicit_path: Path | None) -> str | None:
    if explicit_path is not None:
        return explicit_path.read_text(encoding="utf-8", errors="replace") if explicit_path.is_file() else None
    return _read_text_input(root, rel_path, staged=staged)


def _describe_workflow_drift(actual_text: str, expected_text: str) -> str:
    """Identify dropped jobs or steps in a drifted workflow for actionable GEN-01 errors (025-bdd B5)."""
    try:
        actual_doc = yaml.safe_load(actual_text)
        expected_doc = yaml.safe_load(expected_text)
    except yaml.YAMLError:
        return ""
    if not isinstance(actual_doc, dict) or not isinstance(expected_doc, dict):
        return ""
    actual_jobs = actual_doc.get("jobs") if isinstance(actual_doc.get("jobs"), dict) else {}
    expected_jobs = expected_doc.get("jobs") if isinstance(expected_doc.get("jobs"), dict) else {}
    details: list[str] = []
    for job_id, exp_job in expected_jobs.items():
        if not isinstance(exp_job, dict):
            continue
        exp_steps = exp_job.get("steps") if isinstance(exp_job.get("steps"), list) else []
        if job_id not in actual_jobs:
            run_cmds = [
                str(s.get("run")).strip()
                for s in exp_steps
                if isinstance(s, dict) and isinstance(s.get("run"), str) and s.get("run").strip()
            ]
            step_hint = f" (steps: {', '.join(run_cmds)})" if run_cmds else ""
            details.append(f"missing job '{job_id}'{step_hint}")
            continue
        act_job = actual_jobs.get(job_id)
        if not isinstance(act_job, dict):
            continue
        act_steps = act_job.get("steps") if isinstance(act_job.get("steps"), list) else []
        act_runs = {
            str(s.get("run")).strip() for s in act_steps if isinstance(s, dict) and isinstance(s.get("run"), str)
        }
        act_names = {
            str(s.get("name")).strip() for s in act_steps if isinstance(s, dict) and isinstance(s.get("name"), str)
        }
        for step in exp_steps:
            if not isinstance(step, dict):
                continue
            run_val = str(step.get("run", "")).strip()
            name_val = str(step.get("name", "")).strip()
            if run_val and run_val not in act_runs:
                label = f"'{name_val}' (`{run_val}`)" if name_val else f"`{run_val}`"
                details.append(f"job '{job_id}' missing step {label}")
            elif name_val and not run_val and name_val not in act_names:
                details.append(f"job '{job_id}' missing step '{name_val}'")
    return f" [{'; '.join(details)}]" if details else ""


def check_generated_workflows(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
    ci_output: Path | None = None,
    nightly_output: Path | None = None,
    include_nightly: bool = True,
    env: Mapping[str, str] | None = None,
    macos_ci_advisory: bool = DEFAULT_MACOS_CI_ADVISORY,
) -> tuple[list[str], GeneratedWorkflowBundle | None]:
    """Verify committed workflow YAML matches fresh `tools/repo gen-steps` generation (GEN-01)."""
    bundle, errors = build_workflows(
        root,
        staged=staged,
        registry_path=registry_path,
        env=env,
        macos_ci_advisory=macos_ci_advisory,
    )
    if errors or bundle is None:
        return errors, None

    targets: list[tuple[str, str, Path | None]] = [(CI_WORKFLOW_REL, bundle.ci_yaml, ci_output)]
    if include_nightly:
        targets.append((NIGHTLY_WORKFLOW_REL, bundle.nightly_yaml, nightly_output))

    drift_errors: list[str] = []
    for default_rel, expected_text, explicit_path in targets:
        rel_label = _display_rel(root, default_rel, explicit_path)
        actual = _read_existing_workflow(root, default_rel, staged=staged, explicit_path=explicit_path)
        if actual is None:
            drift_errors.append(f"GEN-01: missing generated workflow '{rel_label}'; run 'make gen-steps'")
        elif actual != expected_text:
            drift_detail = _describe_workflow_drift(actual, expected_text)
            drift_errors.append(
                f"GEN-01: stale generated workflow '{rel_label}' differs from 'tools/repo gen-steps'"
                f"{drift_detail}; run 'make gen-steps'"
            )
    return drift_errors, bundle


def write_generated_workflows(
    root: Path,
    *,
    registry_path: Path | None = None,
    ci_output: Path | None = None,
    nightly_output: Path | None = None,
    include_nightly: bool = True,
    env: Mapping[str, str] | None = None,
    macos_ci_advisory: bool = DEFAULT_MACOS_CI_ADVISORY,
) -> tuple[list[str], GeneratedWorkflowBundle | None]:
    """Generate and write `.github/workflows/ci.yml` (and `.github/workflows/nightly.yml`)."""
    bundle, errors = build_workflows(
        root,
        staged=False,
        registry_path=registry_path,
        env=env,
        macos_ci_advisory=macos_ci_advisory,
    )
    if errors or bundle is None:
        return errors, None

    ci_path = ci_output or (root / CI_WORKFLOW_REL)
    ci_path.parent.mkdir(parents=True, exist_ok=True)
    ci_path.write_text(bundle.ci_yaml, encoding="utf-8")

    if include_nightly:
        nightly_path = nightly_output or (root / NIGHTLY_WORKFLOW_REL)
        nightly_path.parent.mkdir(parents=True, exist_ok=True)
        nightly_path.write_text(bundle.nightly_yaml, encoding="utf-8")
    return [], bundle


def configure_gen_steps_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo gen-steps`."""
    parser.add_argument(
        "--check", action="store_true", help="Verify generated workflows match disk/index without writing"
    )
    parser.add_argument("--staged", action="store_true", help="Read registry and workflows from the git index")
    parser.add_argument("--registry", type=Path, default=None, help="Override module registry path")
    parser.add_argument("--output", type=Path, default=None, help="Override CI workflow output path")
    parser.add_argument("--nightly-output", type=Path, default=None, help="Override Nightly workflow output path")
    parser.add_argument("--ci-only", action="store_true", help="Generate or check only ci.yml without nightly.yml")
    parser.add_argument(
        "--strict-macos-ci",
        action="store_true",
        help="Emit mandatory (non-advisory) macos-26 PR/push triggers (R2 CI-R2-01 mode)",
    )
    parser.add_argument("--json", action="store_true", help="Print structured JSON summary")


def run_gen_steps_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo gen-steps` from CLI arguments."""
    ci_out = args.output if args.output is None or args.output.is_absolute() else (root / args.output)
    nightly_out = (
        args.nightly_output
        if args.nightly_output is None or args.nightly_output.is_absolute()
        else (root / args.nightly_output)
    )
    include_nightly = not args.ci_only
    macos_advisory = not args.strict_macos_ci

    fn = check_generated_workflows if args.check else write_generated_workflows
    kwargs: dict[str, Any] = {
        "registry_path": args.registry,
        "ci_output": ci_out,
        "nightly_output": nightly_out,
        "include_nightly": include_nightly,
        "env": os.environ,
        "macos_ci_advisory": macos_advisory,
    }
    if args.check:
        kwargs["staged"] = args.staged
    errors, bundle = fn(root, **kwargs)
    if errors or bundle is None:
        for err in errors:
            print(err, file=sys.stderr)
        return 1

    payload = {
        "mode": "check" if args.check else "write",
        "ci_jobs": list(bundle.ci_doc["jobs"].keys()),
        "nightly_jobs": list(bundle.nightly_doc["jobs"].keys()) if include_nightly else [],
        "module_jobs": [spec.job_id for spec in bundle.module_jobs],
        "applicable_stage_b_gates": list(bundle.applicable_stage_b_gates),
        "covered_stage_b_gates": list(bundle.covered_stage_b_gates),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        verb = "OK" if args.check else "generated"
        print(
            f"GEN-01: workflows {verb} (ci_jobs={len(payload['ci_jobs'])}, "
            f"module_jobs={len(payload['module_jobs'])}, "
            f"stage_b_gates={len(payload['applicable_stage_b_gates'])})"
        )
    return 0
