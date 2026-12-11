"""Open-source verification (OSS-01), YAML parser boundary check, and HYG-01 wrapper."""

from __future__ import annotations

import fcntl
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

import yaml

GITHUB_WORKFLOWS_URL = "https://github.com/bajor/github-workflows.git"
GITHUB_WORKFLOWS_TAG = "v1.0.0"
GITHUB_WORKFLOWS_SHA = "c8900ca9b264b6e2b0e16f14fa84e06e940b85b1"
MIN_UV_VERSION = (0, 11, 7)
MAX_UV_EXCLUSIVE = (0, 12, 0)
MIN_MAKE_VERSION = (3, 81)
SEMVER_RE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")
APPROVED_YAML_PARSER = "pyyaml"
KNOWN_YAML_PARSERS = frozenset(
    {
        "pyyaml",
        "ruamel-yaml",
        "ruamel.yaml",
        "strictyaml",
        "oyaml",
        "yamlcore",
        "pyaml",
    }
)
FORBIDDEN_OSS_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("unpolar-premium", re.compile(r"unpolar-premium", re.IGNORECASE)),
    ("entire://", re.compile(r"entire://", re.IGNORECASE)),
)


def list_locked_yaml_parsers(root: Path) -> tuple[list[str], list[str]]:
    """Return YAML parser package names declared in uv.lock."""
    lock_path = root / "uv.lock"
    if not lock_path.is_file():
        return [], ["OSS-01: uv.lock is missing at repository root"]
    try:
        data = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return [], [f"OSS-01: uv.lock failed to parse ({exc})"]

    packages = data.get("package", [])
    if not isinstance(packages, list):
        return [], ["OSS-01: uv.lock 'package' table is malformed"]

    found: list[str] = []
    for pkg in packages:
        if not isinstance(pkg, dict):
            continue
        name = str(pkg.get("name", "")).strip().lower()
        if name in KNOWN_YAML_PARSERS or ("yaml" in name and name != "unpolar-repo-tools"):
            found.append(name)
    return sorted(set(found)), []


def check_open_source(root: Path) -> list[str]:
    """Verify Apache-2.0 LICENSE, single maintained YAML parser, and zero private refs."""
    errors: list[str] = []
    license_path = root / "LICENSE"
    if not license_path.is_file():
        errors.append("OSS-01: LICENSE is missing at repository root")
    else:
        license_text = license_path.read_text(encoding="utf-8", errors="replace")
        if "Apache License" not in license_text or "Version 2.0, January 2004" not in license_text:
            errors.append("OSS-01: LICENSE must be Apache License, Version 2.0")

    yaml_parsers, lock_errors = list_locked_yaml_parsers(root)
    errors.extend(lock_errors)
    if not lock_errors and yaml_parsers != [APPROVED_YAML_PARSER]:
        errors.append(
            f"OSS-01: uv.lock must pin exactly one YAML parser ('{APPROVED_YAML_PARSER}'); "
            f"found {yaml_parsers}"
        )

    scan_paths: list[Path] = []
    for rel in ("pyproject.toml", "uv.lock", "architecture.lock.json", "skills.lock.json"):
        candidate = root / rel
        if candidate.is_file():
            scan_paths.append(candidate)
    workflows_dir = root / ".github" / "workflows"
    if workflows_dir.is_dir():
        scan_paths.extend(sorted(p for p in workflows_dir.rglob("*") if p.is_file()))

    for path in scan_paths:
        rel_path = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in FORBIDDEN_OSS_PATTERNS:
            if pattern.search(text):
                errors.append(
                    f"OSS-01: {rel_path}: forbidden private/non-GitHub reference '{label}'"
                )
    return errors


def _git_head_sha(repo_dir: Path) -> str | None:
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def _clone_pinned_workflows(cache_root: Path, target_dir: Path) -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="github-workflows-", dir=cache_root))
    try:
        subprocess.run(
            [
                "git",
                "clone",
                "--quiet",
                "--depth",
                "1",
                "--branch",
                GITHUB_WORKFLOWS_TAG,
                GITHUB_WORKFLOWS_URL,
                str(tmp_dir),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        actual_sha = _git_head_sha(tmp_dir)
        if actual_sha != GITHUB_WORKFLOWS_SHA:
            raise RuntimeError(
                f"HYG-01: bajor/github-workflows tag {GITHUB_WORKFLOWS_TAG} resolved to "
                f"{actual_sha}, expected {GITHUB_WORKFLOWS_SHA}"
            )
        if target_dir.exists():
            shutil.rmtree(target_dir)
        tmp_dir.rename(target_dir)
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise


def resolve_github_workflows_dir() -> Path:
    """Resolve pinned bajor/github-workflows@v1.0.0 checkout for local HYG-01 runs."""
    override = os.environ.get("UNPOLAR_GITHUB_WORKFLOWS_DIR", "").strip()
    if override:
        override_path = Path(override)
        if not (override_path / "checks" / "repo-hygiene.sh").is_file():
            raise RuntimeError(
                f"HYG-01: UNPOLAR_GITHUB_WORKFLOWS_DIR '{override_path}' missing checks/repo-hygiene.sh"
            )
        return override_path

    cache_root = Path.home() / ".cache" / "unpolar" / "github-workflows"
    cache_root.mkdir(parents=True, exist_ok=True)
    target_dir = cache_root / GITHUB_WORKFLOWS_SHA
    with (cache_root / ".clone.lock").open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        if not (
            (target_dir / "checks" / "repo-hygiene.sh").is_file()
            and _git_head_sha(target_dir) == GITHUB_WORKFLOWS_SHA
        ):
            _clone_pinned_workflows(cache_root, target_dir)
    return target_dir


def _parse_version_tuple(text: str) -> tuple[int, ...] | None:
    match = SEMVER_RE.search(text)
    if not match:
        return None
    parts = [int(match.group(1)), int(match.group(2))]
    if match.group(3) is not None:
        parts.append(int(match.group(3)))
    return tuple(parts)


def _check_tool_version(cmd: list[str], label: str) -> tuple[tuple[int, ...] | None, str | None]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return None, f"BOOTSTRAP: '{' '.join(cmd)}' failed for {label}"
    parsed = _parse_version_tuple(proc.stdout.splitlines()[0] if proc.stdout else "")
    if parsed is None:
        return None, f"BOOTSTRAP: could not parse {label} version from '{proc.stdout.strip()}'"
    return parsed, None


def check_runtime_pins(root: Path) -> tuple[list[str], str]:
    """Qualify pinned Python (.python-version), uv, GNU Make, and PyYAML boundary."""
    errors: list[str] = []
    pin_path = root / ".python-version"
    if not pin_path.is_file():
        return ["BOOTSTRAP: .python-version is missing"], ""
    pinned_py = pin_path.read_text(encoding="utf-8").strip()
    actual_py = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if not actual_py.startswith(f"{pinned_py}."):
        errors.append(f"BOOTSTRAP: Python {actual_py} does not match .python-version '{pinned_py}'")

    uv_ver, uv_err = _check_tool_version(["uv", "--version"], "uv")
    if uv_err:
        errors.append(uv_err)
    elif uv_ver is not None and not (MIN_UV_VERSION <= uv_ver < MAX_UV_EXCLUSIVE):
        errors.append(f"BOOTSTRAP: uv {uv_ver} outside pinned range >=0.11.7,<0.12.0")

    make_ver, make_err = _check_tool_version(["make", "--version"], "GNU Make")
    if make_err:
        errors.append(make_err)
    elif make_ver is not None and make_ver < MIN_MAKE_VERSION:
        errors.append(f"BOOTSTRAP: GNU Make {make_ver} is below pinned minimum 3.81")

    if not hasattr(yaml, "safe_load"):
        errors.append("BOOTSTRAP: PyYAML yaml.safe_load is unavailable")

    summary = f"BOOTSTRAP: OK (python={actual_py}, uv={uv_ver}, make={make_ver}, pyyaml={yaml.__version__})"
    return errors, summary


def _has_local_entire_refs(root: Path) -> bool:
    proc = subprocess.run(
        ["git", "-C", str(root), "for-each-ref", "--format=%(refname)", "refs/entire/"],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0 and bool(proc.stdout.strip())


def _secrets_base_excluding_entire(root: Path) -> str | None:
    """Return an ancestor ref covering full HEAD history when local refs/entire/ exist."""
    if not _has_local_entire_refs(root):
        return None
    roots = subprocess.run(
        ["git", "-C", str(root), "rev-list", "--max-parents=0", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if roots.returncode == 0:
        first_root = next((line.strip() for line in roots.stdout.splitlines() if line.strip()), "")
        if first_root:
            files = subprocess.run(
                [
                    "git",
                    "-C",
                    str(root),
                    "diff-tree",
                    "--root",
                    "--no-commit-id",
                    "--name-only",
                    "-r",
                    first_root,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            if files.returncode == 0 and not files.stdout.strip():
                return first_root
    origin_main = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", "origin/main^{commit}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return origin_main.stdout.strip() if origin_main.returncode == 0 else None


def run_hygiene(
    root: Path,
    *,
    staged: bool = False,
    base: str | None = None,
) -> tuple[int, str]:
    """Run pinned bajor/github-workflows HYG-01 scripts (repo-hygiene.sh and secrets.sh)."""
    workflows_dir = resolve_github_workflows_dir()
    base_args: list[str] = ["--staged"] if staged else (["--base", base] if base else [])

    outputs: list[str] = []
    for script_name in ("repo-hygiene.sh", "secrets.sh"):
        script_args = list(base_args)
        if script_name == "secrets.sh" and not script_args:
            scoped_base = _secrets_base_excluding_entire(root)
            if scoped_base:
                script_args = ["--base", scoped_base]
        script_path = workflows_dir / "checks" / script_name
        proc = subprocess.run(
            ["bash", str(script_path), *script_args],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        combined = "\n".join(s for s in (proc.stdout.strip(), proc.stderr.strip()) if s)
        if combined:
            outputs.append(combined)
        if proc.returncode != 0:
            return proc.returncode, "\n".join(outputs)
    return 0, "\n".join(outputs)
