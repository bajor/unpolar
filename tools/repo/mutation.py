"""Maintained MUT-01 mutation runner wrapper (StrykerJS + Muter) and §27.4 evaluator (Task 025)."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .ownership import REGISTRY_FILENAME, load_module_registry
from .toolchain import load_toolchain_config

DEFAULT_MUTATION_OUTPUT_REL = Path("build/mutation")
DEFAULT_MUTATION_TIMEOUT_SECONDS = 300
STRYKER_PLUGINS: tuple[str, ...] = (
    "@stryker-mutator/vitest-runner",
    "@stryker-mutator/typescript-checker",
)


@dataclass(frozen=True)
class RegisteredMutationTarget:
    """Authoritative nonempty R1 mutation target for one module and language."""

    module_id: str
    language: str
    files: tuple[str, ...]
    advisory: bool
    tsconfig: str | None = None
    swift_test_filter: str | None = None


REGISTERED_MUTATION_TARGETS: dict[tuple[str, str], RegisteredMutationTarget] = {
    ("shared-contracts", "typescript"): RegisteredMutationTarget(
        module_id="shared-contracts",
        language="typescript",
        files=("shared/contracts/ts/src/schemaVersion.ts",),
        advisory=False,
        tsconfig="shared/contracts/ts/tsconfig.json",
    ),
    ("shared-contracts", "swift"): RegisteredMutationTarget(
        module_id="shared-contracts",
        language="swift",
        files=("shared/contracts/swift/Sources/ContractSchemaVersion.swift",),
        advisory=True,
        swift_test_filter=r"^SharedContractsTests\.",
    ),
    ("consent", "swift"): RegisteredMutationTarget(
        module_id="consent",
        language="swift",
        files=("features/consent/swift/Domain/AgreementState.swift",),
        advisory=True,
        swift_test_filter=r"^ConsentTests\.",
    ),
}


@dataclass(frozen=True)
class MutationToolchainPins:
    """Authoritative Stryker and Muter pins from tools/repo/toolchain.json."""

    stryker_version: str
    stryker_packages: tuple[str, ...]
    muter_version: str
    muter_url: str
    muter_sha256: str


@dataclass(frozen=True)
class MutationEvaluation:
    """Strict section 27.4 classification of mutation tool output."""

    tool: str
    ok: bool
    killed: int
    survived: int
    no_coverage: int
    invalid: int
    timeout: int
    runtime_error: int
    other_unresolved: int
    valid_executed: int
    effective_kill_rate_pct: float | None
    errors: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize evaluation summary as JSON-compatible dict."""
        return {
            "tool": self.tool,
            "ok": self.ok,
            "killed": self.killed,
            "survived": self.survived,
            "no_coverage": self.no_coverage,
            "invalid": self.invalid,
            "timeout": self.timeout,
            "runtime_error": self.runtime_error,
            "other_unresolved": self.other_unresolved,
            "valid_executed": self.valid_executed,
            "effective_kill_rate_pct": self.effective_kill_rate_pct,
            "errors": list(self.errors),
        }


def load_mutation_pins(root: Path) -> tuple[MutationToolchainPins | None, list[str]]:
    """Load Stryker and Muter pins from tools/repo/toolchain.json."""
    cfg, errors = load_toolchain_config(root)
    if errors or cfg is None:
        return None, errors
    pinned = cfg.get("pinned_check_tools", {})
    stryker_cfg = pinned.get("stryker") if isinstance(pinned, dict) else None
    muter_cfg = pinned.get("muter") if isinstance(pinned, dict) else None
    if not isinstance(stryker_cfg, dict) or not isinstance(muter_cfg, dict):
        return None, ["MUT-01: tools/repo/toolchain.json is missing pinned_check_tools.{stryker,muter}"]
    pkgs = tuple(str(p).strip() for p in (stryker_cfg.get("packages") or []) if str(p).strip())
    return (
        MutationToolchainPins(
            stryker_version=str(stryker_cfg.get("exact", "")).strip(),
            stryker_packages=pkgs,
            muter_version=str(muter_cfg.get("exact", "")).strip(),
            muter_url=str(muter_cfg.get("url", "")).strip(),
            muter_sha256=str(muter_cfg.get("sha256", "")).strip(),
        ),
        [],
    )


def _finalize_evaluation(
    *,
    tool: str,
    killed: int,
    survived: int,
    no_coverage: int,
    invalid: int,
    timeout: int,
    runtime_error: int,
    other_unresolved: int,
    allow_timeouts: bool = False,
) -> MutationEvaluation:
    valid_executed = killed + survived + no_coverage
    errors: list[str] = []
    if valid_executed <= 0:
        errors.append(f"MUT-01 ({tool}): zero valid mutants executed (invalid={invalid}, timeout={timeout})")
    if timeout > 0 and not allow_timeouts:
        errors.append(f"MUT-01 ({tool}): {timeout} mutant(s) timed out; timeouts make nightly validation nonpassing")
    if runtime_error > 0:
        errors.append(
            f"MUT-01 ({tool}): {runtime_error} mutant(s) hit runtimeError; unresolved crashes cannot count as killed"
        )
    if other_unresolved > 0:
        errors.append(f"MUT-01 ({tool}): {other_unresolved} unresolved/skipped mutant(s) reported")
    rate = round((killed / valid_executed) * 100.0, 2) if valid_executed > 0 else None
    return MutationEvaluation(
        tool=tool,
        ok=not errors,
        killed=killed,
        survived=survived,
        no_coverage=no_coverage,
        invalid=invalid,
        timeout=timeout,
        runtime_error=runtime_error,
        other_unresolved=other_unresolved,
        valid_executed=valid_executed,
        effective_kill_rate_pct=rate,
        errors=tuple(errors),
    )


def evaluate_stryker_report(
    report: dict[str, Any],
    *,
    count_compile_error_as_killed: bool = False,
    allow_timeouts: bool = False,
) -> MutationEvaluation:
    """Evaluate a Stryker JSON report strictly under section 27.4 rules."""
    killed = survived = no_coverage = invalid = timeout = runtime_error = other = 0
    files_map = report.get("files") if isinstance(report, dict) else None
    if isinstance(files_map, dict):
        for entry in files_map.values():
            mutants = entry.get("mutants", []) if isinstance(entry, dict) else []
            for mut in mutants if isinstance(mutants, list) else []:
                status = str(mut.get("status", "")).strip() if isinstance(mut, dict) else ""
                if status == "Killed":
                    killed += 1
                elif status == "Survived":
                    survived += 1
                elif status == "NoCoverage":
                    no_coverage += 1
                elif status == "CompileError":
                    if count_compile_error_as_killed:
                        killed += 1
                    else:
                        invalid += 1
                elif status == "Timeout":
                    timeout += 1
                elif status == "RuntimeError":
                    runtime_error += 1
                else:
                    other += 1
    return _finalize_evaluation(
        tool="stryker",
        killed=killed,
        survived=survived,
        no_coverage=no_coverage,
        invalid=invalid,
        timeout=timeout,
        runtime_error=runtime_error,
        other_unresolved=other,
        allow_timeouts=allow_timeouts,
    )


def evaluate_muter_report(
    report: dict[str, Any],
    *,
    count_build_error_as_killed: bool = False,
    allow_timeouts: bool = False,
) -> MutationEvaluation:
    """Evaluate a Muter JSON report strictly under section 27.4 rules (ignoring runtimeError kill inflation)."""
    killed = survived = no_coverage = invalid = timeout = runtime_error = other = 0
    file_reports = report.get("fileReports") if isinstance(report, dict) else None
    if isinstance(file_reports, list):
        for f_rep in file_reports:
            ops = f_rep.get("appliedOperators", []) if isinstance(f_rep, dict) else []
            for op in ops if isinstance(ops, list) else []:
                outcome = str(op.get("testSuiteOutcome", "")).strip() if isinstance(op, dict) else ""
                if outcome == "failed":
                    killed += 1
                elif outcome == "passed":
                    survived += 1
                elif outcome == "noCoverage":
                    no_coverage += 1
                elif outcome == "buildError":
                    if count_build_error_as_killed:
                        killed += 1
                    else:
                        invalid += 1
                elif outcome == "timeout":
                    timeout += 1
                elif outcome == "runtimeError":
                    runtime_error += 1
                else:
                    other += 1
    return _finalize_evaluation(
        tool="muter",
        killed=killed,
        survived=survived,
        no_coverage=no_coverage,
        invalid=invalid,
        timeout=timeout,
        runtime_error=runtime_error,
        other_unresolved=other,
        allow_timeouts=allow_timeouts,
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_muter_binary(pins: MutationToolchainPins) -> tuple[Path | None, str | None]:
    """Resolve or download SHA-256-verified muter binary on macOS."""
    if platform.system().lower() != "darwin":
        return None, "MUT-01: Swift muter requires macOS (Darwin); never passes as a stub on Linux"

    env_bin = os.environ.get("UNPOLAR_MUTER_BIN", "").strip()
    if env_bin:
        candidate = Path(env_bin)
        if not (candidate.is_file() and os.access(candidate, os.X_OK)):
            return None, f"MUT-01: UNPOLAR_MUTER_BIN '{env_bin}' is not executable"
        return candidate, None

    cache_override = os.environ.get("UNPOLAR_MUTER_CACHE_DIR", "").strip()
    cache_dir = Path(cache_override) if cache_override else (Path.home() / ".cache/unpolar/muter" / pins.muter_version)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached_bin = cache_dir / "muter"

    with (cache_dir / ".download.lock").open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        if cached_bin.is_file() and os.access(cached_bin, os.X_OK):
            return cached_bin, None
        with tempfile.TemporaryDirectory(prefix="muter-", dir=cache_dir) as tmp:
            tmp_path = Path(tmp)
            tarball = tmp_path / "muter.tar.gz"
            try:
                urllib.request.urlretrieve(pins.muter_url, tarball)
            except OSError as exc:
                return None, f"MUT-01: failed to download muter {pins.muter_version} ({exc})"
            actual = _sha256_file(tarball)
            if actual != pins.muter_sha256:
                return None, f"MUT-01: muter tarball SHA-256 mismatch (got {actual}, expected {pins.muter_sha256})"
            with tarfile.open(tarball, "r:gz") as tf:
                tf.extract(tf.getmember("muter"), path=tmp_path, filter="data")
            extracted = tmp_path / "muter"
            if not extracted.is_file():
                return None, "MUT-01: muter binary missing after archive extraction"
            extracted.chmod(extracted.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            extracted.replace(cached_bin)
    return cached_bin, None


def resolve_mutation_target(
    root: Path,
    *,
    module_id: str,
    language: str,
    files_override: tuple[str, ...] = (),
    tsconfig_override: str | None = None,
    swift_filter_override: str | None = None,
    work_dir: Path | None = None,
) -> tuple[RegisteredMutationTarget | None, list[str]]:
    """Validate module/language mutation registration and ensure nonempty source files."""
    cleaned_mod = module_id.strip()
    cleaned_lang = language.strip()
    if cleaned_lang == "python":
        return None, [
            "MUT-01: Python/training-language mutation (mutmut) is excluded in R1 "
            "(card 025: no R1 training feature exists)"
        ]
    if cleaned_lang not in ("typescript", "swift"):
        return None, [f"MUT-01: unsupported language '{cleaned_lang}' (expected typescript or swift)"]

    if files_override and work_dir is not None:
        return (
            RegisteredMutationTarget(
                module_id=cleaned_mod,
                language=cleaned_lang,
                files=files_override,
                advisory=cleaned_lang == "swift",
                tsconfig=tsconfig_override,
                swift_test_filter=swift_filter_override,
            ),
            [],
        )

    registry, reg_errs = load_module_registry(root)
    if reg_errs or registry is None:
        return None, reg_errs
    mod_by_id = {m.id: m for m in registry.modules}
    mod = mod_by_id.get(cleaned_mod)
    if mod is None:
        return None, [f"MUT-01: unknown module '{cleaned_mod}' (not declared in {REGISTRY_FILENAME})"]
    if cleaned_lang not in mod.languages:
        return None, [f"MUT-01: module '{cleaned_mod}' does not declare language '{cleaned_lang}'"]

    registered = REGISTERED_MUTATION_TARGETS.get((cleaned_mod, cleaned_lang))
    if registered is None:
        return None, [f"MUT-01: no nonempty mutation target registered for '{cleaned_mod}/{cleaned_lang}'"]

    files = files_override or registered.files
    if not files:
        return None, [f"MUT-01: empty file list for '{cleaned_mod}/{cleaned_lang}'"]
    missing = [rel for rel in files if not (root / rel).is_file()]
    if missing:
        return None, [f"MUT-01: missing mutation target file(s): {', '.join(missing)}"]
    return (
        RegisteredMutationTarget(
            module_id=registered.module_id,
            language=registered.language,
            files=files,
            advisory=registered.advisory,
            tsconfig=tsconfig_override or registered.tsconfig,
            swift_test_filter=swift_filter_override or registered.swift_test_filter,
        ),
        [],
    )


def _run_stryker_target(
    root: Path,
    pins: MutationToolchainPins,
    target: RegisteredMutationTarget,
    *,
    work_dir: Path,
    out_dir: Path,
    timeout_seconds: int,
    mutant_timeout_ms: int,
) -> tuple[dict[str, Any] | None, list[str]]:
    stryker_bin = root / "node_modules" / ".bin" / "stryker"
    if not stryker_bin.is_file():
        return None, ["MUT-01: locked Stryker executable missing at node_modules/.bin/stryker; run 'make sync-ts'"]

    raw_report = out_dir / f"{target.module_id}-typescript-stryker.json"
    stryker_tmp = work_dir / f".stryker-tmp-{target.module_id}"
    with tempfile.TemporaryDirectory(prefix="unpolar-stryker-") as tmp:
        tmp_path = Path(tmp)
        cfg_path = tmp_path / "stryker.config.json"
        stryker_cfg: dict[str, Any] = {
            "plugins": list(STRYKER_PLUGINS),
            "testRunner": "vitest",
            "checkers": ["typescript"],
            "tsconfigFile": target.tsconfig or "tsconfig.json",
            "mutate": list(target.files),
            "ignorePatterns": [
                ".build",
                ".venv",
                ".git",
                ".swiftpm",
                ".ruff_cache",
                ".stryker-tmp-*",
                ".agents",
                ".claude",
                ".codex",
                ".entire",
                "build",
                "Unpolar.xcodeproj",
                "platform/apple",
                "docs",
                "performance",
                "perf",
                "tools",
            ],
            "reporters": ["json", "clear-text"],
            "jsonReporter": {"fileName": str(raw_report.resolve())},
            "concurrency": 2,
            "timeoutMS": mutant_timeout_ms,
            "timeoutFactor": 1.5,
            "disableTypeChecks": False,
            "tempDirName": str(stryker_tmp.resolve()),
        }
        cfg_path.write_text(json.dumps(stryker_cfg, indent=2) + "\n", encoding="utf-8")
        try:
            proc = subprocess.run(
                [str(stryker_bin), "run", str(cfg_path)],
                cwd=work_dir,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return None, [f"MUT-01 (stryker): worker run timed out after {timeout_seconds}s"]
        finally:
            if stryker_tmp.exists():
                shutil.rmtree(stryker_tmp, ignore_errors=True)

    if not raw_report.is_file():
        detail = (proc.stderr or proc.stdout).strip()
        return None, [f"MUT-01 (stryker): report missing (exit {proc.returncode}): {detail[-400:]}"]

    report_data = json.loads(raw_report.read_text(encoding="utf-8"))
    evaluation = evaluate_stryker_report(report_data)
    errors = list(evaluation.errors)
    if proc.returncode != 0 and not errors:
        errors.append(f"MUT-01 (stryker): exited {proc.returncode}")
    summary = {
        "schema_version": 1,
        "gate": "MUT-01",
        "module": target.module_id,
        "language": "typescript",
        "tool": "stryker",
        "tool_version": pins.stryker_version,
        "files": list(target.files),
        "advisory": target.advisory,
        "ok": not errors,
        "evaluation": evaluation.to_dict(),
        "errors": errors,
    }
    (out_dir / f"{target.module_id}-typescript-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary, errors


def _stage_swift_workspace(src_root: Path, dst_root: Path, files: tuple[str, ...]) -> None:
    """Copy only SwiftPM manifest and source directories so Muter never copies .git/.venv/node_modules."""
    for name in ("Package.swift", "Package.resolved"):
        src = src_root / name
        if src.is_file():
            shutil.copy2(src, dst_root / name)
    for folder in ("shared", "features", "Sources", "Tests"):
        src_dir = src_root / folder
        if src_dir.is_dir():
            shutil.copytree(src_dir, dst_root / folder, ignore=shutil.ignore_patterns("node_modules", "dist", ".build"))
    for rel in files:
        src_file = src_root / rel
        dst_file = dst_root / rel
        if src_file.is_file() and not dst_file.is_file():
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dst_file)


def _run_muter_target(
    root: Path,
    pins: MutationToolchainPins,
    target: RegisteredMutationTarget,
    *,
    work_dir: Path,
    out_dir: Path,
    timeout_seconds: int,
) -> tuple[dict[str, Any] | None, list[str]]:
    muter_bin, bin_err = resolve_muter_binary(pins)
    if bin_err or muter_bin is None:
        return None, [bin_err or "MUT-01: failed to resolve muter binary"]
    swift_bin = shutil.which("swift") or "/usr/bin/swift"
    raw_report = out_dir / f"{target.module_id}-swift-muter.json"

    with tempfile.TemporaryDirectory(prefix="unpolar-muter-") as tmp:
        staged = Path(tmp) / "workspace"
        staged.mkdir()
        _stage_swift_workspace(work_dir, staged, target.files)
        muter_args = ["test"]
        if target.swift_test_filter:
            muter_args.extend(["--filter", target.swift_test_filter])
        conf = {
            "executable": swift_bin,
            "arguments": muter_args,
            "exclude": ["Package.swift", "Tests"],
        }
        (staged / "muter.conf.yml").write_text(yaml.safe_dump(conf, sort_keys=False), encoding="utf-8")
        cmd = [
            str(muter_bin),
            "run",
            "--skip-coverage",
            "--skip-update-check",
            "--format",
            "json",
            "--output",
            str(raw_report.resolve()),
        ]
        for rel in target.files:
            cmd.extend(["--files-to-mutate", rel])
        try:
            proc = subprocess.run(
                cmd,
                cwd=staged,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return None, [f"MUT-01 (muter): worker run timed out after {timeout_seconds}s"]
        finally:
            mutated_copy = Path(f"{staged}_mutated")
            if mutated_copy.exists():
                shutil.rmtree(mutated_copy, ignore_errors=True)

    combined = "\n".join(part for part in (proc.stdout.strip(), proc.stderr.strip()) if part)
    if not raw_report.is_file():
        baseline_compile_abort = "failed to compile" in combined.lower()
        err = (
            f"MUT-01 (muter): baseline aborted on compile-invalid mutant (exit {proc.returncode}; not counted as killed)"
            if baseline_compile_abort
            else f"MUT-01 (muter): report missing (exit {proc.returncode}): {combined[-400:]}"
        )
        return (
            {
                "schema_version": 1,
                "gate": "MUT-01",
                "module": target.module_id,
                "language": "swift",
                "tool": "muter",
                "tool_version": pins.muter_version,
                "files": list(target.files),
                "advisory": target.advisory,
                "ok": False,
                "baseline_compile_abort": baseline_compile_abort,
                "errors": [err],
            },
            [err],
        )

    report_data = json.loads(raw_report.read_text(encoding="utf-8"))
    evaluation = evaluate_muter_report(report_data)
    errors = list(evaluation.errors)
    if proc.returncode != 0 and not errors:
        errors.append(f"MUT-01 (muter): exited {proc.returncode}")
    summary = {
        "schema_version": 1,
        "gate": "MUT-01",
        "module": target.module_id,
        "language": "swift",
        "tool": "muter",
        "tool_version": pins.muter_version,
        "files": list(target.files),
        "advisory": target.advisory,
        "ok": not errors,
        "evaluation": evaluation.to_dict(),
        "errors": errors,
    }
    (out_dir / f"{target.module_id}-swift-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary, errors


def run_module_mutation(
    root: Path,
    *,
    module_id: str,
    language: str,
    files_override: tuple[str, ...] = (),
    tsconfig_override: str | None = None,
    swift_filter_override: str | None = None,
    work_dir: Path | None = None,
    output_dir: Path | None = None,
    timeout_seconds: int = DEFAULT_MUTATION_TIMEOUT_SECONDS,
    mutant_timeout_ms: int = 5000,
    dry_run: bool = False,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Plan and execute `make module-mutation` for a registered R1 target."""
    pins, pin_errs = load_mutation_pins(root)
    if pin_errs or pins is None:
        return None, pin_errs
    target, target_errs = resolve_mutation_target(
        root,
        module_id=module_id,
        language=language,
        files_override=files_override,
        tsconfig_override=tsconfig_override,
        swift_filter_override=swift_filter_override,
        work_dir=work_dir,
    )
    if target_errs or target is None:
        return None, target_errs
    if dry_run:
        return (
            {
                "module": target.module_id,
                "language": target.language,
                "tool": "stryker" if target.language == "typescript" else "muter",
                "tool_version": pins.stryker_version if target.language == "typescript" else pins.muter_version,
                "files": list(target.files),
                "advisory": target.advisory,
            },
            [],
        )

    out_root = output_dir if output_dir is not None else (root / DEFAULT_MUTATION_OUTPUT_REL)
    out_root.mkdir(parents=True, exist_ok=True)
    effective_work = work_dir if work_dir is not None else root
    if target.language == "typescript":
        return _run_stryker_target(
            root,
            pins,
            target,
            work_dir=effective_work,
            out_dir=out_root,
            timeout_seconds=timeout_seconds,
            mutant_timeout_ms=mutant_timeout_ms,
        )
    return _run_muter_target(
        root,
        pins,
        target,
        work_dir=effective_work,
        out_dir=out_root,
        timeout_seconds=timeout_seconds,
    )


def run_module_mutation_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo module-mutation` from CLI arguments."""
    out_dir = None
    if args.output_dir is not None:
        out_dir = args.output_dir if args.output_dir.is_absolute() else (root / args.output_dir)
    work_dir = None
    if args.work_dir is not None:
        work_dir = args.work_dir if args.work_dir.is_absolute() else (root / args.work_dir)
    summary, errors = run_module_mutation(
        root,
        module_id=args.module,
        language=args.lang,
        files_override=tuple(args.files),
        tsconfig_override=args.tsconfig,
        swift_filter_override=args.swift_filter,
        work_dir=work_dir,
        output_dir=out_dir,
        timeout_seconds=args.timeout_seconds,
        mutant_timeout_ms=args.mutant_timeout_ms,
        dry_run=args.dry_run,
    )
    if summary is not None and args.json:
        print(json.dumps(summary, indent=2))
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    if not args.json and summary is not None:
        ev = summary.get("evaluation")
        if isinstance(ev, dict):
            print(
                f"MUT-01: OK ({summary['module']}/{summary['language']} via {summary['tool']} {summary['tool_version']}: "
                f"killed={ev['killed']}, survived={ev['survived']}, invalid={ev['invalid']}, "
                f"timeout={ev['timeout']}, rate={ev['effective_kill_rate_pct']}%)"
            )
        else:
            print(json.dumps(summary, indent=2))
    return 0


def register_mutation_cli(
    subparsers: Any,
    commands: dict[str, Callable[[Path, argparse.Namespace], int]],
) -> None:
    """Register `module-mutation` subcommand and handler."""
    parser = subparsers.add_parser(
        "module-mutation",
        help="Run pinned MUT-01 mutation testing via StrykerJS or Muter (Task 025)",
    )
    parser.add_argument("--module", required=True, help="Registered module ID")
    parser.add_argument("--lang", required=True, help="Language (typescript or swift)")
    parser.add_argument("--files", action="append", default=[], help="Override relative files to mutate")
    parser.add_argument("--tsconfig", default=None, help="Override tsconfig path for Stryker")
    parser.add_argument("--swift-filter", default=None, help="Override swift test --filter for Muter")
    parser.add_argument("--work-dir", type=Path, default=None, help="Override working directory for fixture tests")
    parser.add_argument("--output-dir", type=Path, default=None, help="Directory for JSON mutation artifacts")
    parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=DEFAULT_MUTATION_TIMEOUT_SECONDS,
        help="Hard wall-clock timeout for mutation run",
    )
    parser.add_argument("--mutant-timeout-ms", type=int, default=5000, help="Per-mutant timeoutMS for Stryker")
    parser.add_argument("--dry-run", action="store_true", help="Print resolved mutation plan without executing")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    commands["module-mutation"] = run_module_mutation_cli
