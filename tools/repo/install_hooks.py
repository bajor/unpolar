"""Install untracked local git hook wrappers without dirtying tracked .githooks/."""

from __future__ import annotations

import stat
from pathlib import Path

from .git_ops import run_git

ENTIRE_SHIM_MARKER = "# Entire CLI hooks"
PRE_COMMIT_WRAPPER = """#!/bin/sh
set -eu

REPO_ROOT="$(git rev-parse --show-toplevel)"
if [ -x "$REPO_ROOT/.githooks/pre-commit" ]; then
  exec "$REPO_ROOT/.githooks/pre-commit" "$@"
fi
"""
PRE_PUSH_WRAPPER = """#!/bin/sh
set -eu

REPO_ROOT="$(git rev-parse --show-toplevel)"
if [ -x "$REPO_ROOT/.githooks/pre-push" ]; then
  UNPOLAR_HOOK_NO_CHAIN=1 "$REPO_ROOT/.githooks/pre-push" "$@"
fi

if [ -z "${ENTIRE_CHAINING_PRE_PUSH:-}" ] && [ $# -ge 1 ] && command -v entire >/dev/null 2>&1; then
  entire hooks git pre-push "$1"
fi
"""


def _write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    current_mode = path.stat().st_mode
    path.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def install_hooks(root: Path) -> tuple[int, str]:
    """Install untracked executable pre-commit and pre-push wrappers under git-common-dir."""
    hooks_path_proc = run_git(root, ["config", "--get", "core.hooksPath"], check=False)
    if hooks_path_proc.returncode == 0:
        configured = hooks_path_proc.stdout.decode("utf-8", errors="replace").strip().rstrip("/")
        if configured == ".githooks":
            msg = (
                "ERROR: core.hooksPath must never point to .githooks; "
                "run 'git config --unset core.hooksPath' first."
            )
            return 1, msg

    common_dir_raw = run_git(root, ["rev-parse", "--git-common-dir"]).stdout.decode("utf-8").strip()
    common_dir = Path(common_dir_raw)
    if not common_dir.is_absolute():
        common_dir = (root / common_dir).resolve()
    hooks_dir = common_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)

    _write_executable(hooks_dir / "pre-commit", PRE_COMMIT_WRAPPER)

    pre_push_path = hooks_dir / "pre-push"
    if pre_push_path.is_file() and ENTIRE_SHIM_MARKER in pre_push_path.read_text(
        encoding="utf-8", errors="replace"
    ):
        _write_executable(hooks_dir / "pre-push.pre-entire", PRE_PUSH_WRAPPER)
        return 0, f"Installed pre-commit and chained pre-push.pre-entire wrapper under {hooks_dir}"

    _write_executable(pre_push_path, PRE_PUSH_WRAPPER)
    return 0, f"Installed pre-commit and pre-push wrappers under {hooks_dir}"
