"""Pinned TLC formal-check canary runner and output evaluator (FORM-01, Task 025)."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from .toolchain import load_toolchain_config

FORMAL_FIXTURES_REL = Path("tools/repo/formal")
DEFAULT_FORMAL_OUTPUT_REL = Path("build/formal")
TLC_PINNED_FLAGS: tuple[str, ...] = ("-workers", "1", "-fp", "0", "-lncheck", "final")
DEFAULT_TLC_TIMEOUT_SECONDS = 120

STATES_LINE_RE = re.compile(r"(\d+)\s+states generated,\s+(\d+)\s+distinct states found,\s+(\d+)\s+states left")
INITIAL_STATES_RE = re.compile(r"Finished computing initial states:\s+(\d+)\s+distinct state")
DEPTH_RE = re.compile(r"The depth of the complete state graph search is\s+(\d+)\.")
INVARIANT_VIOLATION_RE = re.compile(r"Error:\s+Invariant\s+([A-Za-z0-9_]+)\s+is violated\.")
DEADLOCK_RE = re.compile(r"Error:\s+Deadlock reached\.")
TRACE_STATE_RE = re.compile(r"^State\s+(\d+):\s+<(.+)>\s*$", re.MULTILINE)


class FormalVerdictStatus(Enum):
    """Explicit FORM-01 model-checking outcome."""

    PASS = "pass"
    COUNTEREXAMPLE = "counterexample"
    ZERO_STATES = "zero_states"
    TIMEOUT = "timeout"
    ERROR = "error"


@dataclass(frozen=True)
class FormalRunVerdict:
    """Pure parsed evaluation of one TLC execution."""

    status: FormalVerdictStatus
    ok: bool
    returncode: int | None
    states_generated: int
    distinct_states: int
    initial_states: int
    search_depth: int | None
    violated_invariant: str | None
    deadlock_detected: bool
    counterexample_states: tuple[str, ...]
    detail: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize verdict to JSON-compatible dictionary."""
        return {
            "status": self.status.value,
            "ok": self.ok,
            "returncode": self.returncode,
            "states_generated": self.states_generated,
            "distinct_states": self.distinct_states,
            "initial_states": self.initial_states,
            "search_depth": self.search_depth,
            "violated_invariant": self.violated_invariant,
            "deadlock_detected": self.deadlock_detected,
            "counterexample_states": list(self.counterexample_states),
            "detail": self.detail,
        }


@dataclass(frozen=True)
class FormalToolchainPins:
    """Authoritative tla2tools and Temurin JRE pins loaded from toolchain.json."""

    tla2tools_version: str
    tlc_version: str
    tla2tools_url: str
    tla2tools_sha256: str
    jre_version: str
    jre_platforms: dict[str, dict[str, str]]


def load_formal_pins(root: Path) -> tuple[FormalToolchainPins | None, list[str]]:
    """Load tla2tools and Temurin JRE pins from tools/repo/toolchain.json."""
    cfg, errors = load_toolchain_config(root)
    if errors or cfg is None:
        return None, errors
    pinned = cfg.get("pinned_check_tools", {})
    tla_cfg = pinned.get("tla2tools") if isinstance(pinned, dict) else None
    jre_cfg = pinned.get("temurin_jre") if isinstance(pinned, dict) else None
    if not isinstance(tla_cfg, dict) or not isinstance(jre_cfg, dict):
        return None, ["FORM-01: tools/repo/toolchain.json is missing pinned_check_tools.{tla2tools,temurin_jre}"]
    platforms = jre_cfg.get("platforms")
    if not isinstance(platforms, dict) or not platforms:
        return None, ["FORM-01: tools/repo/toolchain.json temurin_jre.platforms is missing"]
    return (
        FormalToolchainPins(
            tla2tools_version=str(tla_cfg.get("exact", "")).strip(),
            tlc_version=str(tla_cfg.get("tlc_version", "")).strip(),
            tla2tools_url=str(tla_cfg.get("url", "")).strip(),
            tla2tools_sha256=str(tla_cfg.get("sha256", "")).strip(),
            jre_version=str(jre_cfg.get("exact", "")).strip(),
            jre_platforms={
                str(k): {str(sk): str(sv) for sk, sv in v.items()} for k, v in platforms.items() if isinstance(v, dict)
            },
        ),
        [],
    )


def evaluate_tlc_output(
    stdout: str,
    stderr: str,
    returncode: int | None,
    *,
    timed_out: bool = False,
    require_explored_states: bool = True,
) -> FormalRunVerdict:
    """Pure parser and policy evaluator for one TLC run (fail-closed on 0 states or timeout)."""
    combined = "\n".join(part for part in (stdout, stderr) if part)
    states_match = STATES_LINE_RE.search(combined)
    states_generated = int(states_match.group(1)) if states_match else 0
    distinct_states = int(states_match.group(2)) if states_match else 0
    init_match = INITIAL_STATES_RE.search(combined)
    initial_states = int(init_match.group(1)) if init_match else 0
    depth_match = DEPTH_RE.search(combined)
    search_depth = int(depth_match.group(1)) if depth_match else None
    inv_match = INVARIANT_VIOLATION_RE.search(combined)
    violated_invariant = inv_match.group(1) if inv_match else None
    deadlock_detected = DEADLOCK_RE.search(combined) is not None
    trace_states = tuple(f"State {m.group(1)}: <{m.group(2)}>" for m in TRACE_STATE_RE.finditer(combined))

    if timed_out:
        return FormalRunVerdict(
            FormalVerdictStatus.TIMEOUT,
            False,
            returncode,
            states_generated,
            distinct_states,
            initial_states,
            search_depth,
            violated_invariant,
            deadlock_detected,
            trace_states,
            "FORM-01: TLC model-checking run exceeded wall-clock timeout",
        )
    if violated_invariant is not None or deadlock_detected:
        reason = f"invariant '{violated_invariant}' violated" if violated_invariant is not None else "deadlock reached"
        return FormalRunVerdict(
            FormalVerdictStatus.COUNTEREXAMPLE,
            False,
            returncode,
            states_generated,
            distinct_states,
            initial_states,
            search_depth,
            violated_invariant,
            deadlock_detected,
            trace_states,
            f"FORM-01: counterexample reported ({reason}; trace_states={len(trace_states)})",
        )
    if returncode != 0:
        return FormalRunVerdict(
            FormalVerdictStatus.ERROR,
            False,
            returncode,
            states_generated,
            distinct_states,
            initial_states,
            search_depth,
            None,
            False,
            trace_states,
            f"FORM-01: TLC exited with non-zero status {returncode}",
        )
    if require_explored_states and (distinct_states <= 0 or states_generated <= 0):
        return FormalRunVerdict(
            FormalVerdictStatus.ZERO_STATES,
            False,
            returncode,
            states_generated,
            distinct_states,
            initial_states,
            search_depth,
            None,
            False,
            trace_states,
            "FORM-01: model explored zero states (distinct_states=0); zero-state runs must fail",
        )
    return FormalRunVerdict(
        FormalVerdictStatus.PASS,
        True,
        returncode,
        states_generated,
        distinct_states,
        initial_states,
        search_depth,
        None,
        False,
        trace_states,
        f"FORM-01: OK (states_generated={states_generated}, distinct_states={distinct_states}, depth={search_depth})",
    )


def _formal_cache_dir() -> Path:
    override = os.environ.get("UNPOLAR_FORMAL_CACHE_DIR", "").strip()
    if override:
        return Path(override)
    return Path.home() / ".cache" / "unpolar" / "formal"


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_tla2tools_jar(pins: FormalToolchainPins) -> tuple[Path | None, str | None]:
    env_jar = os.environ.get("UNPOLAR_TLA2TOOLS_JAR", "").strip()
    if env_jar:
        candidate = Path(env_jar)
        if not candidate.is_file():
            return None, f"FORM-01: UNPOLAR_TLA2TOOLS_JAR '{env_jar}' does not exist"
        actual = _sha256_file(candidate)
        if actual != pins.tla2tools_sha256:
            return None, (
                f"FORM-01: UNPOLAR_TLA2TOOLS_JAR SHA-256 mismatch (got {actual}, expected {pins.tla2tools_sha256})"
            )
        return candidate, None

    cache_dir = _formal_cache_dir() / f"tla2tools-{pins.tla2tools_version}"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached_jar = cache_dir / "tla2tools.jar"
    with (cache_dir / ".download.lock").open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        if cached_jar.is_file() and _sha256_file(cached_jar) == pins.tla2tools_sha256:
            return cached_jar, None
        with tempfile.TemporaryDirectory(prefix="tla2tools-", dir=cache_dir) as tmp:
            tmp_jar = Path(tmp) / "tla2tools.jar"
            try:
                urllib.request.urlretrieve(pins.tla2tools_url, tmp_jar)
            except OSError as exc:
                return None, f"FORM-01: failed to download tla2tools.jar ({exc})"
            actual = _sha256_file(tmp_jar)
            if actual != pins.tla2tools_sha256:
                return None, f"FORM-01: tla2tools.jar SHA-256 mismatch (got {actual}, expected {pins.tla2tools_sha256})"
            tmp_jar.replace(cached_jar)
    return cached_jar, None


def _current_platform_key() -> str:
    sys_name = platform.system().lower()
    machine = platform.machine().lower()
    if machine == "amd64":
        machine = "x86_64"
    elif machine == "arm64" and sys_name == "linux":
        machine = "aarch64"
    return f"{sys_name}/{machine}"


def _resolve_java_binary(pins: FormalToolchainPins) -> tuple[Path | None, str | None]:
    env_java = os.environ.get("UNPOLAR_JAVA_BIN", "").strip()
    if env_java:
        candidate = Path(env_java)
        if not (candidate.is_file() and os.access(candidate, os.X_OK)):
            return None, f"FORM-01: UNPOLAR_JAVA_BIN '{env_java}' is not executable"
        return candidate, None

    plat_key = _current_platform_key()
    spec = pins.jre_platforms.get(plat_key)
    if spec is None:
        return None, f"FORM-01: unsupported platform '{plat_key}' for pinned Temurin JRE"

    cache_dir = _formal_cache_dir() / f"temurin-{pins.jre_version}-{plat_key.replace('/', '-')}"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached_java = cache_dir / spec["java_rel"]
    with (cache_dir / ".download.lock").open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        if cached_java.is_file() and os.access(cached_java, os.X_OK):
            return cached_java, None
        with tempfile.TemporaryDirectory(prefix="temurin-", dir=cache_dir) as tmp:
            tmp_path = Path(tmp)
            archive = tmp_path / "jre.tar.gz"
            try:
                urllib.request.urlretrieve(spec["url"], archive)
            except OSError as exc:
                return None, f"FORM-01: failed to download Temurin JRE ({exc})"
            actual = _sha256_file(archive)
            if actual != spec["sha256"]:
                return None, f"FORM-01: Temurin JRE SHA-256 mismatch (got {actual}, expected {spec['sha256']})"
            with tarfile.open(archive, "r:gz") as tf:
                tf.extractall(path=tmp_path, filter="data")
            extracted_root = next((p for p in tmp_path.iterdir() if p.is_dir()), None)
            if extracted_root is None:
                return None, "FORM-01: extracted Temurin JRE archive contained no directory"
            dest_root = cache_dir / extracted_root.name
            if dest_root.exists():
                shutil.rmtree(dest_root)
            extracted_root.replace(dest_root)
            if cached_java.is_file():
                cached_java.chmod(cached_java.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    if not (cached_java.is_file() and os.access(cached_java, os.X_OK)):
        return None, f"FORM-01: Temurin java binary missing at '{spec['java_rel']}'"
    return cached_java, None


def run_tlc_model(
    root: Path,
    spec_path: Path,
    config_path: Path,
    *,
    timeout_seconds: int = DEFAULT_TLC_TIMEOUT_SECONDS,
    require_explored_states: bool = True,
) -> tuple[FormalRunVerdict | None, list[str]]:
    """Run pinned TLC on one TLA+ spec/config pair and evaluate its output."""
    pins, pin_errs = load_formal_pins(root)
    if pin_errs or pins is None:
        return None, pin_errs
    if not spec_path.is_file():
        return None, [f"FORM-01: missing TLA+ spec '{spec_path}'"]
    if not config_path.is_file():
        return None, [f"FORM-01: missing TLC config '{config_path}'"]

    jar_path, jar_err = _resolve_tla2tools_jar(pins)
    if jar_err or jar_path is None:
        return None, [jar_err or "FORM-01: failed to resolve tla2tools.jar"]
    java_path, java_err = _resolve_java_binary(pins)
    if java_err or java_path is None:
        return None, [java_err or "FORM-01: failed to resolve pinned Java runtime"]

    with tempfile.TemporaryDirectory(prefix="unpolar-tlc-") as tmp:
        tmp_path = Path(tmp)
        cmd = [
            str(java_path),
            f"-Djava.io.tmpdir={tmp_path / 'jtmp'}",
            f"-DTLA-Library={spec_path.resolve().parent}",
            "-XX:+UseParallelGC",
            "-cp",
            str(jar_path),
            "tlc2.TLC",
            *TLC_PINNED_FLAGS,
            "-metadir",
            str(tmp_path / "meta"),
            "-config",
            str(config_path.resolve()),
            str(spec_path.resolve()),
        ]
        (tmp_path / "jtmp").mkdir()
        try:
            proc = subprocess.run(
                cmd,
                cwd=tmp_path,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            return (
                evaluate_tlc_output(
                    out,
                    err,
                    None,
                    timed_out=True,
                    require_explored_states=require_explored_states,
                ),
                [],
            )
        return (
            evaluate_tlc_output(
                proc.stdout,
                proc.stderr,
                proc.returncode,
                timed_out=False,
                require_explored_states=require_explored_states,
            ),
            [],
        )


def run_formal_canary(
    root: Path,
    *,
    output_dir: Path | None = None,
    timeout_seconds: int = DEFAULT_TLC_TIMEOUT_SECONDS,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Run the 3 bounded R1 FORM-01 canary checks (pass, counterexample, zero-states)."""
    pins, pin_errs = load_formal_pins(root)
    if pin_errs or pins is None:
        return None, pin_errs

    fixtures_dir = root / FORMAL_FIXTURES_REL
    cases = (
        ("bounded_pass", "BoundedGateCanary.tla", "BoundedGateCanary.cfg"),
        ("invariant_violation", "BoundedGateViolationCanary.tla", "BoundedGateViolationCanary.cfg"),
        ("zero_states", "ZeroStatesCanary.tla", "ZeroStatesCanary.cfg"),
    )
    verdicts: dict[str, FormalRunVerdict] = {}
    for case_id, tla_name, cfg_name in cases:
        verdict, errs = run_tlc_model(
            root,
            fixtures_dir / tla_name,
            fixtures_dir / cfg_name,
            timeout_seconds=timeout_seconds,
        )
        if errs or verdict is None:
            return None, errs
        verdicts[case_id] = verdict

    errors: list[str] = []
    pass_v = verdicts["bounded_pass"]
    if not pass_v.ok or pass_v.distinct_states <= 0:
        errors.append(f"FORM-01: bounded passing canary failed ({pass_v.detail})")

    viol_v = verdicts["invariant_violation"]
    if (
        viol_v.ok
        or viol_v.status is not FormalVerdictStatus.COUNTEREXAMPLE
        or viol_v.violated_invariant != "AuthRequiresActive"
        or not viol_v.counterexample_states
    ):
        errors.append(f"FORM-01: invariant-violation canary did not report expected counterexample ({viol_v.detail})")

    zero_v = verdicts["zero_states"]
    if zero_v.ok or zero_v.status is not FormalVerdictStatus.ZERO_STATES or zero_v.distinct_states != 0:
        errors.append(f"FORM-01: zero-states canary did not fail closed ({zero_v.detail})")

    summary: dict[str, Any] = {
        "schema_version": 1,
        "gate": "FORM-01",
        "tla2tools_version": pins.tla2tools_version,
        "tlc_version": pins.tlc_version,
        "tla2tools_sha256": pins.tla2tools_sha256,
        "jre_version": pins.jre_version,
        "pinned_flags": list(TLC_PINNED_FLAGS),
        "proof_bounds": {"MaxRev": 2, "timeout_seconds": timeout_seconds},
        "ok": not errors,
        "cases": {cid: v.to_dict() for cid, v in verdicts.items()},
        "errors": errors,
    }
    out_root = output_dir if output_dir is not None else (root / DEFAULT_FORMAL_OUTPUT_REL)
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "formal-canary-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary, errors


def run_formal_canary_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-formal-canary` from CLI arguments."""
    out_dir = None
    if args.output_dir is not None:
        out_dir = args.output_dir if args.output_dir.is_absolute() else (root / args.output_dir)

    if args.spec is not None:
        if args.config is None:
            print("FORM-01: --config is required when --spec is supplied", file=sys.stderr)
            return 1
        spec_p = args.spec if args.spec.is_absolute() else (root / args.spec)
        cfg_p = args.config if args.config.is_absolute() else (root / args.config)
        verdict, errs = run_tlc_model(
            root,
            spec_p,
            cfg_p,
            timeout_seconds=args.timeout_seconds,
            require_explored_states=not args.allow_zero_states_for_test,
        )
        if errs or verdict is None:
            for err in errs:
                print(err, file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(verdict.to_dict(), indent=2))
        else:
            stream = sys.stdout if verdict.ok else sys.stderr
            print(verdict.detail, file=stream)
        return 0 if verdict.ok else 1

    summary, errs = run_formal_canary(root, output_dir=out_dir, timeout_seconds=args.timeout_seconds)
    if summary is not None and args.json:
        print(json.dumps(summary, indent=2))
    if errs:
        for err in errs:
            print(err, file=sys.stderr)
        return 1
    if not args.json and summary is not None:
        passed = summary["cases"]["bounded_pass"]
        viol = summary["cases"]["invariant_violation"]
        print(
            f"FORM-01: OK (tla2tools={summary['tla2tools_version']}, jre={summary['jre_version']}, "
            f"pass_states={passed['distinct_states']}, "
            f"counterexample={viol['violated_invariant']}[{len(viol['counterexample_states'])}], "
            "zero_states_rejected=true)"
        )
    return 0


def register_formal_cli(
    subparsers: Any,
    commands: dict[str, Callable[[Path, argparse.Namespace], int]],
) -> None:
    """Register `check-formal-canary` subcommand and handler."""
    parser = subparsers.add_parser(
        "check-formal-canary",
        help="Run pinned TLC FORM-01 bounded state-machine canary (Task 025)",
    )
    parser.add_argument("--spec", type=Path, default=None, help="Run a single TLA+ specification file")
    parser.add_argument("--config", type=Path, default=None, help="TLC .cfg file for --spec")
    parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=DEFAULT_TLC_TIMEOUT_SECONDS,
        help="Hard wall-clock timeout per TLC run in seconds",
    )
    parser.add_argument("--output-dir", type=Path, default=None, help="Directory for JSON summary artifact")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--allow-zero-states-for-test", action="store_true", help=argparse.SUPPRESS)
    commands["check-formal-canary"] = run_formal_canary_cli
