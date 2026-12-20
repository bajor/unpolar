"""Language-aware dispatch for `make module-check MODULE=<id> LANG=<lang>` (Task 009)."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .apple_verify import PROJECT_SPEC_REL, XCODEPROJ_REL, check_apple
from .behavioral_runners import (
    RESULT_SCHEMA_VERSION,
    ResultBundle,
    compute_worktree_state,
    resolve_commit_sha,
    run_vitest_tests,
    write_result_bundle,
)
from .behavioral_tags import TestRunner, discover_tests_in_tree
from .git_ops import normalize_rel_path
from .ownership import REGISTRY_FILENAME, VALID_LANGUAGES, ModuleEntry, load_module_registry

VALID_PROP_BUDGETS: frozenset[str] = frozenset({"pr", "nightly"})
RESULTS_BASE_REL = Path("build/results")
PYTHON_ZERO_TESTS_RE = re.compile(r"\bRan 0 tests\b")
SWIFTPM_TEST_COUNT_RE = re.compile(r"\b(?:Executed|Test run with)\s+(\d+)\s+test(?:s)?\b")
VITEST_NO_FILES_RE = re.compile(r"\bNo test files found\b", re.IGNORECASE)
VITEST_PASSED_COUNT_RE = re.compile(r"\b(\d+)\s+passed\b")
VITEST_ZERO_TESTS_RE = re.compile(r"\bTests\s+0\b")


def detect_zero_tests(runner: str, output: str) -> bool:
    """Return True when a runner completed with zero executed tests (B5, fail-closed)."""
    if runner == "python-unittest":
        return PYTHON_ZERO_TESTS_RE.search(output) is not None
    if runner == "swiftpm":
        counts = [int(match.group(1)) for match in SWIFTPM_TEST_COUNT_RE.finditer(output)]
        return not counts or sum(counts) == 0
    if runner == "vitest":
        if VITEST_NO_FILES_RE.search(output) is not None:
            return True
        passed = [int(match.group(1)) for match in VITEST_PASSED_COUNT_RE.finditer(output)]
        if passed:
            return sum(passed) == 0
        return VITEST_ZERO_TESTS_RE.search(output) is not None
    return False


@dataclass(frozen=True)
class ModuleCheckPlan:
    """Resolved execution plan for one module and language pair."""

    module_id: str
    module_path: str
    language: str
    runner: str
    command: tuple[str, ...]
    prop_budget: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize dispatch plan for JSON output and tests."""
        return {
            "module": self.module_id,
            "path": self.module_path,
            "language": self.language,
            "runner": self.runner,
            "command": list(self.command),
            "prop_budget": self.prop_budget,
        }


@dataclass(frozen=True)
class ModuleCheckResult:
    """Outcome of planning or executing a module-check dispatch."""

    plan: ModuleCheckPlan | None
    errors: tuple[str, ...]
    summary: str
    results_file: Path | None = None


def _has_matching_files(directory: Path, patterns: tuple[str, ...]) -> bool:
    if not directory.is_dir():
        return False
    return any(any(directory.rglob(pat)) for pat in patterns)


def _plan_python(root: Path, mod: ModuleEntry, prop_budget: str | None) -> tuple[ModuleCheckPlan | None, str | None]:
    mod_dir = root / mod.path
    if not _has_matching_files(mod_dir, ("test*.py",)):
        return None, (
            f"MODULE-CHECK: module '{mod.id}' declares python but no test files were found under '{mod.path}'"
        )
    cmd = (sys.executable, "-B", "-m", "unittest", "discover", "-s", mod.path, "-t", mod.path)
    return ModuleCheckPlan(mod.id, mod.path, "python", "python-unittest", cmd, prop_budget), None


def _describe_swift_package(root: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not (root / "Package.swift").is_file():
        return None, None
    if shutil.which("swift") is None:
        return None, "MODULE-CHECK: missing required tool 'swift' for Package.swift"
    proc = subprocess.run(
        ["swift", "package", "describe", "--type", "json"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        return None, f"MODULE-CHECK: swift package describe failed ({detail})"
    try:
        loaded = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return None, f"MODULE-CHECK: invalid swift package describe JSON ({exc})"
    return loaded if isinstance(loaded, dict) else None, None


def _swiftpm_targets_for_module(manifest: dict[str, Any], mod: ModuleEntry) -> tuple[list[str], list[str]]:
    mod_prefix = normalize_rel_path(mod.path)
    prod_targets: list[str] = []
    test_targets: list[str] = []
    for target in manifest.get("targets", []) or []:
        t_name = str(target.get("name", "")).strip()
        t_path = normalize_rel_path(str(target.get("path", "")).strip())
        if not t_name or not (t_path == mod_prefix or t_path.startswith(f"{mod_prefix}/")):
            continue
        if str(target.get("type", "")) == "test":
            test_targets.append(t_name)
        else:
            prod_targets.append(t_name)
    return sorted(prod_targets), sorted(test_targets)


def _plan_swift(root: Path, mod: ModuleEntry, prop_budget: str | None) -> tuple[ModuleCheckPlan | None, str | None]:
    has_package = (root / "Package.swift").is_file()
    if has_package:
        manifest, desc_err = _describe_swift_package(root)
        if desc_err is not None:
            return None, desc_err
        if manifest is not None:
            prod_targets, test_targets = _swiftpm_targets_for_module(manifest, mod)
            if prod_targets or test_targets:
                if not test_targets:
                    return None, (
                        f"MODULE-CHECK: SwiftPM module '{mod.id}' declares targets under '{mod.path}' "
                        "but has no test target in Package.swift"
                    )
                filter_args: list[str] = []
                for target_name in test_targets:
                    filter_args.extend(["--filter", f"^{re.escape(target_name)}\\."])
                return (
                    ModuleCheckPlan(
                        mod.id,
                        mod.path,
                        "swift",
                        "swiftpm",
                        ("swift", "test", *filter_args),
                        prop_budget,
                    ),
                    None,
                )
    has_xcode = (root / PROJECT_SPEC_REL).is_file() and (root / XCODEPROJ_REL).is_dir()
    has_swift = _has_matching_files(root / mod.path, ("*.swift",))
    if has_xcode and has_swift:
        if sys.platform != "darwin":
            return None, f"MODULE-CHECK: swift module '{mod.id}' requires macOS Xcode toolchain"
        return (
            ModuleCheckPlan(mod.id, mod.path, "swift", "apple-xcode", ("make", "check-apple"), prop_budget),
            None,
        )
    if has_package:
        return None, (
            f"MODULE-CHECK: swift module '{mod.id}' under '{mod.path}' has no matching target "
            "in Package.swift or Xcode sources"
        )
    return None, (
        f"MODULE-CHECK: no SwiftPM Package.swift or Xcode Swift sources found for module '{mod.id}' under '{mod.path}'"
    )


def _resolve_ts_package_filter(root: Path, mod: ModuleEntry) -> str:
    for rel_pkg in (Path(mod.path) / "package.json", Path(mod.path) / "ts" / "package.json"):
        pkg_file = root / rel_pkg
        if not pkg_file.is_file():
            continue
        try:
            loaded = json.loads(pkg_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        name = loaded.get("name") if isinstance(loaded, dict) else None
        if isinstance(name, str) and name.strip():
            return name.strip()
    return mod.id


def _plan_typescript(
    root: Path,
    mod: ModuleEntry,
    prop_budget: str | None,
) -> tuple[ModuleCheckPlan | None, str | None]:
    if not (root / "package.json").is_file():
        return None, (
            f"MODULE-CHECK: TypeScript toolchain / package.json is not provisioned for module '{mod.id}' "
            "(deferred until task 019)"
        )
    if not _has_matching_files(root / mod.path, ("*.ts", "*.tsx")):
        return None, f"MODULE-CHECK: no TypeScript sources found for module '{mod.id}' under '{mod.path}'"
    pkg_filter = _resolve_ts_package_filter(root, mod)
    cmd = ("pnpm", "--filter", pkg_filter, "test")
    return ModuleCheckPlan(mod.id, mod.path, "typescript", "vitest", cmd, prop_budget), None


def plan_module_check(
    root: Path,
    *,
    module_id: str,
    language: str,
    prop_budget: str | None = None,
    registry_path: Path | None = None,
) -> tuple[ModuleCheckPlan | None, list[str]]:
    """Validate MODULE and LANG against the module registry and resolve the execution plan."""
    registry, reg_errors = load_module_registry(root, registry_path=registry_path)
    if reg_errors or registry is None:
        return None, reg_errors

    cleaned_mod = module_id.strip()
    cleaned_lang = language.strip()
    cleaned_budget = prop_budget.strip() if isinstance(prop_budget, str) and prop_budget.strip() else None

    if cleaned_lang not in VALID_LANGUAGES:
        allowed = ", ".join(sorted(VALID_LANGUAGES))
        return None, [f"MODULE-CHECK: unsupported language '{cleaned_lang}' (expected one of: {allowed})"]
    if cleaned_budget is not None and cleaned_budget not in VALID_PROP_BUDGETS:
        allowed = ", ".join(sorted(VALID_PROP_BUDGETS))
        return None, [f"MODULE-CHECK: unsupported PROP_BUDGET '{cleaned_budget}' (expected one of: {allowed})"]

    module_by_id = {mod.id: mod for mod in registry.modules}
    mod = module_by_id.get(cleaned_mod)
    if mod is None:
        return None, [f"MODULE-CHECK: unknown module '{cleaned_mod}' (not declared in {REGISTRY_FILENAME})"]
    if cleaned_lang not in mod.languages:
        declared = ", ".join(mod.languages) if mod.languages else "none"
        return None, [
            f"MODULE-CHECK: module '{mod.id}' does not declare language '{cleaned_lang}' (declared: {declared})"
        ]

    if cleaned_lang == "python":
        plan, err = _plan_python(root, mod, cleaned_budget)
    elif cleaned_lang == "swift":
        plan, err = _plan_swift(root, mod, cleaned_budget)
    else:
        plan, err = _plan_typescript(root, mod, cleaned_budget)
    return (plan, []) if err is None and plan is not None else (None, [err or "MODULE-CHECK: planning failed"])


def _write_result_record(
    root: Path,
    plan: ModuleCheckPlan,
    *,
    status: str,
    detail: str,
) -> Path:
    out_dir = root / RESULTS_BASE_REL / plan.module_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"module-check-{plan.language}.json"
    commit_sha, _ = resolve_commit_sha(root, "HEAD")
    is_dirty, fingerprint = compute_worktree_state(root) if commit_sha is not None else (True, "unknown")
    payload = {
        "schema_version": 1,
        "kind": "module-check",
        "commit": commit_sha or "",
        "dirty": is_dirty,
        "worktree_fingerprint": fingerprint,
        "module": plan.module_id,
        "language": plan.language,
        "runner": plan.runner,
        "mode": "host",
        "command": list(plan.command),
        "prop_budget": plan.prop_budget,
        "status": status,
        "detail": detail,
        "results": [],
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return out_path


def _execute_apple_plan(root: Path, plan: ModuleCheckPlan) -> ModuleCheckResult:
    apple_res = check_apple(root)
    status = "pass" if not apple_res.errors else "fail"
    detail = apple_res.summary if not apple_res.errors else "\n".join(apple_res.errors)
    res_file = _write_result_record(root, plan, status=status, detail=detail)
    if apple_res.errors:
        return ModuleCheckResult(plan, apple_res.errors, "", res_file)
    return ModuleCheckResult(
        plan, (), f"MODULE-CHECK: OK ({plan.module_id}/{plan.language} via {plan.runner})", res_file
    )


def _write_vitest_behavioral_bundle(root: Path, plan: ModuleCheckPlan) -> None:
    """Emit structured exact-commit Vitest behavioral results for CI fan-in verification."""
    discovered, parse_errs = discover_tests_in_tree(root)
    if parse_errs:
        return
    mod_prefix = f"{normalize_rel_path(plan.module_path)}/"
    vitest_tests = [
        t
        for t in discovered
        if t.runner is TestRunner.VITEST
        and t.is_plain_host_test
        and (t.task_ids or t.entry_ids)
        and normalize_rel_path(t.file_path).startswith(mod_prefix)
    ]
    if not vitest_tests:
        return
    records, run_errs = run_vitest_tests(root, vitest_tests)
    if run_errs or not records:
        return
    commit_sha, _ = resolve_commit_sha(root, "HEAD")
    is_dirty, fingerprint = compute_worktree_state(root) if commit_sha is not None else (True, "unknown")
    bundle = ResultBundle(
        schema_version=RESULT_SCHEMA_VERSION,
        commit=commit_sha or "",
        dirty=is_dirty,
        worktree_fingerprint=fingerprint,
        runner=TestRunner.VITEST.value,
        mode="host",
        results=tuple(records),
    )
    write_result_bundle(root / RESULTS_BASE_REL / plan.module_id / "vitest-results.json", bundle)


def _execute_subprocess_plan(root: Path, plan: ModuleCheckPlan) -> ModuleCheckResult:
    env = dict(os.environ)
    if plan.prop_budget is not None:
        env["PROP_BUDGET"] = plan.prop_budget
    try:
        proc = subprocess.run(
            list(plan.command),
            cwd=root,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
    except FileNotFoundError as exc:
        err = f"MODULE-CHECK: {plan.module_id}/{plan.language} missing required executable '{plan.command[0]}' ({exc})"
        res_file = _write_result_record(root, plan, status="fail", detail=err)
        return ModuleCheckResult(plan, (err,), "", res_file)
    combined = "\n".join(part for part in (proc.stdout.strip(), proc.stderr.strip()) if part)
    zero_tests = detect_zero_tests(plan.runner, combined)
    ok = proc.returncode == 0 and not zero_tests
    res_file = _write_result_record(root, plan, status="pass" if ok else "fail", detail=combined)
    if ok and plan.runner == "vitest":
        _write_vitest_behavioral_bundle(root, plan)
    if not ok:
        reason = "executed 0 tests" if zero_tests else f"failed (exit {proc.returncode})"
        err = f"MODULE-CHECK: {plan.module_id}/{plan.language} {reason}"
        if combined:
            err = f"{err}\n{combined}"
        return ModuleCheckResult(plan, (err,), "", res_file)
    return ModuleCheckResult(
        plan, (), f"MODULE-CHECK: OK ({plan.module_id}/{plan.language} via {plan.runner})", res_file
    )


def run_module_check(
    root: Path,
    *,
    module_id: str,
    language: str,
    prop_budget: str | None = None,
    dry_run: bool = False,
    registry_path: Path | None = None,
) -> ModuleCheckResult:
    """Plan and execute `make module-check` for one module and language."""
    plan, errors = plan_module_check(
        root,
        module_id=module_id,
        language=language,
        prop_budget=prop_budget,
        registry_path=registry_path,
    )
    if errors or plan is None:
        return ModuleCheckResult(None, tuple(errors), "")
    if dry_run:
        return ModuleCheckResult(plan, (), json.dumps(plan.to_dict(), indent=2))
    if plan.runner == "apple-xcode":
        return _execute_apple_plan(root, plan)
    return _execute_subprocess_plan(root, plan)


def run_all_swiftpm_checks(
    root: Path,
    *,
    prop_budget: str | None = None,
    dry_run: bool = False,
    registry_path: Path | None = None,
) -> tuple[list[ModuleCheckResult], list[str]]:
    """Run `module-check` across every Swift module owning targets in root Package.swift."""
    if not (root / "Package.swift").is_file():
        return [], ["MODULE-CHECK: Package.swift is missing at repository root"]
    registry, reg_errors = load_module_registry(root, registry_path=registry_path)
    if reg_errors or registry is None:
        return [], reg_errors
    manifest, desc_err = _describe_swift_package(root)
    if desc_err is not None or manifest is None:
        return [], [desc_err or "MODULE-CHECK: failed to inspect Package.swift"]

    swiftpm_mods = [
        mod for mod in registry.modules if "swift" in mod.languages and any(_swiftpm_targets_for_module(manifest, mod))
    ]
    if not swiftpm_mods:
        return [], [f"MODULE-CHECK: Package.swift declares zero targets owned by Swift modules in {REGISTRY_FILENAME}"]

    results: list[ModuleCheckResult] = []
    errors: list[str] = []
    for mod in swiftpm_mods:
        res = run_module_check(
            root,
            module_id=mod.id,
            language="swift",
            prop_budget=prop_budget,
            dry_run=dry_run,
            registry_path=registry_path,
        )
        results.append(res)
        errors.extend(res.errors)
    return results, errors


def configure_module_check_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo module-check`."""
    parser.add_argument("--module", default=None, help="Module ID declared in the module registry")
    parser.add_argument("--lang", default=None, help="Language declared for the module")
    parser.add_argument(
        "--all-swiftpm",
        action="store_true",
        help="Run module-check for every Swift module owning targets in Package.swift",
    )
    parser.add_argument("--prop-budget", default=None, help="Optional property budget (pr or nightly)")
    parser.add_argument("--dry-run", action="store_true", help="Validate and print dispatch plan without running")
    parser.add_argument("--registry", type=Path, default=None, help="Override module registry path")


def run_module_check_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo module-check` from CLI arguments."""
    if args.all_swiftpm:
        results, errors = run_all_swiftpm_checks(
            root,
            prop_budget=args.prop_budget,
            dry_run=args.dry_run,
            registry_path=args.registry,
        )
        if errors:
            for err in errors:
                print(err, file=sys.stderr)
            return 1
        for res in results:
            if res.summary:
                print(res.summary)
        return 0
    if not args.module or not args.lang:
        print("MODULE-CHECK: --module and --lang (or --all-swiftpm) are required", file=sys.stderr)
        return 1
    result = run_module_check(
        root,
        module_id=args.module,
        language=args.lang,
        prop_budget=args.prop_budget,
        dry_run=args.dry_run,
        registry_path=args.registry,
    )
    if result.errors:
        for err in result.errors:
            print(err, file=sys.stderr)
        return 1
    if result.summary:
        print(result.summary)
    return 0
