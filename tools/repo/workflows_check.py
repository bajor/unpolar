"""Workflow YAML parsing and SHA-256-verified actionlint runner (GEN-01, P14)."""

from __future__ import annotations

import hashlib
import platform
import shutil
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


def _download_verified_actionlint(tmp_dir: Path) -> tuple[Path | None, str | None]:
    sys_name = platform.system().lower()
    machine = platform.machine().lower()
    spec = ACTIONLINT_SHA256_BY_PLATFORM.get((sys_name, machine))
    if spec is None:
        return None, f"WORKFLOW-ACTIONLINT: unsupported platform for auto-install ({sys_name}/{machine})"

    archive_name, expected_sha = spec
    tarball = tmp_dir / archive_name
    url = f"{ACTIONLINT_RELEASE_BASE}/{archive_name}"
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
        member = tf.getmember("actionlint")
        tf.extract(member, path=tmp_dir, filter="data")
    binary = tmp_dir / "actionlint"
    if not binary.is_file():
        return None, "WORKFLOW-ACTIONLINT: actionlint binary missing after extraction"
    return binary, None


def _run_actionlint_binary(root: Path, binary: str, files: list[Path]) -> tuple[list[str], list[str]]:
    rel_args = [p.relative_to(root).as_posix() for p in files]
    proc = subprocess.run(
        [binary, *rel_args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    output_lines = [
        line for line in (proc.stdout.strip(), proc.stderr.strip()) if line
    ]
    if proc.returncode != 0:
        detail = "\n".join(output_lines) or f"actionlint exited with code {proc.returncode}"
        return [f"WORKFLOW-ACTIONLINT: {detail}"], []
    return [], [f"ACTIONLINT OK: {len(files)} workflow file(s)"]


def check_workflows(
    root: Path,
    *,
    require_actionlint: bool = False,
    install_actionlint: bool = False,
) -> tuple[list[str], list[str]]:
    """Validate workflow YAML files with PyYAML and run actionlint when installed or requested."""
    files = _find_workflow_files(root)
    if not files:
        return ["WORKFLOW-YAML: no workflow files found under .github/workflows/"], []

    errors, notes = _parse_workflow_yaml(root, files)
    if errors:
        return errors, notes

    existing_bin = shutil.which("actionlint")
    if existing_bin is not None:
        lint_errs, lint_notes = _run_actionlint_binary(root, existing_bin, files)
        return lint_errs, [*notes, *lint_notes]

    if install_actionlint:
        with tempfile.TemporaryDirectory(prefix="unpolar-actionlint-") as tmp:
            binary, dl_err = _download_verified_actionlint(Path(tmp))
            if dl_err is not None or binary is None:
                return [dl_err or "WORKFLOW-ACTIONLINT: failed to install actionlint"], notes
            lint_errs, lint_notes = _run_actionlint_binary(root, str(binary), files)
            return lint_errs, [*notes, *lint_notes]

    if require_actionlint:
        msg = (
            "WORKFLOW-ACTIONLINT: actionlint is required but not installed in PATH "
            "(pass --install-actionlint or install actionlint)"
        )
        return [msg], notes

    notes.append("NOTE: local actionlint not installed; GitHub Actions enforces actionlint in CI.")
    return [], notes
