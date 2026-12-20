"""Language-aware dispatch for `make module-check MODULE=<id> LANG=<lang>` (Task 009)."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .apple_verify import PROJECT_SPEC_REL, XCODEPROJ_REL, check_apple
from .behavioral_runners import compute_worktree_state, resolve_commit_sha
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
        return bool(counts) and sum(counts) == 0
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


def _plan_swift(root: Path, mod: ModuleEntry, prop_budget: str | None) -> tuple[ModuleCheckPlan | None, str | None]:
    if (root / "Package.swift").is_file():
        return ModuleCheckPlan(mod.id, mod.path, "swift", "swiftpm", ("swift", "test"), prop_budget), None
    has_xcode = (root / PROJECT_SPEC_REL).is_file() and (root / XCODEPROJ_REL).is_dir()
    has_swift = _has_matching_files(root / mod.path, ("*.swift",))
    if has_xcode and has_swift:
        if sys.platform != "darwin":
            return None, f"MODULE-CHECK: swift module '{mod.id}' requires macOS Xcode toolchain"
        return (
            ModuleCheckPlan(mod.id, mod.path, "swift", "apple-xcode", ("make", "check-apple"), prop_budget),
            None,
        )
    return None, (
        f"MODULE-CHECK: no SwiftPM Package.swift or Xcode Swift sources found for module '{mod.id}' under '{mod.path}'"
    )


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
    cmd = ("pnpm", "--filter", mod.id, "test")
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


def _execute_subprocess_plan(root: Path, plan: ModuleCheckPlan) -> ModuleCheckResult:
    env = dict(os.environ)
    if plan.prop_budget is not None:
        env["PROP_BUDGET"] = plan.prop_budget
    try:
        proc = subprocess.run(list(plan.command), cwd=root, capture_output=True, text=True, env=env, check=False)
    except FileNotFoundError as exc:
        err = f"MODULE-CHECK: {plan.module_id}/{plan.language} missing required executable '{plan.command[0]}' ({exc})"
        res_file = _write_result_record(root, plan, status="fail", detail=err)
        return ModuleCheckResult(plan, (err,), "", res_file)
    combined = "\n".join(part for part in (proc.stdout.strip(), proc.stderr.strip()) if part)
    zero_tests = detect_zero_tests(plan.runner, combined)
    ok = proc.returncode == 0 and not zero_tests
    res_file = _write_result_record(root, plan, status="pass" if ok else "fail", detail=combined)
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


def configure_module_check_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo module-check`."""
    parser.add_argument("--module", required=True, help="Module ID declared in the module registry")
    parser.add_argument("--lang", required=True, help="Language declared for the module")
    parser.add_argument("--prop-budget", default=None, help="Optional property budget (pr or nightly)")
    parser.add_argument("--dry-run", action="store_true", help="Validate and print dispatch plan without running")
    parser.add_argument("--registry", type=Path, default=None, help="Override module registry path")


def run_module_check_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo module-check` from CLI arguments."""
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
