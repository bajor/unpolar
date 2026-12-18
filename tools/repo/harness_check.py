"""Static verification of configured agent-harness hooks and local R1 guidance (Task 015, GEN-01/A2).

Stdlib-only so it has zero external dependencies beyond git and Python stdlib.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from .harness_hooks import HarnessKind

GUIDANCE_DOC_REL = "docs/harness-safeguards-and-verification.md"
HOOK_SCRIPT_REL = "tools/repo/harness_hooks.py"

CONFIGURED_HARNESS_FILES: dict[str, str] = {
    "claude": ".claude/settings.json",
    "codex": ".codex/hooks.json",
    "agy": ".agents/hooks.json",
}

MAKEFILE_TARGET_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)\s*:(?!=)", re.MULTILINE)
FENCED_BLOCK_RE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
MAKE_INVOCATION_RE = re.compile(r"(?<![A-Za-z0-9_./-])make\s+([A-Za-z0-9][A-Za-z0-9_.-]*)")
REPO_CMD_INVOCATION_RE = re.compile(r"(?<![A-Za-z0-9_./-])tools/repo\s+([A-Za-z0-9][A-Za-z0-9_.-]*)")
SUBPARSER_ADD_RE = re.compile(r'sub\.add_parser\(\s*["\']([A-Za-z0-9][A-Za-z0-9_.-]*)["\']')


def _read_repo_file(root: Path, rel_path: str, *, staged: bool) -> str | None:
    """Read a tracked file from the git index (staged) or working tree."""
    if staged:
        proc = subprocess.run(
            ["git", "show", f":{rel_path}"],
            cwd=root,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            return None
        return proc.stdout.decode("utf-8", errors="replace")
    target = root / rel_path
    return target.read_text(encoding="utf-8", errors="replace") if target.is_file() else None


def extract_guidance_commands(markdown_text: str) -> tuple[list[str], list[str]]:
    """Extract `make <target>` targets and `tools/repo <cmd>` subcommands from code blocks and spans."""
    code_fragments: list[str] = [m.group(1) for m in FENCED_BLOCK_RE.finditer(markdown_text)]
    without_fences = FENCED_BLOCK_RE.sub("", markdown_text)
    code_fragments.extend(m.group(1) for m in INLINE_CODE_RE.finditer(without_fences))

    make_targets: set[str] = set()
    repo_commands: set[str] = set()
    for fragment in code_fragments:
        make_targets.update(MAKE_INVOCATION_RE.findall(fragment))
        repo_commands.update(REPO_CMD_INVOCATION_RE.findall(fragment))
    return sorted(make_targets), sorted(repo_commands)


def load_makefile_targets(root: Path, *, staged: bool = False) -> set[str]:
    """Read declared non-dot targets from the root Makefile (excluding `:=` variable assignments)."""
    text = _read_repo_file(root, "Makefile", staged=staged)
    if text is None:
        return set()
    return {target for target in MAKEFILE_TARGET_RE.findall(text) if not target.startswith(".")}


def load_repo_cli_commands(root: Path, *, staged: bool = False) -> set[str]:
    """Extract public `tools/repo` subcommand names from `tools/repo/cli.py`."""
    text = _read_repo_file(root, "tools/repo/cli.py", staged=staged)
    if text is None:
        return set()
    return {name for name in SUBPARSER_ADD_RE.findall(text) if not name.startswith("_")}


def check_guidance_commands(
    root: Path,
    *,
    guidance_rel: str = GUIDANCE_DOC_REL,
    staged: bool = False,
) -> tuple[list[str], dict[str, int]]:
    """Verify A2: every `make` target and `tools/repo` command in local R1 guidance exists."""
    text = _read_repo_file(root, guidance_rel, staged=staged)
    if text is None:
        return [f"GEN-01 (harness-safeguards): missing local R1 verification guidance '{guidance_rel}'"], {}

    referenced_make, referenced_repo = extract_guidance_commands(text)
    if not referenced_make and not referenced_repo:
        return [f"GEN-01 (harness-safeguards): '{guidance_rel}' names no `make` or `tools/repo` commands"], {}

    defined_make = load_makefile_targets(root, staged=staged)
    defined_repo = load_repo_cli_commands(root, staged=staged)
    errors: list[str] = [
        f"GEN-01 (harness-safeguards): '{guidance_rel}' references undefined make target 'make {target}'"
        for target in referenced_make
        if target not in defined_make
    ]
    errors.extend(
        f"GEN-01 (harness-safeguards): '{guidance_rel}' references undefined tools/repo command 'tools/repo {cmd}'"
        for cmd in referenced_repo
        if cmd not in defined_repo
    )
    return errors, {
        "make_commands_checked": len(referenced_make),
        "repo_commands_checked": len(referenced_repo),
    }


def _extract_group_commands(groups: Any) -> list[str]:
    """Collect command strings from a list of `{hooks: [{command: ...}]}` matcher groups."""
    if not isinstance(groups, list):
        return []
    return [
        hook["command"]
        for group in groups
        if isinstance(group, dict) and isinstance(group.get("hooks"), list)
        for hook in group["hooks"]
        if isinstance(hook, dict) and isinstance(hook.get("command"), str)
    ]


def _collect_hook_commands(config_data: dict[str, Any], harness: HarnessKind) -> tuple[list[str], list[str]]:
    """Extract (pre_tool_commands, stop_commands) from a parsed harness hook config."""
    if harness is HarnessKind.AGY:
        pre_cmds: list[str] = []
        stop_cmds: list[str] = []
        for entry in config_data.values():
            if not isinstance(entry, dict) or entry.get("enabled") is False:
                continue
            pre_cmds.extend(_extract_group_commands(entry.get("PreToolUse")))
            stop_list = entry.get("Stop")
            if isinstance(stop_list, list):
                stop_cmds.extend(
                    h["command"]
                    for h in stop_list
                    if isinstance(h, dict) and isinstance(h.get("command"), str)
                )
        return pre_cmds, stop_cmds

    hooks_root = config_data.get("hooks")
    if not isinstance(hooks_root, dict):
        return [], []
    return (
        _extract_group_commands(hooks_root.get("PreToolUse")),
        _extract_group_commands(hooks_root.get("Stop")),
    )


def check_harness_configs(root: Path, *, staged: bool = False) -> tuple[list[str], dict[str, int]]:
    """Verify every configured harness hook file parses and wires both PreToolUse and Stop."""
    errors: list[str] = []
    checked = 0
    for harness_name, rel_path in sorted(CONFIGURED_HARNESS_FILES.items()):
        harness = HarnessKind(harness_name)
        raw = _read_repo_file(root, rel_path, staged=staged)
        if raw is None:
            errors.append(f"GEN-01 (harness-safeguards): missing harness hook config '{rel_path}'")
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"GEN-01 (harness-safeguards): invalid JSON in '{rel_path}' ({exc})")
            continue
        if not isinstance(data, dict):
            errors.append(f"GEN-01 (harness-safeguards): '{rel_path}' root must be a JSON object")
            continue
        checked += 1
        pre_cmds, stop_cmds = _collect_hook_commands(data, harness)
        expected_flag = f"--harness {harness.value}"
        if not any(HOOK_SCRIPT_REL in c and "pre-tool" in c and expected_flag in c for c in pre_cmds):
            errors.append(f"GEN-01 (harness-safeguards): '{rel_path}' missing PreToolUse safeguard command")
        if not any(HOOK_SCRIPT_REL in c and "stop" in c and expected_flag in c for c in stop_cmds):
            errors.append(f"GEN-01 (harness-safeguards): '{rel_path}' missing Stop safeguard command")
    return errors, {"harness_configs_checked": checked}


def check_harness_safeguards(root: Path, *, staged: bool = False) -> tuple[list[str], dict[str, int]]:
    """Run all static harness safeguard checks (configs + local R1 guidance A2)."""
    cfg_errs, cfg_stats = check_harness_configs(root, staged=staged)
    guide_errs, guide_stats = check_guidance_commands(root, staged=staged)
    return [*cfg_errs, *guide_errs], {**cfg_stats, **guide_stats}
