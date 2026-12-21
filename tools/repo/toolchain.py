"""Authoritative toolchain pins and reproducible preflight checks (Task 007)."""

from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import json
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from .governance import (
    APPROVED_YAML_PARSER,
    list_declared_python_dependencies,
    list_locked_packages,
    list_locked_yaml_parsers,
    normalize_package_name,
    read_python_version_pin,
)

TOOLCHAIN_CONFIG_REL = Path("tools/repo/toolchain.json")
SEMVER_RE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")
UV_VER_RE = re.compile(r"\buv\s+(\d+)\.(\d+)(?:\.(\d+))?")
GNU_MAKE_VER_RE = re.compile(r"GNU Make\s+(\d+)\.(\d+)(?:\.(\d+))?")
GIT_VER_RE = re.compile(r"\bgit version\s+(\d+)\.(\d+)(?:\.(\d+))?")
SWIFT_VER_RE = re.compile(r"\bSwift version\s+(\d+)\.(\d+)(?:\.(\d+))?", re.IGNORECASE)
XCODE_VER_RE = re.compile(r"\bXcode\s+(\d+)\.(\d+)(?:\.(\d+))?")
XCODE_BUILD_RE = re.compile(r"Build version\s+(\S+)")
XCODEGEN_VER_RE = re.compile(r"\bVersion:\s+(\d+)\.(\d+)(?:\.(\d+))?")
RUFF_VER_RE = re.compile(r"\bruff\s+(\d+)\.(\d+)(?:\.(\d+))?")
EXACT_LINE_VER_RE = re.compile(r"^\s*(\d+)\.(\d+)(?:\.(\d+))?\s*$", re.MULTILINE)
SDK_RE = re.compile(r"-sdk\s+([a-z]+)(\d+\.\d+(?:\.\d+)?)")
SUBPROCESS_TIMEOUT_SECS = 15


class PlatformKind(Enum):
    """Supported host platforms for toolchain preflight."""

    DARWIN = "darwin"
    LINUX = "linux"


class CheckStatus(Enum):
    """Explicit outcome for each preflight probe."""

    PASS = "pass"
    FAIL = "fail"
    NOT_AVAILABLE_ON_PLATFORM = "not_available_on_platform"
    DEFERRED = "deferred"


@dataclass(frozen=True)
class VersionRange:
    """Inclusive-min, optional exclusive-max semantic version constraint."""

    min_version: tuple[int, int, int]
    max_exclusive: tuple[int, int, int] | None
    spec: str

    def contains(self, version: tuple[int, int, int]) -> bool:
        """Return True when version satisfies min_version <= version < max_exclusive."""
        if version < self.min_version:
            return False
        return not (self.max_exclusive is not None and version >= self.max_exclusive)


@dataclass(frozen=True)
class ToolCheckResult:
    """Immutable preflight probe outcome for one tool or capability."""

    tool: str
    category: str
    status: CheckStatus
    observed: str
    expected: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        """Serialize result as a JSON-compatible dictionary."""
        return {
            "tool": self.tool,
            "category": self.category,
            "status": self.status.value,
            "observed": self.observed,
            "expected": self.expected,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class PreflightReport:
    """Complete deterministic preflight result across portable, Apple, and deferred tools."""

    platform: PlatformKind | None
    platform_name: str
    ok: bool
    portable_results: tuple[ToolCheckResult, ...]
    apple_results: tuple[ToolCheckResult, ...]
    deferred_results: tuple[ToolCheckResult, ...]
    errors: tuple[str, ...]
    summary_line: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize the full report for machine inspection."""
        return {
            "platform": self.platform_name,
            "ok": self.ok,
            "summary": self.summary_line,
            "portable": [r.to_dict() for r in self.portable_results],
            "apple": [r.to_dict() for r in self.apple_results],
            "deferred": [r.to_dict() for r in self.deferred_results],
            "errors": list(self.errors),
        }

    def render_text(self) -> str:
        """Render deterministic human-readable report (caller emits only when ok is True)."""
        lines = [self.summary_line, "Tool versions (portable):"]
        for item in self.portable_results:
            lines.append(f"  - {item.tool}: {item.observed} ({item.expected}) [{item.status.value.upper()}]")

        if self.platform is PlatformKind.DARWIN:
            lines.append("Apple-only checks (darwin):")
            for item in self.apple_results:
                lines.append(f"  - {item.tool}: {item.observed} ({item.expected}) [{item.status.value.upper()}]")
        else:
            lines.append(f"Apple-only checks (not available on this platform: {self.platform_name}):")
            for item in self.apple_results:
                lines.append(f"  - {item.tool}: {item.detail}")

        lines.append("Deferred toolchains (recorded, not installed until used):")
        for item in self.deferred_results:
            lines.append(f"  - {item.tool}: {item.detail}")
        return "\n".join(lines)


def parse_version(text: str) -> tuple[int, int, int] | None:
    """Extract the first major.minor[.patch] version as a 3-tuple."""
    match = SEMVER_RE.search(text)
    if match is None:
        return None
    patch = int(match.group(3)) if match.group(3) is not None else 0
    return (int(match.group(1)), int(match.group(2)), patch)


def format_version(version: tuple[int, int, int]) -> str:
    """Format a 3-tuple version cleanly."""
    return f"{version[0]}.{version[1]}.{version[2]}"


def build_version_range(spec: dict[str, Any], label: str) -> tuple[VersionRange | None, str | None]:
    """Parse a min/max_exclusive version range entry from toolchain.json."""
    raw_min = spec.get("min")
    if not isinstance(raw_min, str):
        return None, f"BOOTSTRAP: toolchain config '{label}' is missing string 'min'"
    min_ver = parse_version(raw_min)
    if min_ver is None:
        return None, f"BOOTSTRAP: toolchain config '{label}' has invalid min '{raw_min}'"
    raw_max = spec.get("max_exclusive")
    max_ver: tuple[int, int, int] | None = None
    if raw_max is not None:
        if not isinstance(raw_max, str):
            return None, f"BOOTSTRAP: toolchain config '{label}' has non-string max_exclusive"
        max_ver = parse_version(raw_max)
        if max_ver is None:
            return None, f"BOOTSTRAP: toolchain config '{label}' has invalid max_exclusive '{raw_max}'"
    display = f">={raw_min},<{raw_max}" if raw_max is not None else f">={raw_min}"
    return VersionRange(min_version=min_ver, max_exclusive=max_ver, spec=display), None


def resolve_platform(target_platform: str = "auto") -> tuple[PlatformKind | None, str, str | None]:
    """Resolve target platform name into a PlatformKind enum plus raw platform label."""
    raw = platform.system().lower() if target_platform == "auto" else target_platform.strip().lower()
    if raw == PlatformKind.DARWIN.value:
        return PlatformKind.DARWIN, raw, None
    if raw == PlatformKind.LINUX.value:
        return PlatformKind.LINUX, raw, None
    return None, raw or "unknown", f"BOOTSTRAP: unsupported platform '{raw}' (expected darwin or linux)"


def load_toolchain_config(root: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """Load tools/repo/toolchain.json via stdlib json (zero second YAML parser)."""
    cfg_path = root / TOOLCHAIN_CONFIG_REL
    if not cfg_path.is_file():
        return None, [f"BOOTSTRAP: {TOOLCHAIN_CONFIG_REL.as_posix()} is missing"]
    try:
        loaded: Any = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"BOOTSTRAP: {TOOLCHAIN_CONFIG_REL.as_posix()} failed to parse ({exc})"]
    if not isinstance(loaded, dict) or loaded.get("schema") != 1:
        return None, [f"BOOTSTRAP: {TOOLCHAIN_CONFIG_REL.as_posix()} must be a schema 1 JSON object"]
    for key in (
        "portable",
        "pinned_check_tools",
        "parser_grammars",
        "apple",
        "deferred",
        "excluded_r1_packages",
    ):
        if key not in loaded:
            return None, [f"BOOTSTRAP: {TOOLCHAIN_CONFIG_REL.as_posix()} is missing '{key}'"]
    return loaded, []


def _run_probe(cmd: list[str]) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=SUBPROCESS_TIMEOUT_SECS,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", str(exc)


def _extract_version(text: str, *, version_pattern: re.Pattern[str] | None) -> tuple[int, int, int] | None:
    if version_pattern is not None:
        match = version_pattern.search(text)
        if match is None:
            return None
        patch = int(match.group(3)) if match.group(3) is not None else 0
        return (int(match.group(1)), int(match.group(2)), patch)
    first_line = text.splitlines()[0] if text else ""
    return parse_version(first_line)


def _probe_cli_tool(
    *,
    tool: str,
    cmd: list[str],
    expected: VersionRange,
    category: str,
    version_pattern: re.Pattern[str] | None = None,
    expected_label: str | None = None,
) -> tuple[ToolCheckResult, str | None]:
    label = expected_label or expected.spec
    if shutil.which(cmd[0]) is None:
        err = (
            f"BOOTSTRAP: missing required tool '{tool}' (expected {label}). "
            f"Safe next step: install {tool} ({label}) and re-run 'make preflight'."
        )
        return ToolCheckResult(tool, category, CheckStatus.FAIL, "missing", label, err), err

    code, stdout, stderr = _run_probe(cmd)
    combined = stdout or stderr
    if code != 0:
        err = f"BOOTSTRAP: tool '{tool}' failed version probe (expected {label}): {combined or f'exit {code}'}"
        return ToolCheckResult(tool, category, CheckStatus.FAIL, "error", label, err), err

    parsed = _extract_version(combined, version_pattern=version_pattern)
    if parsed is None:
        first_line = combined.splitlines()[0] if combined else ""
        err = f"BOOTSTRAP: could not parse version for required tool '{tool}' (expected {label}) from '{first_line}'"
        return ToolCheckResult(tool, category, CheckStatus.FAIL, "unparseable", label, err), err

    observed = format_version(parsed)
    if not expected.contains(parsed):
        err = (
            f"BOOTSTRAP: incompatible '{tool}' version {observed} (expected {label}). "
            f"Safe next step: install {tool} {label} and re-run 'make preflight'."
        )
        return ToolCheckResult(tool, category, CheckStatus.FAIL, observed, label, err), err

    return ToolCheckResult(tool, category, CheckStatus.PASS, observed, label, observed), None


def _matches_python_pin(actual_str: str, pin_text: str) -> bool:
    parts = [part for part in pin_text.strip().split(".") if part]
    if len(parts) >= 3:
        return actual_str == ".".join(parts[:3])
    return actual_str.startswith(f"{pin_text.strip()}.")


def _pin_matches_minor(pin_text: str, expected_minor: str) -> bool:
    return pin_text == expected_minor or pin_text.startswith(f"{expected_minor}.")


def _check_python_pin(
    root: Path,
    portable_cfg: dict[str, Any],
    *,
    pre_sync: bool,
) -> tuple[ToolCheckResult, str | None]:
    py_cfg = portable_cfg.get("python", {})
    vrange, range_err = build_version_range(py_cfg, "portable.python")
    if range_err or vrange is None:
        err = range_err or "BOOTSTRAP: invalid portable.python range"
        return ToolCheckResult("python", "portable", CheckStatus.FAIL, "error", "unknown", err), err

    expected_minor = str(py_cfg.get("pinned_minor", "")).strip()
    if not expected_minor:
        err = "BOOTSTRAP: toolchain config 'portable.python' is missing 'pinned_minor'"
        return ToolCheckResult("python", "portable", CheckStatus.FAIL, "error", vrange.spec, err), err

    pinned_py, pin_err = read_python_version_pin(root)
    expected_label = f"pinned {expected_minor}, {vrange.spec}"
    if pin_err or pinned_py is None:
        err = pin_err or f"BOOTSTRAP: missing Python pin (expected {expected_label})"
        return ToolCheckResult("python", "portable", CheckStatus.FAIL, "missing", expected_label, err), err

    if not _pin_matches_minor(pinned_py, expected_minor):
        err = (
            f"BOOTSTRAP: Python version pin '{pinned_py}' diverges from authoritative "
            f"pinned_minor '{expected_minor}' (expected {expected_label})."
        )
        return ToolCheckResult("python", "portable", CheckStatus.FAIL, pinned_py, expected_label, err), err

    if pre_sync:
        return ToolCheckResult(
            "python", "portable", CheckStatus.PASS, f"pin {pinned_py}", expected_label, pinned_py
        ), None

    actual_tuple = (sys.version_info.major, sys.version_info.minor, sys.version_info.micro)
    actual_str = format_version(actual_tuple)
    if (
        not _matches_python_pin(actual_str, pinned_py)
        or not _matches_python_pin(actual_str, expected_minor)
        or not vrange.contains(actual_tuple)
    ):
        err = f"BOOTSTRAP: incompatible 'python' version {actual_str} (expected {expected_label})."
        return ToolCheckResult("python", "portable", CheckStatus.FAIL, actual_str, expected_label, err), err
    return ToolCheckResult("python", "portable", CheckStatus.PASS, actual_str, expected_label, actual_str), None


def _check_runtime_pyyaml(expected_locked: str, vrange: VersionRange) -> tuple[str, list[str]]:
    errors: list[str] = []
    try:
        yaml_mod = importlib.import_module("yaml")
    except ImportError as exc:
        return "missing", [f"BOOTSTRAP: PyYAML import failed ({exc}); run 'make bootstrap'"]
    observed = str(getattr(yaml_mod, "__version__", "")).strip()
    parsed = parse_version(observed)
    if parsed is None or not vrange.contains(parsed):
        errors.append(f"BOOTSTRAP: incompatible 'pyyaml' version '{observed}' (expected {vrange.spec})")
    if observed != expected_locked:
        errors.append(f"BOOTSTRAP: runtime 'pyyaml' version '{observed}' does not match locked '{expected_locked}'")
    if not hasattr(yaml_mod, "safe_load"):
        errors.append("BOOTSTRAP: PyYAML yaml.safe_load is unavailable")
    return observed or "missing", errors


def _resolve_locked_pin(
    root: Path,
    portable_cfg: dict[str, Any],
    *,
    config_key: str,
    dist_name: str,
) -> tuple[VersionRange | None, str, str, list[str]]:
    """Validate toolchain pin config and compare the tooling lock against expected locked version."""
    pkg_cfg = portable_cfg.get(config_key, {})
    vrange, range_err = build_version_range(pkg_cfg, f"portable.{config_key}")
    expected_locked = str(pkg_cfg.get("locked", "")).strip()
    if range_err or vrange is None or not expected_locked:
        err = range_err or f"BOOTSTRAP: toolchain config 'portable.{config_key}' is missing 'locked' version"
        return None, "", "error", [err]

    locked_pkgs, pkg_errors = list_locked_packages(root)
    errors = list(pkg_errors)
    locked_ver = next((ver for name, ver in locked_pkgs if name == dist_name), "")
    if not pkg_errors:
        parsed_locked = parse_version(locked_ver)
        if parsed_locked is None or not vrange.contains(parsed_locked) or locked_ver != expected_locked:
            errors.append(
                f"BOOTSTRAP: locked '{dist_name}' version '{locked_ver or 'missing'}' does not match "
                f"authoritative pin '{expected_locked}' ({vrange.spec})"
            )
    return vrange, expected_locked, locked_ver or "missing", errors


def _check_pyyaml_pin(
    root: Path,
    portable_cfg: dict[str, Any],
    *,
    pre_sync: bool,
) -> tuple[ToolCheckResult, list[str]]:
    vrange, expected_locked, observed, errors = _resolve_locked_pin(
        root, portable_cfg, config_key="pyyaml", dist_name=APPROVED_YAML_PARSER
    )
    if vrange is None:
        return ToolCheckResult("pyyaml", "portable", CheckStatus.FAIL, "error", "unknown", errors[0]), errors

    parsers, lock_errors = list_locked_yaml_parsers(root)
    errors.extend(lock_errors)
    if not lock_errors and parsers != [APPROVED_YAML_PARSER]:
        errors.append(
            f"OSS-01: tooling lock must pin exactly one YAML parser ('{APPROVED_YAML_PARSER}'); found {parsers}"
        )

    if not pre_sync:
        observed, rt_errors = _check_runtime_pyyaml(expected_locked, vrange)
        errors.extend(rt_errors)

    expected_label = f"{vrange.spec}; locked {expected_locked}; sole YAML parser"
    status = CheckStatus.FAIL if errors else CheckStatus.PASS
    return ToolCheckResult(
        "pyyaml", "portable", status, observed, expected_label, "; ".join(errors) or observed
    ), errors


def _resolve_ruff_binary(root: Path) -> str | None:
    for candidate in (
        root / ".venv" / "bin" / "ruff",
        Path(sys.executable).resolve().parent / "ruff",
    ):
        if candidate.is_file():
            return str(candidate)
    return shutil.which("ruff")


def _check_ruff_pin(
    root: Path,
    portable_cfg: dict[str, Any],
    *,
    pre_sync: bool,
) -> tuple[ToolCheckResult, list[str]]:
    vrange, expected_locked, observed, errors = _resolve_locked_pin(
        root, portable_cfg, config_key="ruff", dist_name="ruff"
    )
    if vrange is None:
        return ToolCheckResult("ruff", "portable", CheckStatus.FAIL, "error", "unknown", errors[0]), errors

    if not pre_sync:
        ruff_bin = _resolve_ruff_binary(root)
        if ruff_bin is None:
            errors.append(f"BOOTSTRAP: missing required tool 'ruff' (expected {vrange.spec}; locked {expected_locked})")
            observed = "missing"
        else:
            code, stdout, stderr = _run_probe([ruff_bin, "--version"])
            parsed = _extract_version(stdout or stderr, version_pattern=RUFF_VER_RE) if code == 0 else None
            if parsed is None:
                errors.append(f"BOOTSTRAP: failed to probe 'ruff --version' (expected {expected_locked})")
                observed = "error"
            else:
                observed = format_version(parsed)
                if not vrange.contains(parsed) or observed != expected_locked:
                    errors.append(
                        f"BOOTSTRAP: runtime 'ruff' version '{observed}' does not match locked '{expected_locked}'"
                    )

    expected_label = f"{vrange.spec}; locked {expected_locked}"
    status = CheckStatus.FAIL if errors else CheckStatus.PASS
    return ToolCheckResult("ruff", "portable", status, observed, expected_label, "; ".join(errors) or observed), errors


def _check_r1_dependency_boundary(
    root: Path,
    excluded_raw: list[Any],
) -> tuple[ToolCheckResult, list[str]]:
    excluded = {normalize_package_name(str(item)) for item in excluded_raw if str(item).strip()}
    declared, decl_errs = list_declared_python_dependencies(root)
    locked_pairs, lock_errs = list_locked_packages(root)
    errors = [*decl_errs, *lock_errs]

    for pkg in declared:
        if pkg in excluded:
            errors.append(
                f"REL-01: forbidden R1 training/model-conversion/Premium dependency '{pkg}' "
                "declared in repository project metadata"
            )
    for pkg, ver in locked_pairs:
        if pkg in excluded:
            errors.append(
                f"REL-01: forbidden R1 training/model-conversion/Premium package '{pkg}' ({ver}) pinned in tooling lock"
            )

    status = CheckStatus.FAIL if errors else CheckStatus.PASS
    observed = f"{len(locked_pairs)} locked package(s)"
    expected = "R1 inference-only (0 training/conversion/Premium packages)"
    return ToolCheckResult(
        "r1-dependencies", "portable", status, observed, expected, "; ".join(errors) or "clean"
    ), errors


def _check_locked_python_pkg_pin(
    root: Path,
    portable_cfg: dict[str, Any],
    *,
    config_key: str,
    module_name: str,
    dist_name: str,
    pre_sync: bool,
) -> tuple[ToolCheckResult, list[str]]:
    vrange, expected_locked, observed, errors = _resolve_locked_pin(
        root, portable_cfg, config_key=config_key, dist_name=dist_name
    )
    if vrange is None:
        return ToolCheckResult(dist_name, "portable", CheckStatus.FAIL, "error", "unknown", errors[0]), errors

    if not pre_sync:
        try:
            importlib.import_module(module_name)
            observed = str(importlib.metadata.version(dist_name)).strip()
            parsed_rt = parse_version(observed)
            if parsed_rt is None or not vrange.contains(parsed_rt) or observed != expected_locked:
                errors.append(
                    f"BOOTSTRAP: runtime '{dist_name}' version '{observed}' does not match locked '{expected_locked}'"
                )
        except (ImportError, importlib.metadata.PackageNotFoundError) as exc:
            observed = "missing"
            errors.append(f"BOOTSTRAP: {dist_name} import failed ({exc}); run 'make bootstrap'")

    expected_label = f"{vrange.spec}; locked {expected_locked}"
    status = CheckStatus.FAIL if errors else CheckStatus.PASS
    return ToolCheckResult(
        dist_name, "portable", status, observed, expected_label, "; ".join(errors) or observed
    ), errors


def _run_portable_checks(
    root: Path,
    config: dict[str, Any],
    *,
    pre_sync: bool,
) -> tuple[list[ToolCheckResult], list[str]]:
    portable_cfg = config["portable"]
    results: list[ToolCheckResult] = []
    errors: list[str] = []

    py_res, py_err = _check_python_pin(root, portable_cfg, pre_sync=pre_sync)
    results.append(py_res)
    if py_err:
        errors.append(py_err)

    cli_specs = (
        ("uv", ["uv", "--version"], UV_VER_RE, None),
        ("make", ["make", "--version"], GNU_MAKE_VER_RE, "GNU Make"),
        ("git", ["git", "--version"], GIT_VER_RE, None),
        ("node", ["node", "--version"], SEMVER_RE, None),
        ("pnpm", ["pnpm", "--version"], SEMVER_RE, None),
    )
    for tool, cmd, pattern, label_prefix in cli_specs:
        vrange, range_err = build_version_range(portable_cfg.get(tool, {}), f"portable.{tool}")
        if range_err or vrange is None:
            err = range_err or f"BOOTSTRAP: invalid range for {tool}"
            results.append(ToolCheckResult(tool, "portable", CheckStatus.FAIL, "error", "unknown", err))
            errors.append(err)
            continue
        expected_label = f"{label_prefix} {vrange.spec}" if label_prefix else vrange.spec
        res, err = _probe_cli_tool(
            tool=tool,
            cmd=cmd,
            expected=vrange,
            category="portable",
            version_pattern=pattern,
            expected_label=expected_label,
        )
        results.append(res)
        if err:
            errors.append(err)

    yaml_res, yaml_errs = _check_pyyaml_pin(root, portable_cfg, pre_sync=pre_sync)
    results.append(yaml_res)
    errors.extend(yaml_errs)

    ruff_res, ruff_errs = _check_ruff_pin(root, portable_cfg, pre_sync=pre_sync)
    results.append(ruff_res)
    errors.extend(ruff_errs)

    for cfg_key, module_name, dist_name in (
        ("tree_sitter", "tree_sitter", "tree-sitter"),
        ("tree_sitter_swift", "tree_sitter_swift", "tree-sitter-swift"),
    ):
        pkg_res, pkg_errs = _check_locked_python_pkg_pin(
            root,
            portable_cfg,
            config_key=cfg_key,
            module_name=module_name,
            dist_name=dist_name,
            pre_sync=pre_sync,
        )
        results.append(pkg_res)
        errors.extend(pkg_errs)

    rel_res, rel_errs = _check_r1_dependency_boundary(root, config["excluded_r1_packages"])
    results.append(rel_res)
    errors.extend(rel_errs)
    return results, errors


def _load_apple_ranges(
    apple_cfg: dict[str, Any],
) -> tuple[tuple[VersionRange, VersionRange, VersionRange, VersionRange, VersionRange] | None, list[str]]:
    xcode_range, xr_err = build_version_range(apple_cfg.get("xcodebuild", {}), "apple.xcodebuild")
    swift_range, sw_err = build_version_range(apple_cfg.get("swift", {}), "apple.swift")
    fmt_range, fm_err = build_version_range(apple_cfg.get("swift_format", {}), "apple.swift_format")
    lint_range, sl_err = build_version_range(apple_cfg.get("swiftlint", {}), "apple.swiftlint")
    gen_range, xg_err = build_version_range(apple_cfg.get("xcodegen", {}), "apple.xcodegen")
    errors = [err for err in (xr_err, sw_err, fm_err, sl_err, xg_err) if err]
    if (
        errors
        or xcode_range is None
        or swift_range is None
        or fmt_range is None
        or lint_range is None
        or gen_range is None
    ):
        return None, errors
    return (xcode_range, swift_range, fmt_range, lint_range, gen_range), []


def _apple_unavailable_results(
    apple_cfg: dict[str, Any],
) -> tuple[list[ToolCheckResult], list[str]]:
    ranges, range_errors = _load_apple_ranges(apple_cfg)
    if range_errors or ranges is None:
        return [], range_errors
    xcode_range, swift_range, fmt_range, lint_range, gen_range = ranges
    sdk_names = ", ".join(sorted(apple_cfg.get("required_sdks", {}).keys()))
    xcrun_names = ", ".join(str(t) for t in apple_cfg.get("required_xcrun_tools", []))
    specs = (
        ("xcodebuild", xcode_range.spec),
        ("swift", swift_range.spec),
        ("swift-format", fmt_range.spec),
        ("swiftlint", lint_range.spec),
        ("xcodegen", gen_range.spec),
        ("xcode-select", "full Xcode developer directory"),
        ("apple-sdks", f"required SDKs: {sdk_names}"),
        ("xcrun-tools", f"required tools: {xcrun_names}"),
    )
    return [
        ToolCheckResult(
            tool=name,
            category="apple",
            status=CheckStatus.NOT_AVAILABLE_ON_PLATFORM,
            observed="not available on this platform",
            expected=expected,
            detail=f"not available on this platform (requires macOS; {expected})",
        )
        for name, expected in specs
    ], []


def _check_xcode_select(xcode_range: VersionRange) -> tuple[ToolCheckResult, str | None]:
    expected = "full Xcode developer directory"
    if shutil.which("xcode-select") is None:
        err = f"BOOTSTRAP: missing required Apple tool 'xcode-select' (expected {expected})."
        return ToolCheckResult("xcode-select", "apple", CheckStatus.FAIL, "missing", expected, err), err
    code, stdout, stderr = _run_probe(["xcode-select", "--print-path"])
    if code != 0 or not stdout:
        err = f"BOOTSTRAP: 'xcode-select --print-path' failed (expected {expected}): {stderr or 'empty'}"
        return ToolCheckResult("xcode-select", "apple", CheckStatus.FAIL, "error", expected, err), err
    if "CommandLineTools" in stdout:
        err = (
            f"BOOTSTRAP: full Xcode is required (expected xcodebuild {xcode_range.spec}; "
            f"active developer directory is '{stdout}'). "
            "Safe next step: select full Xcode with owner authorization."
        )
        return ToolCheckResult("xcode-select", "apple", CheckStatus.FAIL, stdout, expected, err), err
    return ToolCheckResult("xcode-select", "apple", CheckStatus.PASS, stdout, expected, stdout), None


def _check_apple_sdks(sdks_cfg: dict[str, Any]) -> tuple[ToolCheckResult, list[str]]:
    expected = ", ".join(f"{name}>={spec['min']}" for name, spec in sorted(sdks_cfg.items()))
    if shutil.which("xcodebuild") is None:
        err = f"BOOTSTRAP: missing required tool 'xcodebuild' for Apple SDK inventory (expected {expected})."
        return ToolCheckResult("apple-sdks", "apple", CheckStatus.FAIL, "missing", expected, err), [err]
    code, stdout, stderr = _run_probe(["xcodebuild", "-showsdks"])
    if code != 0:
        err = f"BOOTSTRAP: 'xcodebuild -showsdks' failed (expected {expected}): {stderr or stdout}"
        return ToolCheckResult("apple-sdks", "apple", CheckStatus.FAIL, "error", expected, err), [err]

    found: dict[str, tuple[int, int, int]] = {}
    for sdk_name, sdk_ver_str in SDK_RE.findall(stdout):
        parsed = parse_version(sdk_ver_str)
        if parsed is not None and (sdk_name not in found or parsed > found[sdk_name]):
            found[sdk_name] = parsed

    errors: list[str] = []
    observed_parts: list[str] = []
    for req_name, req_spec in sorted(sdks_cfg.items()):
        vrange, range_err = build_version_range(req_spec, f"apple.required_sdks.{req_name}")
        if range_err or vrange is None:
            errors.append(range_err or f"BOOTSTRAP: invalid SDK pin for {req_name}")
            continue
        actual = found.get(req_name)
        if actual is None:
            errors.append(f"BOOTSTRAP: missing required Apple SDK '{req_name}' (expected {vrange.spec}).")
        elif not vrange.contains(actual):
            errors.append(
                f"BOOTSTRAP: incompatible Apple SDK '{req_name}' {format_version(actual)} (expected {vrange.spec})."
            )
        else:
            observed_parts.append(f"{req_name}{actual[0]}.{actual[1]}")

    status = CheckStatus.FAIL if errors else CheckStatus.PASS
    observed = ", ".join(observed_parts) if observed_parts else "none"
    return ToolCheckResult("apple-sdks", "apple", status, observed, expected, "; ".join(errors) or observed), errors


def _check_xcrun_tools(tools: list[Any], xcode_range: VersionRange) -> tuple[ToolCheckResult, list[str]]:
    names = [str(item) for item in tools]
    expected = ", ".join(names)
    if shutil.which("xcrun") is None:
        err = f"BOOTSTRAP: missing required Apple tool 'xcrun' (expected Xcode {xcode_range.spec})."
        return ToolCheckResult("xcrun-tools", "apple", CheckStatus.FAIL, "missing", expected, err), [err]

    errors: list[str] = []
    present: list[str] = []
    for name in names:
        code, stdout, _ = _run_probe(["xcrun", "--find", name])
        if code != 0 or not stdout:
            errors.append(f"BOOTSTRAP: missing required Apple tool 'xcrun {name}' (expected Xcode {xcode_range.spec}).")
        else:
            present.append(name)

    status = CheckStatus.FAIL if errors else CheckStatus.PASS
    observed = ", ".join(present) if present else "none"
    return ToolCheckResult("xcrun-tools", "apple", status, observed, expected, "; ".join(errors) or observed), errors


def _check_xcodebuild(xcode_range: VersionRange) -> tuple[ToolCheckResult, str | None]:
    res, err = _probe_cli_tool(
        tool="xcodebuild",
        cmd=["xcodebuild", "-version"],
        expected=xcode_range,
        category="apple",
        version_pattern=XCODE_VER_RE,
    )
    if err is not None:
        return res, err
    _, stdout, _ = _run_probe(["xcodebuild", "-version"])
    build_match = XCODE_BUILD_RE.search(stdout)
    if build_match is None:
        return res, None
    observed = f"{res.observed} (build {build_match.group(1)})"
    return ToolCheckResult(res.tool, res.category, res.status, observed, res.expected, observed), None


DEFERRED_CMD_MAP: dict[str, list[str]] = {
    "node": ["node", "--version"],
    "pnpm": ["pnpm", "--version"],
}


def _run_apple_checks(
    target_platform: PlatformKind,
    config: dict[str, Any],
) -> tuple[list[ToolCheckResult], list[str]]:
    apple_cfg = config["apple"]
    if target_platform is not PlatformKind.DARWIN:
        return _apple_unavailable_results(apple_cfg)

    ranges, range_errors = _load_apple_ranges(apple_cfg)
    if range_errors or ranges is None:
        return [], range_errors
    xcode_range, swift_range, fmt_range, lint_range, gen_range = ranges

    single_probes = (
        _check_xcodebuild(xcode_range),
        _probe_cli_tool(
            tool="swift",
            cmd=["swift", "--version"],
            expected=swift_range,
            category="apple",
            version_pattern=SWIFT_VER_RE,
        ),
        _probe_cli_tool(
            tool="swift-format",
            cmd=["xcrun", "swift-format", "--version"],
            expected=fmt_range,
            category="apple",
            version_pattern=EXACT_LINE_VER_RE,
        ),
        _probe_cli_tool(
            tool="swiftlint",
            cmd=["swiftlint", "version"],
            expected=lint_range,
            category="apple",
            version_pattern=EXACT_LINE_VER_RE,
        ),
        _probe_cli_tool(
            tool="xcodegen",
            cmd=["xcodegen", "--version"],
            expected=gen_range,
            category="apple",
            version_pattern=XCODEGEN_VER_RE,
        ),
        _check_xcode_select(xcode_range),
    )
    results = [res for res, _ in single_probes]
    errors = [err for _, err in single_probes if err]

    for res, multi_errs in (
        _check_apple_sdks(apple_cfg.get("required_sdks", {})),
        _check_xcrun_tools(apple_cfg.get("required_xcrun_tools", []), xcode_range),
    ):
        results.append(res)
        errors.extend(multi_errs)
    return results, errors


def _probe_single_deferred_tool(
    name: str,
    spec: dict[str, Any],
    target_platform: PlatformKind,
) -> ToolCheckResult:
    tool_plat = str(spec.get("platform", "portable"))
    task_id = str(spec.get("activated_in", ""))
    vrange, _ = build_version_range(spec, f"deferred.{name}")
    expected = vrange.spec if vrange is not None else "recorded"
    if tool_plat == "apple" and target_platform is not PlatformKind.DARWIN:
        detail = f"not available on this platform (requires macOS; deferred until task {task_id}; pinned {expected})"
        return ToolCheckResult(
            name,
            "deferred",
            CheckStatus.NOT_AVAILABLE_ON_PLATFORM,
            "not available on this platform",
            expected,
            detail,
        )

    cmd = DEFERRED_CMD_MAP.get(name, [name, "--version"])
    if shutil.which(cmd[0]) is None:
        detail = f"not installed (deferred until task {task_id}; approved {expected})"
        return ToolCheckResult(name, "deferred", CheckStatus.DEFERRED, "not installed", expected, detail)

    code, stdout, stderr = _run_probe(cmd)
    parsed = parse_version(stdout or stderr) if code == 0 else None
    observed = format_version(parsed) if parsed is not None else "installed"
    detail = f"{observed} (approved {expected}; deferred until task {task_id})"
    return ToolCheckResult(name, "deferred", CheckStatus.DEFERRED, observed, expected, detail)


def _probe_deferred_tools(
    target_platform: PlatformKind,
    config: dict[str, Any],
) -> list[ToolCheckResult]:
    return [_probe_single_deferred_tool(str(name), spec, target_platform) for name, spec in config["deferred"].items()]


def _failed_report(
    target_platform: PlatformKind | None,
    platform_name: str,
    errors: list[str],
) -> PreflightReport:
    return PreflightReport(
        platform=target_platform,
        platform_name=platform_name,
        ok=False,
        portable_results=(),
        apple_results=(),
        deferred_results=(),
        errors=tuple(errors),
        summary_line="",
    )


def _format_summary_line(
    target_platform: PlatformKind,
    portable_results: list[ToolCheckResult],
    ok: bool,
) -> str:
    if not ok:
        return ""
    by_name = {item.tool: item.observed for item in portable_results}
    return (
        f"BOOTSTRAP: OK (platform={target_platform.value}, "
        f"python={by_name.get('python', 'unknown')}, "
        f"uv={by_name.get('uv', 'unknown')}, "
        f"make={by_name.get('make', 'unknown')}, "
        f"git={by_name.get('git', 'unknown')}, "
        f"node={by_name.get('node', 'unknown')}, "
        f"pnpm={by_name.get('pnpm', 'unknown')}, "
        f"pyyaml={by_name.get('pyyaml', 'unknown')}, "
        f"ruff={by_name.get('ruff', 'unknown')})"
    )


def run_preflight(
    root: Path,
    *,
    target_platform: str = "auto",
    pre_sync: bool = False,
) -> PreflightReport:
    """Run reproducible portable and platform-aware toolchain preflight (fail-before-pass)."""
    resolved_platform, platform_name, plat_err = resolve_platform(target_platform)
    if plat_err or resolved_platform is None:
        return _failed_report(None, platform_name, [plat_err or "BOOTSTRAP: unsupported platform"])

    config, cfg_errors = load_toolchain_config(root)
    if cfg_errors or config is None:
        return _failed_report(resolved_platform, platform_name, cfg_errors)

    portable_results, portable_errors = _run_portable_checks(root, config, pre_sync=pre_sync)
    apple_results, apple_errors = _run_apple_checks(resolved_platform, config)
    deferred_results = _probe_deferred_tools(resolved_platform, config)

    all_errors = (*portable_errors, *apple_errors)
    ok = not all_errors
    return PreflightReport(
        platform=resolved_platform,
        platform_name=platform_name,
        ok=ok,
        portable_results=tuple(portable_results),
        apple_results=tuple(apple_results),
        deferred_results=tuple(deferred_results),
        errors=all_errors,
        summary_line=_format_summary_line(resolved_platform, portable_results, ok),
    )


def _build_standalone_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m tools.repo.toolchain",
        description="Stdlib-capable host preflight before uv sync (Task 007)",
    )
    parser.add_argument("--root", type=Path, default=None, help="Override repository root path")
    parser.add_argument("--platform", default="auto", help="Target platform (auto, darwin, linux)")
    parser.add_argument("--pre-sync", action="store_true", help="Verify host tools and lock boundaries before uv sync")
    parser.add_argument("--quiet", action="store_true", help="Suppress stdout report on success")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON report")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Standalone CLI entry point for clean-checkout pre-sync preflight."""
    args = _build_standalone_parser().parse_args(argv)
    root = (args.root or Path(__file__).resolve().parents[2]).resolve()
    report = run_preflight(root, target_platform=args.platform, pre_sync=args.pre_sync)
    if not report.ok:
        if args.json:
            print(json.dumps(report.to_dict(), indent=2), file=sys.stderr)
            return 1
        for err in report.errors:
            print(err, file=sys.stderr)
        return 1
    if args.quiet:
        return 0
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.render_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
