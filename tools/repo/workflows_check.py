"""Workflow YAML parsing and fail-closed SHA-256-verified actionlint runner (GEN-01, P14)."""

from __future__ import annotations

import fcntl
import hashlib
import os
import platform
import shutil
import stat
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path

import yaml

ACTIONLINT_VERSION = "1.7.12"
ACTIONLINT_RELEASE_BASE = (
    f"https://github.com/rhysd/actionlint/releases/download/v{ACTIONLINT_VERSION}"
)
ACTIONLINT_SHA256_BY_PLATFORM: dict[tuple[str, str], tuple[str, str]] = {
    (
        "linux",
        "x86_64",
    ): (
        f"actionlint_{ACTIONLINT_VERSION}_linux_amd64.tar.gz",
        "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8",
    ),
    (
        "linux",
        "aarch64",
    ): (
        f"actionlint_{ACTIONLINT_VERSION}_linux_arm64.tar.gz",
        "325e971b6ba9bfa504672e29be93c24981eeb1c07576d730e9f7c8805afff0c6",
    ),
    (
        "darwin",
        "arm64",
    ): (
        f"actionlint_{ACTIONLINT_VERSION}_darwin_arm64.tar.gz",
        "aba9ced2dee8d27fecca3dc7feb1a7f9a52caefa1eb46f3271ea66b6e0e6953f",
    ),
    (
        "darwin",
        "x86_64",
    ): (
        f"actionlint_{ACTIONLINT_VERSION}_darwin_amd64.tar.gz",
        "5b44c3bc2255115c9b69e30efc0fecdf498fdb63c5d58e17084fd5f16324c644",
    ),
}


def _find_workflow_files(root: Path) -> list[Path]:
    workflows_dir = root / ".github" / "workflows"
    if not workflows_dir.is_dir():
        return []
    files = list(workflows_dir.glob("*.yml")) + list(workflows_dir.glob("*.yaml"))
    return sorted(p for p in files if p.is_file())


def _parse_workflow_yaml(root: Path, files: list[Path]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    notes: list[str] = []
    for path in files:
        rel = path.relative_to(root).as_posix()
        try:
            loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"WORKFLOW-YAML: {rel}: invalid YAML ({exc})")
            continue
        if not isinstance(loaded, dict):
            errors.append(f"WORKFLOW-YAML: {rel}: workflow root must be a YAML mapping")
            continue
        notes.append(f"YAML OK: {rel}")
    return errors, notes


def _actionlint_cache_dir() -> Path:
    override = os.environ.get("UNPOLAR_ACTIONLINT_CACHE_DIR", "").strip()
    if override:
        return Path(override)
    return Path.home() / ".cache" / "unpolar" / "actionlint" / f"v{ACTIONLINT_VERSION}"


def _download_verified_actionlint(cache_dir: Path) -> tuple[Path | None, str | None]:
    sys_name = platform.system().lower()
    machine = platform.machine().lower()
    spec = ACTIONLINT_SHA256_BY_PLATFORM.get((sys_name, machine))
    if spec is None:
        return None, f"WORKFLOW-ACTIONLINT: unsupported platform for auto-install ({sys_name}/{machine})"

    archive_name, expected_sha = spec
    url = f"{ACTIONLINT_RELEASE_BASE}/{archive_name}"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached_bin = cache_dir / "actionlint"

    with (cache_dir / ".download.lock").open("w", encoding="utf-8") as lock_fh:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        if (
            cached_bin.is_file()
            and os.access(cached_bin, os.X_OK)
            and _binary_matches_pinned_version(str(cached_bin))[0]
        ):
            return cached_bin, None
        with tempfile.TemporaryDirectory(prefix="actionlint-", dir=cache_dir) as tmp:
            tmp_path = Path(tmp)
            tarball = tmp_path / archive_name
            try:
                urllib.request.urlretrieve(url, tarball)
            except OSError as exc:
                return None, f"WORKFLOW-ACTIONLINT: failed to download {url} ({exc})"
            actual_sha = hashlib.sha256(tarball.read_bytes()).hexdigest()
            if actual_sha != expected_sha:
                msg = (
                    f"WORKFLOW-ACTIONLINT: SHA-256 mismatch for {archive_name} "
                    f"(got {actual_sha}, expected {expected_sha})"
                )
                return None, msg
            with tarfile.open(tarball, "r:gz") as tf:
                tf.extract(tf.getmember("actionlint"), path=tmp_path, filter="data")
            extracted = tmp_path / "actionlint"
            if not extracted.is_file():
                return None, "WORKFLOW-ACTIONLINT: actionlint binary missing after extraction"
            extracted.chmod(extracted.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            extracted.replace(cached_bin)
    return cached_bin, None


def _binary_matches_pinned_version(binary: str) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            [binary, "-version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"failed to run -version ({exc})"
    output = (proc.stdout or proc.stderr or "").strip()
    first_line = output.splitlines()[0].strip() if output else ""
    if proc.returncode != 0 or not first_line:
        return False, f"exited {proc.returncode} without reporting a version"
    return first_line == ACTIONLINT_VERSION, first_line


def _resolve_actionlint_binary(*, install_actionlint: bool) -> tuple[str | None, str | None]:
    env_bin = os.environ.get("UNPOLAR_ACTIONLINT_BIN", "").strip()
    if env_bin:
        candidate = Path(env_bin)
        if not (candidate.is_file() and os.access(candidate, os.X_OK)):
            return None, f"WORKFLOW-ACTIONLINT: UNPOLAR_ACTIONLINT_BIN '{env_bin}' is not executable"
        ok, reported = _binary_matches_pinned_version(str(candidate))
        if not ok:
            msg = (
                f"WORKFLOW-ACTIONLINT: UNPOLAR_ACTIONLINT_BIN '{env_bin}' reported version '{reported}', "
                f"expected pinned v{ACTIONLINT_VERSION}"
            )
            return None, msg
        return str(candidate), None

    mismatched_path_note = ""
    path_bin = shutil.which("actionlint")
    if path_bin is not None:
        ok, reported = _binary_matches_pinned_version(path_bin)
        if ok:
            return path_bin, None
        mismatched_path_note = (
            f" (found '{path_bin}' with version '{reported}', which does not match pinned v{ACTIONLINT_VERSION})"
        )

    cache_dir = _actionlint_cache_dir()
    cached_bin = cache_dir / "actionlint"
    if cached_bin.is_file() and os.access(cached_bin, os.X_OK):
        ok, _ = _binary_matches_pinned_version(str(cached_bin))
        if ok:
            return str(cached_bin), None

    if not install_actionlint:
        msg = (
            f"WORKFLOW-ACTIONLINT: missing required prerequisite 'actionlint' (v{ACTIONLINT_VERSION})"
            f"{mismatched_path_note}. "
            "Safe next step: install pinned actionlint on PATH or run 'make check-workflows INSTALL_ACTIONLINT=1'."
        )
        return None, msg

    binary, dl_err = _download_verified_actionlint(cache_dir)
    if dl_err is not None or binary is None:
        return None, dl_err or "WORKFLOW-ACTIONLINT: failed to install actionlint"
    return str(binary), None


def _run_actionlint_binary(root: Path, binary: str, files: list[Path]) -> tuple[list[str], list[str]]:
    rel_args = [p.relative_to(root).as_posix() for p in files]
    proc = subprocess.run(
        [binary, *rel_args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    output_lines = [line for line in (proc.stdout.strip(), proc.stderr.strip()) if line]
    if proc.returncode != 0:
        detail = "\n".join(output_lines) or f"actionlint exited with code {proc.returncode}"
        return [f"WORKFLOW-ACTIONLINT: {detail}"], []
    return [], [f"ACTIONLINT OK: {len(files)} workflow file(s)"]


def check_workflows(
    root: Path,
    *,
    install_actionlint: bool = True,
) -> tuple[list[str], list[str]]:
    """Validate workflow YAML files with PyYAML and enforce actionlint (fail-closed)."""
    files = _find_workflow_files(root)
    if not files:
        return ["WORKFLOW-YAML: no workflow files found under .github/workflows/"], []

    actionlint_cfg = root / ".github" / "actionlint.yaml"
    yaml_targets = [*files, actionlint_cfg] if actionlint_cfg.is_file() else files
    errors, notes = _parse_workflow_yaml(root, yaml_targets)
    if errors:
        return errors, notes

    binary, resolve_err = _resolve_actionlint_binary(install_actionlint=install_actionlint)
    if resolve_err is not None or binary is None:
        return [resolve_err or "WORKFLOW-ACTIONLINT: actionlint unavailable"], notes

    lint_errs, lint_notes = _run_actionlint_binary(root, binary, files)
    return lint_errs, [*notes, *lint_notes]
