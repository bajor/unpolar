"""Command-line entry point for tools/repo."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .affected import (
    configure_affected_parser,
    configure_changed_files_parser,
    emit_changed_files_cli,
    run_affected_cli,
)
from .agents_catalog import check_agents_catalog
from .apple_jobs import configure_apple_job_parser, run_apple_smoke_cli, run_apple_test_cli
from .apple_verify import PROJECT_SPEC_REL, XCODEPROJ_REL, check_apple
from .arch_diagram import configure_gen_arch_diagram_parser, run_gen_arch_diagram_cli
from .architecture_sync import DEFAULT_REPOSITORY_URL, LOCK_FILENAME, check_architecture_sync, sync_architecture
from .behavioral_coverage import CoverageMode, check_behavioral_coverage, run_python_tests
from .behavioral_runners import execute_unittest_in_process
from .behavioral_tags import BehavioralTest, TestLanguage, TestRunner
from .changelog import check_changelog
from .ci_gate import git_hook_scrub_vars, run_ci_gate_from_env, staged_apple_paths_require_check
from .device_lab import FloorDevice, WorkflowSurface, run_device_lab, select_device_lab_targets
from .docs_check import check_docs
from .formal_check import register_formal_cli
from .gen_steps import configure_gen_steps_parser, run_gen_steps_cli
from .git_ops import list_staged_paths
from .governance import check_open_source, check_runtime_pins, run_hygiene
from .harness_check import check_harness_safeguards
from .harness_hooks import HarnessKind, dispatch_hook_event
from .hooks_audit import check_hooks_and_ci
from .import_graph import configure_check_graph_parser, run_check_graph_cli
from .install_hooks import install_hooks
from .licenses import (
    configure_check_licenses_parser,
    configure_gen_acknowledgements_parser,
    run_check_licenses_cli,
    run_gen_acknowledgements_cli,
)
from .module_check import configure_module_check_parser, run_module_check_cli
from .mutation import register_mutation_cli
from .ownership import check_ownership
from .perf_runner import run_physical_benchmark, write_sanitized_profile
from .perf_validators import configure_perf_validator_parser, run_check_budgets_cli, run_check_memory_ledger_cli
from .policy import run_plan, run_policy_gate
from .privacy_check import configure_check_privacy_parser, run_check_privacy_cli
from .r1_performance import check_r1_performance
from .release_cut import run_release_cut
from .release_manifest import (
    ReleaseTarget,
    assemble_release_manifest,
    load_release_manifest,
    render_release_notes,
)
from .release_scope import ReleaseValidationMode, check_release_scope
from .security_check import configure_check_security_parser, run_check_security_cli
from .skills_sync import SKILLS_LOCK_FILENAME, check_skill_links, check_skills, sync_skill_links, sync_skills
from .source_quality import configure_source_quality_parser, run_source_quality_cli
from .tokens_gen import configure_gen_tokens_parser, run_gen_tokens_cli
from .toolchain import PlatformKind, run_preflight
from .traceability import configure_traceability_parser, run_traceability_cli
from .visual_check_types import configure_visual_check_parser, run_visual_check_cli_lazy
from .web_extension import configure_web_extension_parser, run_web_extension_cli
from .workflows_check import check_workflows


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tools/repo", description="unpolar repository tooling")
    parser.add_argument("--root", type=Path, default=None, help="Override repository root path")
    sub = parser.add_subparsers(dest="command", required=True)

    p_sync = sub.add_parser("sync-architecture", help="Sync or verify docs/architecture/ (GEN-01)")
    p_sync.add_argument("--check", action="store_true", help="Verify docs/architecture/ against lock")
    p_sync.add_argument("--source", type=Path, default=None, help="Local unpolar-architecture path")
    p_sync.add_argument("--ref", default="HEAD", help="Git ref/SHA in source repo (default: HEAD)")
    p_sync.add_argument("--repository-url", default=DEFAULT_REPOSITORY_URL)

    p_docs = sub.add_parser("check-docs", help="Check Markdown links, anchors, REQ IDs, diagrams, and specs")
    p_docs.add_argument("--staged", action="store_true", help="Check staged index content")
    p_docs.add_argument("--base", default=None, help="Diff-scope checks against base ref")

    p_cat = sub.add_parser("check-agents-catalog", help="Verify agent guide rules catalog completeness (DOCS-01)")
    p_cat.add_argument("--staged", action="store_true", help="Check staged git index blobs")

    p_hooks_ci = sub.add_parser(
        "check-hooks-and-ci",
        help="Verify git hooks and CI workflows delegate checks to make targets (GEN-01)",
    )
    p_hooks_ci.add_argument("--staged", action="store_true", help="Check staged git index blobs")

    p_wf = sub.add_parser("check-workflows", help="Parse workflow YAML and enforce actionlint (GEN-01)")
    p_wf.add_argument(
        "--no-install-actionlint",
        action="store_true",
        help="Fail instead of downloading SHA-256-verified actionlint if missing from PATH/cache",
    )

    sub.add_parser("ci-gate", help="Evaluate GitHub Actions ci-gate aggregate status from env JSON")

    p_chg = sub.add_parser("check-changelog", help="Check component changelogs and entries (CHG-01)")
    p_chg.add_argument("--base", default=None, help="Base ref for merge-base diff checks")
    p_chg.add_argument("--head", default="HEAD", help="Head ref for diff checks (default: HEAD)")

    p_beh = sub.add_parser(
        "check-behavioral-coverage",
        help="Verify changelog-to-behavioral-test links and BDD-01 native runs",
    )
    p_beh.add_argument("--base", default=None, help="Base ref for merge-base diff checks")
    p_beh.add_argument("--head", default="HEAD", help="Head ref for diff checks (default: HEAD)")
    p_beh.add_argument("--results-dir", type=Path, default=None, help="Results directory path")
    p_beh.add_argument("--verify-results", action="store_true", help="Verify existing exact-commit results")
    p_beh.add_argument(
        "--reuse-results",
        type=Path,
        default=None,
        help="Reuse clean exact-commit results from this JSON file while executing remaining runners",
    )
    p_beh.add_argument("--commit", default=None, help="Expected 40-char commit SHA for results")
    p_beh.add_argument("--mode", choices=["host", "release"], default="host")
    p_beh.add_argument("--tag", default=None, help="Explicit scope tag filter (e.g. @release)")
    p_beh.add_argument("--payload", type=Path, default=None, help="Release payload path")
    p_beh.add_argument(
        "--pinned-repo",
        action="append",
        default=[],
        help="Override pinned external repo checkout as <name>=<path>",
    )

    p_py = sub.add_parser("run-python-tests", help="Run plain host Python unittest suites with JSON results")
    p_py.add_argument("--results-dir", type=Path, default=None, help="Results directory path")

    p_exec = sub.add_parser("_exec-unittest", help=argparse.SUPPRESS)
    p_exec.add_argument("--spec", type=Path, required=True)
    p_exec.add_argument("--output", type=Path, required=True)

    p_own = sub.add_parser("check-ownership", help="Verify module ownership registry (OWN-01)")
    p_own.add_argument("--staged", action="store_true", help="Check staged git index files")
    p_own.add_argument("--registry", type=Path, default=None, help="Override module registry path")

    p_rel = sub.add_parser("check-release", help="Verify release and tier scope boundaries (REL-01)")
    p_rel.add_argument("--staged", action="store_true", help="Check staged git index files")
    p_rel.add_argument("--registry", type=Path, default=None, help="Override module registry path")
    p_rel.add_argument(
        "--mode",
        choices=[m.value for m in ReleaseValidationMode],
        default=ReleaseValidationMode.FOUNDATION.value,
        help="Validation mode: foundation (bootstrap) or release (complete R1 required)",
    )
    p_rel.add_argument(
        "--payload",
        type=Path,
        default=None,
        help="Optional Release candidate directory to audit for leaked fixture permissions or resources",
    )
    configure_gen_steps_parser(
        sub.add_parser("gen-steps", help="Generate or check release-aware GitHub Actions workflows (GEN-01)")
    )

    p_skills_sync = sub.add_parser("skills-sync", help="Vendor locked generic skills from bajor/skills")
    p_skills_sync.add_argument("--ref", required=True, help="Git commit SHA or ref in bajor/skills")
    p_skills_sync.add_argument("--source", default=None, help="Optional local checkout or repo URL")

    p_skills_check = sub.add_parser("check-skills", help="Verify vendored skills against lock (SKL-01)")
    p_skills_check.add_argument("--staged", action="store_true", help="Check staged git index blobs")

    p_skill_links = sub.add_parser("gen-skill-links", help="Generate or check discovery links (GEN-01)")
    p_skill_links.add_argument("--check", action="store_true", help="Verify links without modifying disk")
    p_skill_links.add_argument("--staged", action="store_true", help="Check staged git index links")

    configure_affected_parser(
        sub.add_parser("affected", help="Compute affected modules, reasons, and checks (Task 009)")
    )
    configure_changed_files_parser(
        sub.add_parser("changed-files", help="Alias for `affected --changed-files` (maintained operation)")
    )
    configure_module_check_parser(
        sub.add_parser("module-check", help="Dispatch language check for one module (Task 009)")
    )
    register_mutation_cli(sub, COMMANDS)
    register_formal_cli(sub, COMMANDS)
    configure_source_quality_parser(
        sub.add_parser("check-source-quality", help="Run FMT-01, LINT-01, SIZE-01, PERF-05, DEV-01, PURE-01")
    )
    configure_web_extension_parser(
        sub.add_parser("check-web-extension", help="Build and audit web-extension bundle (PERF-04, SITE-01, A1)")
    )
    configure_check_graph_parser(
        sub.add_parser("check-graph", help="Verify DEP-01 import graph and FREE-01 banned imports (Task 010)")
    )
    configure_gen_arch_diagram_parser(
        sub.add_parser("gen-arch-diagram", help="Generate or check deterministic architecture SVG (DIAG-01, P03b)")
    )
    configure_gen_tokens_parser(
        sub.add_parser("gen-tokens", help="Generate or check shared typography tokens (GEN-01, P11)")
    )
    configure_visual_check_parser(sub.add_parser("visual-check", help="Run AST typography check (STYLE-01, P11)"))
    configure_check_licenses_parser(
        sub.add_parser("check-licenses", help="Verify commercial-use license register (LIC-01, Task 011)")
    )
    configure_gen_acknowledgements_parser(
        sub.add_parser(
            "gen-acknowledgements", help="Generate or check Acknowledgements from the license register (GEN-01)"
        )
    )
    configure_check_security_parser(sub.add_parser("check-security", help="Verify R1 SEC-01 security baseline (011)"))
    configure_check_privacy_parser(sub.add_parser("check-privacy", help="Verify PRIV-03 protected storage (031)"))
    configure_traceability_parser(sub.add_parser("check-traceability", help="Verify TRACE-01 and TINV-01 inventory"))

    p_policy = sub.add_parser("policy-gate", help="Check protected paths (POL-01, PKG-01, SKL-02)")
    p_policy.add_argument("--base", required=True)
    p_policy.add_argument("--head", default="HEAD")
    p_policy.add_argument("--github-output", default=None)
    p_policy.add_argument("--policy", type=Path, default=None, help="Optional override protected-paths.yaml path")

    p_plan = sub.add_parser("plan", help="Compute fail-fast and diff-scoped CI outputs")
    p_plan.add_argument("--event", default="")
    p_plan.add_argument("--ref", default="")
    p_plan.add_argument("--before", default="")
    p_plan.add_argument("--base", default="")
    p_plan.add_argument("--head", default="HEAD")
    p_plan.add_argument("--github-output", default=None)

    p_dev_sel = sub.add_parser(
        "device-lab-select",
        help="List delivered workloads, affected @device tests, and tools/device-lock command (P15)",
    )
    p_dev_sel.add_argument(
        "--device",
        choices=[d.value for d in FloorDevice],
        required=True,
    )
    p_dev_sel.add_argument(
        "--surface",
        choices=[s.value for s in WorkflowSurface],
        default=WorkflowSurface.CI.value,
    )
    p_dev_sel.add_argument("--event", default="push")
    p_dev_sel.add_argument("--ref", default="refs/heads/main")
    p_dev_sel.add_argument("--base", default=None)
    p_dev_sel.add_argument("--head", default="HEAD")
    p_dev_sel.add_argument("--changed-file", action="append", default=None)

    p_dev_run = sub.add_parser(
        "check-device-lab",
        help="Run device-lab checks behind tools/device-lock (activated in 017b)",
    )
    p_dev_run.add_argument(
        "--device",
        choices=[d.value for d in FloorDevice],
        required=True,
    )
    p_dev_run.add_argument("--base", default=None)
    p_dev_run.add_argument("--commit", default=None)
    p_dev_run.add_argument("--workload", action="append", default=[])
    p_dev_run.add_argument("--device-test", action="append", default=[])
    p_dev_run.add_argument("--locked", action="store_true")

    p_oss = sub.add_parser(
        "check-open-source",
        help="Check open-source license, YAML parser pin, and zero private refs",
    )
    p_oss.add_argument("--staged", action="store_true", help="Check staged git index files")
    sub.add_parser("check-runtime", help="Qualify pinned Python, uv, GNU Make, and PyYAML")

    p_pre = sub.add_parser(
        "preflight",
        help="Run reproducible toolchain preflight (portable + Apple-only platform checks, Task 007)",
    )
    p_pre.add_argument(
        "--platform",
        choices=["auto", *(p.value for p in PlatformKind)],
        default="auto",
        help="Target platform override (default: auto)",
    )
    p_pre.add_argument("--json", action="store_true", help="Emit machine-readable JSON report")

    p_hyg = sub.add_parser("check-hygiene", help="Run pinned bajor/github-workflows HYG-01 checks")
    p_hyg.add_argument("--staged", action="store_true")
    p_hyg.add_argument("--base", default=None)

    p_perf = sub.add_parser("check-r1-performance", help="Validate R1 budgets, ledger, and device records")
    p_perf.add_argument("--records", type=Path, default=None, help="Candidate record file or directory")
    p_perf.add_argument("--device", default=None, help="Optional floor device class (floor-mobile/floor-mac)")
    p_perf.add_argument("--payload", type=Path, default=None, help="Optional sealed release payload path")
    p_perf.add_argument("--require-records", action="store_true", help="Fail when no candidate records supplied")
    p_perf.add_argument("--live-ci", action="store_true", help="Live CI mode against newest main baseline")
    p_perf.add_argument("--check-committed-history", action="store_true", help="Committed history mode")
    p_perf.add_argument("--base", default=None, help="Base git ref for scope and append-only checks")
    p_perf.add_argument("--head", default="HEAD", help="Head git ref for committed history checks")
    p_perf.add_argument("--no-worktree", action="store_true", help="Evaluate strictly committed tree at --head")

    p_prun = sub.add_parser("perf-run", help="Run physical floor-device benchmarks under OS lock (P09)")
    p_prun.add_argument("--device", choices=[d.value for d in FloorDevice], required=True)
    p_prun.add_argument("--workload", default="launch_idle", help="Delivered workload ID (default: launch_idle)")
    p_prun.add_argument(
        "--output-dir", type=Path, default=None, help="Output directory (default: performance/measurements)"
    )
    p_prun.add_argument("--team-id", default=None, help="Optional local Apple Development Team ID override")
    p_prun.add_argument(
        "--doctor", action="store_true", help="Check physical device and tool readiness without running tests"
    )
    p_prun.add_argument(
        "--devicectl-json",
        type=Path,
        default=None,
        help="Optional devicectl JSON fixture path for doctor tests",
    )
    p_prun.add_argument(
        "--cause-commit", default=None, help="Attributed commit SHA (or 'unknown') for past-threshold delta"
    )
    p_prun.add_argument(
        "--cause-evidence", default=None, help="How the cause was shown (or what was tried when unknown)"
    )
    p_prun.add_argument("--cause-summary", default=None, help="Concise explanation of the regression or improvement")
    p_prun.add_argument(
        "--cause-profile", default=None, help="Optional sanitized profile path under performance/profiles/"
    )

    p_psan = sub.add_parser(
        "perf-sanitize-profile",
        help="Extract sanitized heaviest call paths from a raw profile export into performance/profiles/ (P09)",
    )
    p_psan.add_argument("--input", type=Path, required=True, help="Raw sample/xctrace profile text file")
    p_psan.add_argument("--output", type=Path, required=True, help="Destination text file under performance/profiles/")
    p_psan.add_argument("--max-paths", type=int, default=20, help="Maximum call paths to retain (default: 20)")

    p_apple = sub.add_parser("check-apple", help="Run native Apple drift check, builds, tests, and product audits")
    p_apple.add_argument("--derived-data", type=Path, default=None, help="Optional DerivedData path override")
    p_apple.add_argument("--staged", action="store_true", help="Run on macOS when staged paths touch Apple targets")
    configure_apple_job_parser(sub.add_parser("apple-test", help="Run APL-01 explicit-destination build/test suites"))
    configure_apple_job_parser(sub.add_parser("apple-smoke", help="Run SMK-01 observable Apple smoke journeys"))
    configure_perf_validator_parser(sub.add_parser("check-memory-ledger", help="Validate memory ledger (PERF-03)"))
    configure_perf_validator_parser(sub.add_parser("check-budgets", help="Validate budget citations (BUDGET-03)"))

    p_cut = sub.add_parser(
        "release-cut",
        help="Move Unreleased changelog entries under a section-11 SemVer heading (P16)",
    )
    p_cut.add_argument("--date", required=True, help="Explicit release date (YYYY-MM-DD)")
    p_cut.add_argument("--module", action="append", default=[], help="Module ID to cut (repeatable)")
    p_cut.add_argument("--version", default=None, help="Explicit SemVer (validated against section 11)")
    p_cut.add_argument(
        "--breaking",
        action="append",
        default=[],
        help="Module ID with breaking contract changes (repeatable)",
    )
    p_cut.add_argument("--dry-run", action="store_true", help="Compute cut plan without modifying disk")

    p_rman = sub.add_parser(
        "release-manifest",
        help="Assemble one deterministic release-manifest.json from component versions and pins (P16)",
    )
    p_rman.add_argument("--target", choices=[t.value for t in ReleaseTarget], required=True)
    p_rman.add_argument("--input", type=Path, default=None, help="Release inputs JSON path")
    p_rman.add_argument("--previous-manifest", type=Path, default=None, help="Previous release manifest")
    p_rman.add_argument("--out", type=Path, default=None, help="Output release-manifest.json path")
    p_rman.add_argument("--source-commit", default=None, help="Override 40-char repo source commit SHA")
    p_rman.add_argument("--breaking", action="append", default=[], help="Module ID with breaking changes")

    p_rnotes = sub.add_parser(
        "release-notes",
        help="Render deterministic release notes grouped by changed component (P16)",
    )
    p_rnotes.add_argument("--manifest", type=Path, default=None, help="Existing release-manifest.json path")
    p_rnotes.add_argument("--target", choices=[t.value for t in ReleaseTarget], default=None)
    p_rnotes.add_argument("--input", type=Path, default=None, help="Release inputs JSON path")
    p_rnotes.add_argument("--previous-manifest", type=Path, default=None, help="Previous release manifest")
    p_rnotes.add_argument("--out", type=Path, default=None, help="Output release-notes.md path")
    p_rnotes.add_argument("--source-commit", default=None, help="Override 40-char repo source commit SHA")
    p_rnotes.add_argument("--breaking", action="append", default=[], help="Module ID with breaking changes")

    p_hh = sub.add_parser(
        "harness-hook",
        help="Run PreToolUse or Stop agent-harness safeguard hook (Task 015)",
    )
    p_hh.add_argument("event", choices=["pre-tool", "stop"])
    p_hh.add_argument("--harness", choices=[h.value for h in HarnessKind], required=True)

    p_hs = sub.add_parser(
        "check-harness-safeguards",
        help="Verify configured harness hooks and local R1 verification guidance commands (Task 015)",
    )
    p_hs.add_argument("--staged", action="store_true", help="Check staged git index blobs")

    sub.add_parser("install-hooks", help="Install untracked local git hook wrappers")
    return parser


def _print_errors(errors: list[str]) -> int:
    for err in errors:
        print(err, file=sys.stderr)
    return 1


def _cmd_sync(root: Path, args: argparse.Namespace) -> int:
    if args.check:
        errors = check_architecture_sync(root, source_repo=args.source)
        if errors:
            return _print_errors(errors)
        print(f"GEN-01: docs/architecture/ matches {LOCK_FILENAME}")
        return 0
    if args.source is None:
        return _print_errors(["GEN-01: --source <path-to-unpolar-architecture> is required"])
    lock_data = sync_architecture(
        root,
        source_repo=args.source,
        ref=args.ref,
        repository_url=args.repository_url,
    )
    print(
        f"GEN-01: synced {lock_data['file_count']} files from {lock_data['commit']} "
        f"(tree_sha256={lock_data['tree_sha256'][:12]}...)"
    )
    return 0


def _cmd_check_docs(root: Path, args: argparse.Namespace) -> int:
    errors, stats = check_docs(root, staged=args.staged, base=args.base)
    if errors:
        return _print_errors(errors)
    print(
        f"DOCS: OK (md={stats['md_files_checked']}, specs={stats['spec_files_checked']}, "
        f"defined_reqs={stats['defined_reqs']})"
    )
    return 0


def _cmd_check_agents_catalog(root: Path, args: argparse.Namespace) -> int:
    errors, stats = check_agents_catalog(root, staged=args.staged)
    if errors:
        return _print_errors(errors)
    print(
        f"DOCS-01: AGENTS catalog OK (files={stats['agents_files']}, "
        f"rules={stats['rules_extracted']}, entries={stats['catalog_entries']})"
    )
    return 0


def _cmd_check_hooks_and_ci(root: Path, args: argparse.Namespace) -> int:
    errors, stats = check_hooks_and_ci(root, staged=args.staged)
    if errors:
        return _print_errors(errors)
    print(
        f"GEN-01: hooks and CI delegation OK (hooks={stats['hooks_checked']}, "
        f"workflows={stats['workflows_checked']}, make_targets={stats['make_targets']})"
    )
    return 0


def _cmd_check_workflows(root: Path, args: argparse.Namespace) -> int:
    errors, notes = check_workflows(
        root,
        install_actionlint=not args.no_install_actionlint,
    )
    for note in notes:
        print(note)
    if errors:
        return _print_errors(errors)
    return 0


def _cmd_ci_gate(_root: Path, _args: argparse.Namespace) -> int:
    errors = run_ci_gate_from_env()
    if errors:
        return _print_errors(errors)
    print("ci-gate passed.")
    return 0


def _cmd_check_changelog(root: Path, args: argparse.Namespace) -> int:
    result = check_changelog(root, base=args.base, head=args.head)
    if result.errors:
        return _print_errors(result.errors)
    for decl in result.declarations:
        print(f"CHG-01: no-behavior-change declaration: {decl.module_id}: {decl.reason}")
    print(
        f"CHG-01: OK (changelogs={result.stats['changelogs']}, "
        f"changed_modules={result.stats['changed_modules']}, "
        f"new_entries={result.stats['new_entries']}, "
        f"declarations={result.stats['declarations']})"
    )
    return 0


def _parse_pinned_overrides(raw_items: list[str]) -> tuple[dict[str, Path], list[str]]:
    overrides: dict[str, Path] = {}
    errors: list[str] = []
    for item in raw_items:
        if "=" not in item:
            errors.append(f"BDD-01: invalid --pinned-repo '{item}' (expected '<name>=<path>')")
            continue
        name, raw_path = item.split("=", 1)
        if not name.strip() or not raw_path.strip():
            errors.append(f"BDD-01: invalid --pinned-repo '{item}' (expected '<name>=<path>')")
            continue
        overrides[name.strip()] = Path(raw_path.strip()).resolve()
    return overrides, errors


def _resolve_opt_path(root: Path, raw: Path | None) -> Path | None:
    if raw is None:
        return None
    return raw if raw.is_absolute() else (root / raw)


def _cmd_check_behavioral_coverage(root: Path, args: argparse.Namespace) -> int:
    overrides, parse_errs = _parse_pinned_overrides(args.pinned_repo)
    if parse_errs:
        return _print_errors(parse_errs)
    result = check_behavioral_coverage(
        root,
        base=args.base,
        head=args.head,
        results_dir=_resolve_opt_path(root, args.results_dir),
        verify_results=args.verify_results,
        reuse_results=_resolve_opt_path(root, args.reuse_results),
        commit=args.commit,
        mode=CoverageMode(args.mode),
        tag_filter=args.tag,
        payload=_resolve_opt_path(root, args.payload),
        pinned_overrides=overrides,
    )
    if result.errors:
        return _print_errors(result.errors)
    print(
        f"BDD-01: OK (discovered={result.stats['discovered']}, "
        f"selected={result.stats['selected']}, "
        f"new_entries={result.stats['new_entries']}, "
        f"pinned_repos={result.stats['pinned_repos']})"
    )
    return 0


def _cmd_run_python_tests(root: Path, args: argparse.Namespace) -> int:
    code, message = run_python_tests(root, results_dir=_resolve_opt_path(root, args.results_dir))
    print(message, file=sys.stderr if code != 0 else sys.stdout)
    return code


def _cmd_exec_unittest(root: Path, args: argparse.Namespace) -> int:
    spec_items = json.loads(args.spec.read_text(encoding="utf-8"))
    tests = [
        BehavioralTest(
            test_id=item["test_id"],
            file_path=item["file_path"],
            line=int(item["line"]),
            language=TestLanguage.PYTHON,
            runner=TestRunner.UNITTEST,
            name=item["name"],
            task_ids=tuple(item.get("task_ids", [])),
            entry_ids=tuple(item.get("entry_ids", [])),
            req_ids=(),
            scope_tags=frozenset(),
            malformed_tags=(),
            statically_skipped=False,
        )
        for item in spec_items
    ]
    records = execute_unittest_in_process(root, tests)
    serialized = [
        {
            "test_id": r.test_id,
            "file": r.file_path,
            "name": r.name,
            "runner": r.runner,
            "status": r.status.value,
            "task_ids": list(r.task_ids),
            "entry_ids": list(r.entry_ids),
            "message": r.message,
        }
        for r in records
    ]
    args.output.write_text(json.dumps(serialized, indent=2), encoding="utf-8")
    return 0


def _cmd_check_ownership(root: Path, args: argparse.Namespace) -> int:
    errors, stats = check_ownership(
        root,
        staged=args.staged,
        registry_path=args.registry,
    )
    if errors:
        return _print_errors(errors)
    print(f"OWN-01: OK (modules={stats['modules']}, files={stats['files_checked']}, root={stats['root_files']})")
    return 0


def _cmd_check_release(root: Path, args: argparse.Namespace) -> int:
    errors, stats = check_release_scope(
        root,
        staged=args.staged,
        registry_path=args.registry,
        mode=ReleaseValidationMode(args.mode),
        payload=_resolve_opt_path(root, args.payload),
    )
    if errors:
        return _print_errors(errors)
    print(
        f"REL-01: OK (mode={stats['mode']}, tier={stats['target_tier']}, release={stats['target_release']}, "
        f"modules={stats['modules']}, scanned={stats['files_scanned']})"
    )
    return 0


def _cmd_skills_sync(root: Path, args: argparse.Namespace) -> int:
    lock_data = sync_skills(root, ref=args.ref, source=args.source)
    print(
        f"SKL-01: synced {len(lock_data['skills'])} skills from "
        f"{lock_data['source']['commit']} into {SKILLS_LOCK_FILENAME}"
    )
    return 0


def _cmd_check_skills(root: Path, args: argparse.Namespace) -> int:
    errors, stats = check_skills(root, staged=args.staged)
    if errors:
        return _print_errors(errors)
    print(f"SKL-01: OK (skills={stats['skills']}, files={stats['files']})")
    return 0


def _cmd_gen_skill_links(root: Path, args: argparse.Namespace) -> int:
    if args.check:
        errors, count = check_skill_links(root, staged=args.staged)
        if errors:
            return _print_errors(errors)
        print(f"GEN-01: skill discovery links OK (links={count})")
        return 0
    errors, changed = sync_skill_links(root)
    if errors:
        return _print_errors(errors)
    print(f"GEN-01: skill discovery links synced (changed={changed})")
    return 0


def _cmd_policy_gate(root: Path, args: argparse.Namespace) -> int:
    code, errors, output = run_policy_gate(
        root,
        base=args.base,
        head=args.head,
        github_output=args.github_output,
        policy_path=_resolve_opt_path(root, args.policy),
    )
    if errors:
        return _print_errors(errors)
    if output:
        print(output)
    return code


def _cmd_plan(root: Path, args: argparse.Namespace) -> int:
    code, errors, output = run_plan(
        root,
        event_name=args.event,
        ref_name=args.ref,
        before_sha=args.before,
        base_sha=args.base,
        head=args.head,
        github_output=args.github_output,
    )
    if errors:
        return _print_errors(errors)
    if output:
        print(output)
    return code


def _cmd_device_lab_select(root: Path, args: argparse.Namespace) -> int:
    selection, errors = select_device_lab_targets(
        root,
        device=FloorDevice(args.device),
        surface=WorkflowSurface(args.surface),
        event_name=args.event,
        ref_name=args.ref,
        base=args.base,
        head=args.head,
        changed_files=args.changed_file,
    )
    if errors or selection is None:
        return _print_errors(errors)
    print(json.dumps(selection.to_dict(), indent=2))
    return 0


def _cmd_check_device_lab(root: Path, args: argparse.Namespace) -> int:
    code, errors, output = run_device_lab(
        root,
        device=FloorDevice(args.device),
        base=args.base,
        commit=args.commit,
        workloads=tuple(args.workload),
        device_tests=tuple(args.device_test),
        locked=args.locked,
    )
    if errors:
        return _print_errors(errors)
    if output:
        print(output)
    return code


def _cmd_open_source(root: Path, args: argparse.Namespace) -> int:
    errors = check_open_source(root, staged=args.staged)
    if errors:
        return _print_errors(errors)
    print("OSS-01: OK")
    return 0


def _cmd_check_runtime(root: Path, _args: argparse.Namespace) -> int:
    errors, summary = check_runtime_pins(root)
    if errors:
        return _print_errors(errors)
    print(summary)
    return 0


def _cmd_preflight(root: Path, args: argparse.Namespace) -> int:
    report = run_preflight(root, target_platform=args.platform)
    if not report.ok:
        if args.json:
            print(json.dumps(report.to_dict(), indent=2), file=sys.stderr)
            return 1
        return _print_errors(list(report.errors))
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.render_text())
    return 0


def _cmd_hygiene(root: Path, args: argparse.Namespace) -> int:
    code, output = run_hygiene(root, staged=args.staged, base=args.base)
    if output:
        print(output, file=sys.stderr if code != 0 else sys.stdout)
    return code


def _cmd_check_r1_performance(root: Path, args: argparse.Namespace) -> int:
    result = check_r1_performance(
        root,
        records_path=_resolve_opt_path(root, args.records),
        device_class=args.device,
        payload_path=_resolve_opt_path(root, args.payload),
        require_records=args.require_records,
        live_ci=args.live_ci,
        check_committed_history=args.check_committed_history,
        base=args.base,
        head=args.head,
        include_worktree=not args.no_worktree,
    )
    if result.errors:
        return _print_errors(list(result.errors))
    print(result.summary)
    return 0


def _cmd_perf_run(root: Path, args: argparse.Namespace) -> int:
    cause: dict[str, Any] | None = None
    if any((args.cause_commit, args.cause_evidence, args.cause_summary, args.cause_profile)):
        cause = {
            "attributed_commit": (args.cause_commit or "").strip(),
            "evidence": (args.cause_evidence or "").strip(),
            "summary": (args.cause_summary or "").strip(),
            "profile_file": args.cause_profile,
        }
    result = run_physical_benchmark(
        root,
        device=FloorDevice(args.device),
        workload=args.workload,
        output_dir=_resolve_opt_path(root, args.output_dir),
        team_id=args.team_id,
        doctor_only=args.doctor,
        devicectl_json=_resolve_opt_path(root, args.devicectl_json),
        cause=cause,
    )
    print(result.message, file=sys.stderr if result.exit_code != 0 else sys.stdout)
    return result.exit_code


def _cmd_perf_sanitize_profile(root: Path, args: argparse.Namespace) -> int:
    out_path = _resolve_opt_path(root, args.output)
    in_path = _resolve_opt_path(root, args.input)
    assert out_path is not None and in_path is not None
    written, errors = write_sanitized_profile(
        root,
        input_path=in_path,
        output_path=out_path,
        max_paths=args.max_paths,
    )
    if errors or written is None:
        return _print_errors(errors)
    print(f"PERF-09: sanitized profile written to {written.relative_to(root).as_posix()}")
    return 0


def _cmd_check_apple(root: Path, args: argparse.Namespace) -> int:
    if args.staged:
        if (
            sys.platform != "darwin"
            or os.environ.get("UNPOLAR_IN_TEST") == "1"
            or not (root / PROJECT_SPEC_REL).is_file()
            or not (root / XCODEPROJ_REL).is_dir()
        ):
            return 0
        staged = list_staged_paths(root, include_deleted=True)
        if not staged_apple_paths_require_check(staged):
            return 0
        saved_env: dict[str, str | None] = {key: os.environ.pop(key, None) for key in git_hook_scrub_vars(root)}
        try:
            result = check_apple(root, derived_data=_resolve_opt_path(root, args.derived_data))
        finally:
            for key, value in saved_env.items():
                if value is not None:
                    os.environ[key] = value
    else:
        result = check_apple(root, derived_data=_resolve_opt_path(root, args.derived_data))
    if result.errors:
        return _print_errors(list(result.errors))
    print(result.summary)
    return 0


def _write_or_print(root: Path, out: Path | None, content: str) -> None:
    if out is None:
        sys.stdout.write(content)
        return
    target_path = _resolve_opt_path(root, out)
    assert target_path is not None
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(content, encoding="utf-8")


def _cmd_release_cut(root: Path, args: argparse.Namespace) -> int:
    result = run_release_cut(
        root,
        release_date=args.date,
        modules=tuple(args.module),
        explicit_version=args.version,
        breaking_modules=tuple(args.breaking),
        dry_run=args.dry_run,
    )
    if result.errors:
        return _print_errors(list(result.errors))
    print(json.dumps(result.to_dict(), indent=2))
    return 0


def _cmd_release_manifest(root: Path, args: argparse.Namespace) -> int:
    manifest, errors = assemble_release_manifest(
        root,
        target=ReleaseTarget(args.target),
        input_path=_resolve_opt_path(root, args.input),
        previous_manifest_path=_resolve_opt_path(root, args.previous_manifest),
        source_commit=args.source_commit,
        breaking_modules=tuple(args.breaking),
    )
    if errors or manifest is None:
        return _print_errors(errors)
    _write_or_print(root, args.out, manifest.to_json())
    return 0


def _cmd_release_notes(root: Path, args: argparse.Namespace) -> int:
    if args.manifest is not None:
        forbidden = [
            flag
            for flag, active in (
                ("--input", args.input is not None),
                ("--previous-manifest", args.previous_manifest is not None),
                ("--source-commit", args.source_commit is not None),
                ("--breaking", bool(args.breaking)),
            )
            if active
        ]
        if forbidden:
            joined = ", ".join(forbidden)
            return _print_errors([f"REL-01: --manifest cannot be combined with {joined}"])
        manifest_path = _resolve_opt_path(root, args.manifest)
        assert manifest_path is not None
        manifest, errors = load_release_manifest(manifest_path)
        if not errors and manifest is not None and args.target is not None and manifest.target.value != args.target:
            errors = [f"REL-01: manifest target '{manifest.target.value}' does not match --target '{args.target}'"]
    else:
        if args.target is None:
            return _print_errors(["REL-01: release-notes requires either --manifest or --target"])
        manifest, errors = assemble_release_manifest(
            root,
            target=ReleaseTarget(args.target),
            input_path=_resolve_opt_path(root, args.input),
            previous_manifest_path=_resolve_opt_path(root, args.previous_manifest),
            source_commit=args.source_commit,
            breaking_modules=tuple(args.breaking),
        )
    if errors or manifest is None:
        return _print_errors(errors)
    _write_or_print(root, args.out, render_release_notes(manifest))
    return 0


def _cmd_harness_hook(_root: Path, args: argparse.Namespace) -> int:
    return dispatch_hook_event(args.event, HarnessKind(args.harness))


def _cmd_check_harness_safeguards(root: Path, args: argparse.Namespace) -> int:
    errors, stats = check_harness_safeguards(root, staged=args.staged)
    if errors:
        return _print_errors(errors)
    print(
        f"GEN-01: harness safeguards OK (configs={stats['harness_configs_checked']}, "
        f"make_commands={stats['make_commands_checked']}, "
        f"repo_commands={stats['repo_commands_checked']})"
    )
    return 0


def _cmd_install_hooks(root: Path, _args: argparse.Namespace) -> int:
    code, message = install_hooks(root)
    print(message, file=sys.stderr if code != 0 else sys.stdout)
    return code


COMMANDS: dict[str, Callable[[Path, argparse.Namespace], int]] = {
    "sync-architecture": _cmd_sync,
    "check-docs": _cmd_check_docs,
    "check-agents-catalog": _cmd_check_agents_catalog,
    "check-hooks-and-ci": _cmd_check_hooks_and_ci,
    "check-workflows": _cmd_check_workflows,
    "ci-gate": _cmd_ci_gate,
    "check-changelog": _cmd_check_changelog,
    "check-behavioral-coverage": _cmd_check_behavioral_coverage,
    "check-traceability": run_traceability_cli,
    "run-python-tests": _cmd_run_python_tests,
    "_exec-unittest": _cmd_exec_unittest,
    "check-ownership": _cmd_check_ownership,
    "check-release": _cmd_check_release,
    "gen-steps": run_gen_steps_cli,
    "skills-sync": _cmd_skills_sync,
    "check-skills": _cmd_check_skills,
    "gen-skill-links": _cmd_gen_skill_links,
    "affected": run_affected_cli,
    "changed-files": emit_changed_files_cli,
    "module-check": run_module_check_cli,
    "check-source-quality": run_source_quality_cli,
    "check-web-extension": run_web_extension_cli,
    "check-graph": run_check_graph_cli,
    "gen-arch-diagram": run_gen_arch_diagram_cli,
    "gen-tokens": run_gen_tokens_cli,
    "visual-check": run_visual_check_cli_lazy,
    "check-licenses": run_check_licenses_cli,
    "gen-acknowledgements": run_gen_acknowledgements_cli,
    "check-security": run_check_security_cli,
    "check-privacy": run_check_privacy_cli,
    "policy-gate": _cmd_policy_gate,
    "plan": _cmd_plan,
    "device-lab-select": _cmd_device_lab_select,
    "check-device-lab": _cmd_check_device_lab,
    "check-open-source": _cmd_open_source,
    "check-runtime": _cmd_check_runtime,
    "preflight": _cmd_preflight,
    "check-hygiene": _cmd_hygiene,
    "check-r1-performance": _cmd_check_r1_performance,
    "perf-run": _cmd_perf_run,
    "perf-sanitize-profile": _cmd_perf_sanitize_profile,
    "check-apple": _cmd_check_apple,
    "apple-test": run_apple_test_cli,
    "apple-smoke": run_apple_smoke_cli,
    "check-memory-ledger": run_check_memory_ledger_cli,
    "check-budgets": run_check_budgets_cli,
    "release-cut": _cmd_release_cut,
    "release-manifest": _cmd_release_manifest,
    "release-notes": _cmd_release_notes,
    "harness-hook": _cmd_harness_hook,
    "check-harness-safeguards": _cmd_check_harness_safeguards,
    "install-hooks": _cmd_install_hooks,
}


def main(argv: list[str] | None = None) -> int:
    """Dispatch tools/repo subcommands."""
    args = _build_parser().parse_args(argv)
    root = (args.root or _repo_root()).resolve()
    handler = COMMANDS.get(args.command)
    if handler is None:
        return 1
    return handler(root, args)
