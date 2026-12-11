"""Open-source verification (OSS-01), YAML parser boundary check, and HYG-01 wrapper."""

from __future__ import annotations

import fcntl
import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

GITHUB_WORKFLOWS_URL = "https://github.com/bajor/github-workflows.git"
GITHUB_WORKFLOWS_TAG = "v1.0.0"
GITHUB_WORKFLOWS_SHA = "c8900ca9b264b6e2b0e16f14fa84e06e940b85b1"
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
    for rel in ("pyproject.toml", "uv.lock", "architecture.lock.json"):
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


def run_hygiene(
    root: Path,
    *,
    staged: bool = False,
    base: str | None = None,
) -> tuple[int, str]:
    """Run pinned bajor/github-workflows HYG-01 scripts (repo-hygiene.sh and secrets.sh)."""
    workflows_dir = resolve_github_workflows_dir()
    args: list[str] = []
    if staged:
        args = ["--staged"]
    elif base:
        args = ["--base", base]

    outputs: list[str] = []
    for script_name in ("repo-hygiene.sh", "secrets.sh"):
        script_path = workflows_dir / "checks" / script_name
        proc = subprocess.run(
            ["sh", str(script_path), *args],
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
