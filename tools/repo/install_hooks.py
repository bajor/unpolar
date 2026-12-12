"""Install untracked local git hook wrappers without dirtying tracked .githooks/."""

from __future__ import annotations

import stat
from dataclasses import dataclass
from pathlib import Path

from .git_ops import run_git

ENTIRE_SHIM_MARKER = "# Entire CLI hooks"
UNPOLAR_HOOK_MARKER = "# unpolar-managed-hook"

LEGACY_P01_PRE_COMMIT_WRAPPER = """#!/bin/sh
set -eu

REPO_ROOT="$(git rev-parse --show-toplevel)"
if [ -x "$REPO_ROOT/.githooks/pre-commit" ]; then
  exec "$REPO_ROOT/.githooks/pre-commit" "$@"
fi
"""

LEGACY_P01_PRE_PUSH_WRAPPER = """#!/bin/sh
set -eu

REPO_ROOT="$(git rev-parse --show-toplevel)"
if [ -x "$REPO_ROOT/.githooks/pre-push" ]; then
  UNPOLAR_HOOK_NO_CHAIN=1 "$REPO_ROOT/.githooks/pre-push" "$@"
fi

if [ -z "${ENTIRE_CHAINING_PRE_PUSH:-}" ] && [ $# -ge 1 ] && command -v entire >/dev/null 2>&1; then
  entire hooks git pre-push "$1"
fi
"""

PRE_COMMIT_WRAPPER = f"""#!/bin/sh
{UNPOLAR_HOOK_MARKER}
set -eu

REPO_ROOT="$(git rev-parse --show-toplevel)"
if [ -x "$REPO_ROOT/.githooks/pre-commit" ]; then
  exec "$REPO_ROOT/.githooks/pre-commit" "$@"
fi
"""

PRE_PUSH_WRAPPER = f"""#!/bin/sh
{UNPOLAR_HOOK_MARKER}
set -eu

REPO_ROOT="$(git rev-parse --show-toplevel)"
if [ -x "$REPO_ROOT/.githooks/pre-push" ]; then
  UNPOLAR_HOOK_NO_CHAIN=1 "$REPO_ROOT/.githooks/pre-push" "$@"
fi

if [ -z "${{ENTIRE_CHAINING_PRE_PUSH:-}}" ] && [ $# -ge 1 ] && command -v entire >/dev/null 2>&1; then
  entire hooks git pre-push "$1"
fi
"""

EXEC_BITS = stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH


@dataclass(frozen=True)
class _HookInstallPlan:
    hook_name: str
    target: Path
    content: str
    chained: bool
    needs_write: bool
    needs_chmod: bool


def _is_managed_wrapper(existing_text: str, legacy_content: str) -> bool:
    return UNPOLAR_HOOK_MARKER in existing_text or existing_text == legacy_content


def _has_exec_bits(path: Path) -> bool:
    return (path.stat().st_mode & EXEC_BITS) == EXEC_BITS


def _plan_single_hook(
    hooks_dir: Path,
    *,
    hook_name: str,
    desired_content: str,
    legacy_content: str,
) -> tuple[_HookInstallPlan | None, str | None]:
    primary = hooks_dir / hook_name
    chained = False
    target = primary

    if primary.is_file():
        primary_text = primary.read_text(encoding="utf-8", errors="replace")
        if ENTIRE_SHIM_MARKER in primary_text:
            chained = True
            target = hooks_dir / f"{hook_name}.pre-entire"

    if target.is_file():
        existing_text = target.read_text(encoding="utf-8", errors="replace")
        if not _is_managed_wrapper(existing_text, legacy_content):
            conflict = (
                f"ERROR: refusing to overwrite unfamiliar git hook '{target}'. "
                f"Safe next step: inspect and back up or remove '{target}', "
                "then re-run 'make bootstrap'."
            )
            return None, conflict
        needs_write = existing_text != desired_content
        needs_chmod = not _has_exec_bits(target)
        return _HookInstallPlan(hook_name, target, desired_content, chained, needs_write, needs_chmod), None

    return _HookInstallPlan(hook_name, target, desired_content, chained, True, True), None


def _check_hooks_path_unset(root: Path) -> str | None:
    proc = run_git(root, ["config", "--get", "core.hooksPath"], check=False)
    if proc.returncode != 0:
        return None
    configured = proc.stdout.decode("utf-8", errors="replace").strip().rstrip("/")
    if not configured:
        return None
    return (
        f"ERROR: git core.hooksPath is set to '{configured}'; keep core.hooksPath unset so "
        "untracked wrappers under .git/hooks/ run without dirtying tracked .githooks/. "
        "Safe next step: run 'git config --unset core.hooksPath' (or '--global' if set globally), "
        "then re-run 'make bootstrap'."
    )


def _apply_plan(plan: _HookInstallPlan) -> bool:
    changed = False
    if plan.needs_write:
        plan.target.write_text(plan.content, encoding="utf-8")
        changed = True
    if plan.needs_chmod or plan.needs_write:
        current_mode = plan.target.stat().st_mode
        new_mode = current_mode | EXEC_BITS
        if new_mode != current_mode:
            plan.target.chmod(new_mode)
            changed = True
    return changed


def install_hooks(root: Path) -> tuple[int, str]:
    """Install untracked executable pre-commit and pre-push wrappers under git-common-dir."""
    hooks_path_err = _check_hooks_path_unset(root)
    if hooks_path_err is not None:
        return 1, hooks_path_err

    common_dir_raw = run_git(root, ["rev-parse", "--git-common-dir"]).stdout.decode("utf-8").strip()
    common_dir = Path(common_dir_raw)
    if not common_dir.is_absolute():
        common_dir = (root / common_dir).resolve()
    hooks_dir = common_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)

    specs = (
        ("pre-commit", PRE_COMMIT_WRAPPER, LEGACY_P01_PRE_COMMIT_WRAPPER),
        ("pre-push", PRE_PUSH_WRAPPER, LEGACY_P01_PRE_PUSH_WRAPPER),
    )
    plans: list[_HookInstallPlan] = []
    for hook_name, desired, legacy in specs:
        plan, conflict = _plan_single_hook(
            hooks_dir,
            hook_name=hook_name,
            desired_content=desired,
            legacy_content=legacy,
        )
        if conflict is not None or plan is None:
            return 1, conflict or f"ERROR: failed to plan hook installation for {hook_name}"
        plans.append(plan)

    changed_names = [plan.target.name for plan in plans if _apply_plan(plan)]
    if not changed_names:
        installed = ", ".join(plan.target.name for plan in plans)
        return 0, f"Hooks already installed and up to date under {hooks_dir} ({installed}; unchanged)"

    labels = ", ".join(
        f"{plan.target.name} (chained)" if plan.chained else plan.target.name for plan in plans
    )
    return 0, f"Installed {labels} under {hooks_dir}"
