#!/usr/bin/env python3
"""Agent-harness PreToolUse and Stop safeguards for github.com/bajor/unpolar (Task 015, section 20.6).

Stdlib-only by design so every harness can invoke this module directly even before `.venv` exists.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

GUIDANCE_DOC_REL = "docs/harness-safeguards-and-verification.md"
HOOK_SCRIPT_REL = "tools/repo/harness_hooks.py"

CONFIGURED_HARNESS_FILES: dict[str, str] = {
    "claude": ".claude/settings.json",
    "codex": ".codex/hooks.json",
    "agy": ".agents/hooks.json",
}

NESTED_ENV_STRIP: frozenset[str] = frozenset(
    {
        "MAKEFLAGS",
        "MFLAGS",
        "MAKELEVEL",
        "STAGED",
        "BASE_SHA",
        "BEFORE_SHA",
        "GITHUB_EVENT_NAME",
        "GITHUB_REF",
        "GITHUB_STEP_SUMMARY",
        "GITHUB_OUTPUT",
    }
)

GIT_GLOBAL_VALUE_FLAGS: frozenset[str] = frozenset(
    {
        "-C",
        "-c",
        "--git-dir",
        "--work-tree",
        "--namespace",
        "--super-prefix",
        "--config-env",
        "--attr-source",
    }
)
GIT_COMMIT_VALUE_FLAGS: frozenset[str] = frozenset(
    {
        "-m",
        "--message",
        "-F",
        "--file",
        "-C",
        "--reuse-message",
        "-c",
        "--reedit-message",
        "--fixup",
        "--squash",
        "--author",
        "--date",
        "-t",
        "--template",
        "--cleanup",
        "--trailer",
        "--pathspec-from-file",
    }
)
GIT_COMMIT_SHORT_REQ_VALUE: frozenset[str] = frozenset("mFcCt")
GIT_COMMIT_SHORT_OPT_VALUE: frozenset[str] = frozenset("uS")
GIT_PUSH_VALUE_FLAGS: frozenset[str] = frozenset(
    {"--repo", "--receive-pack", "--exec", "-o", "--push-option"}
)
GIT_CONFIG_READ_FLAGS: frozenset[str] = frozenset(
    {
        "--get",
        "--get-all",
        "--get-regexp",
        "--get-urlmatch",
        "--list",
        "-l",
        "--show-origin",
        "--show-scope",
    }
)
GIT_CONFIG_WRITE_FLAGS: frozenset[str] = frozenset(
    {"--unset", "--unset-all", "--replace-all", "--add", "--rename-section", "--remove-section"}
)
GIT_CONFIG_VALUE_FLAGS: frozenset[str] = frozenset(
    {"-f", "--file", "--blob", "--type", "--default", "--comment", "--value"}
)
ENTIRE_VALUE_FLAGS: frozenset[str] = frozenset(
    {"--context", "--project", "--repo", "--title", "--description", "--body", "--base", "--branch"}
)

SHELL_DELIMITERS: frozenset[str] = frozenset({";", "|", "&", "\n", "(", ")", "{", "}"})
SHELL_CONTROL_INTRODUCERS: frozenset[str] = frozenset(
    {"if", "then", "else", "elif", "do", "while", "until", "!"}
)
SHELL_WRAPPERS: frozenset[str] = frozenset({"command", "exec", "nohup", "time", "rtk", "sudo"})
SHELL_INTERPRETERS: frozenset[str] = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=(.*)$")
HOOKS_PATH_KEY = "core.hookspath"
SUBSHELL_CMD_RE = re.compile(r"\$\(([^()]+)\)|`([^`]+)`")

RAW_FALLBACK_DENY_RULES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "commit-no-verify",
        re.compile(r"\bgit\b[^;\n|&]*\bcommit\b[^;\n|&]*(?:--no-verify|(?<!\S)-[A-Za-z]*n[A-Za-z]*(?!\S))"),
        "Denied by unpolar safeguard (section 20.6): `git commit --no-verify` / `-n` is forbidden.",
    ),
    (
        "push-no-verify",
        re.compile(r"\bgit\b[^;\n|&]*\bpush\b[^;\n|&]*--no-verify\b"),
        "Denied by unpolar safeguard (section 20.6): `git push --no-verify` is forbidden.",
    ),
    (
        "force-push",
        re.compile(
            r"\bgit\b[^;\n|&]*\bpush\b[^;\n|&]*(?:--force(?:-with-lease|-if-includes)?\b|(?<!\S)-[A-Za-z]*f[A-Za-z]*(?!\S)|\s\+\S+)"
        ),
        "Denied by unpolar safeguard (section 20.6): force pushes are forbidden.",
    ),
    (
        "hooks-path-change",
        re.compile(r"core\.hookspath", re.IGNORECASE),
        "Denied by unpolar safeguard (section 20.6): changing `core.hooksPath` is forbidden.",
    ),
)
RAW_FALLBACK_TRAIL_RE = re.compile(r"\bentire\b[^;\n|&]*\btrail\b[^;\n|&]*\bcreate\b")

MAKEFILE_TARGET_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)\s*:(?!=)", re.MULTILINE)
FENCED_BLOCK_RE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`([^`\n]+)`")
MAKE_INVOCATION_RE = re.compile(r"(?<![A-Za-z0-9_./-])make\s+([A-Za-z0-9][A-Za-z0-9_.-]*)")
REPO_CMD_INVOCATION_RE = re.compile(r"(?<![A-Za-z0-9_./-])tools/repo\s+([A-Za-z0-9][A-Za-z0-9_.-]*)")
SUBPARSER_ADD_RE = re.compile(r'sub\.add_parser\(\s*["\']([A-Za-z0-9][A-Za-z0-9_.-]*)["\']')
MAX_OUTPUT_CHARS = 3500


class HarnessKind(Enum):
    """Configured agent harnesses with project-level command hooks."""

    CLAUDE = "claude"
    CODEX = "codex"
    AGY = "agy"


class PreToolAction(Enum):
    """Typed policy decision for a shell tool call."""

    ALLOW = "allow"
    DENY = "deny"
    CHECK_FAST_THEN_ALLOW = "check_fast_then_allow"


@dataclass(frozen=True)
class PolicyDecision:
    """Immutable result of evaluating a shell command against unpolar safeguards."""

    action: PreToolAction
    rule_id: str
    reason: str = ""


def _split_shell_command_strings(command: str) -> list[str] | None:
    """Split a shell script on unquoted delimiters while joining `\\<nl>` and stripping `#` comments."""
    segments: list[str] = []
    buf: list[str] = []
    in_single = False
    in_double = False
    idx = 0
    length = len(command)

    while idx < length:
        ch = command[idx]
        if in_single:
            buf.append(ch)
            if ch == "'":
                in_single = False
            idx += 1
            continue
        if ch == "\\":
            if idx + 1 < length and command[idx + 1] == "\n":
                idx += 2
                continue
            if idx + 2 < length and command[idx + 1] == "\r" and command[idx + 2] == "\n":
                idx += 3
                continue
            buf.append(ch)
            if idx + 1 < length:
                buf.append(command[idx + 1])
                idx += 2
            else:
                idx += 1
            continue
        if in_double:
            buf.append(ch)
            if ch == '"':
                in_double = False
            idx += 1
            continue
        if ch == "'":
            in_single = True
            buf.append(ch)
            idx += 1
            continue
        if ch == '"':
            in_double = True
            buf.append(ch)
            idx += 1
            continue
        if ch == "#" and (not buf or buf[-1] in " \t\r"):
            while idx < length and command[idx] != "\n":
                idx += 1
            continue
        if ch in SHELL_DELIMITERS:
            seg = "".join(buf).strip()
            if seg:
                segments.append(seg)
            buf.clear()
            idx += 1
            continue
        buf.append(ch)
        idx += 1

    if in_single or in_double:
        return None
    tail = "".join(buf).strip()
    if tail:
        segments.append(tail)
    return segments


def _split_shell_segments(command: str) -> list[list[str]] | None:
    """Tokenize a shell command into pipeline/chain/multiline segments; return None on syntax error."""
    raw_segments = _split_shell_command_strings(command)
    if raw_segments is None:
        return None
    segments: list[list[str]] = []
    for raw_seg in raw_segments:
        try:
            tokens = shlex.split(raw_seg, posix=True, comments=False)
        except ValueError:
            return None
        if tokens:
            segments.append(tokens)
    return segments


def _extract_nested_commands(command: str) -> list[str]:
    """Extract simple $(...) and `...` subshell commands for recursive inspection."""
    nested: list[str] = []
    for match in SUBSHELL_CMD_RE.finditer(command):
        body = (match.group(1) or match.group(2) or "").strip()
        if body:
            nested.append(body)
    return nested


def _has_hooks_path_env_assignment(assignments: list[str]) -> bool:
    for item in assignments:
        name, sep, value = item.partition("=")
        if sep and HOOKS_PATH_KEY in value.lower() and name.upper().startswith("GIT_CONFIG"):
            return True
    return False


def _strip_env_and_wrappers(tokens: list[str]) -> tuple[list[str], list[str]]:
    """Strip leading env assignments and shell wrappers, returning (env_assignments, remainder)."""
    env_assigns: list[str] = []
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok in SHELL_CONTROL_INTRODUCERS:
            idx += 1
            continue
        if ENV_ASSIGN_RE.match(tok):
            env_assigns.append(tok)
            idx += 1
            continue
        base = Path(tok).name
        if base == "env":
            idx += 1
            while idx < len(tokens):
                arg = tokens[idx]
                if arg in ("-u", "--unset", "-C", "--chdir") and idx + 1 < len(tokens):
                    idx += 2
                elif arg.startswith("-"):
                    idx += 1
                elif ENV_ASSIGN_RE.match(arg):
                    env_assigns.append(arg)
                    idx += 1
                else:
                    break
            continue
        if base in SHELL_WRAPPERS:
            idx += 1
            while idx < len(tokens) and tokens[idx].startswith("-"):
                idx += 1
            continue
        break
    return env_assigns, tokens[idx:]


def _extract_shell_c_payload(tokens: list[str]) -> str | None:
    """Return the script string when tokens invoke `sh -c <cmd>` / `bash -o pipefail -c -- <cmd>`."""
    if not tokens or Path(tokens[0]).name not in SHELL_INTERPRETERS:
        return None
    idx = 1
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "--":
            return None
        if tok in ("-o", "+o"):
            idx += 2
            continue
        if tok == "-c" or (tok.startswith("-") and not tok.startswith("--") and "c" in tok[1:]):
            next_idx = idx + 1
            if next_idx < len(tokens) and tokens[next_idx] == "--":
                next_idx += 1
            return tokens[next_idx] if next_idx < len(tokens) else None
        if tok.startswith(("-", "+")):
            idx += 1
            continue
        return None
    return None


def _deny_hooks_path(detail: str) -> PolicyDecision:
    return PolicyDecision(
        action=PreToolAction.DENY,
        rule_id="hooks-path-change",
        reason=f"Denied by unpolar safeguard (section 20.6): {detail}.",
    )


def _check_git_global_hooks_path(tok: str, next_tok: str | None) -> PolicyDecision | None:
    low = tok.lower()
    if tok == "-c" and next_tok is not None and HOOKS_PATH_KEY in next_tok.lower():
        return _deny_hooks_path("overriding `core.hooksPath` via `git -c` is forbidden")
    if tok.startswith("-c") and len(tok) > 2 and HOOKS_PATH_KEY in low[2:]:
        return _deny_hooks_path("overriding `core.hooksPath` via `git -c` is forbidden")
    if low.startswith("--config-env=") and HOOKS_PATH_KEY in low:
        return _deny_hooks_path("overriding `core.hooksPath` via `--config-env` is forbidden")
    if tok == "--config-env" and next_tok is not None and HOOKS_PATH_KEY in next_tok.lower():
        return _deny_hooks_path("overriding `core.hooksPath` via `--config-env` is forbidden")
    return None


def _parse_git_invocation(tokens: list[str]) -> tuple[PolicyDecision | None, str, list[str]]:
    """Parse git global options; return (early_deny, subcommand, subcommand_args)."""
    idx = 1
    while idx < len(tokens):
        tok = tokens[idx]
        next_tok = tokens[idx + 1] if idx + 1 < len(tokens) else None
        deny = _check_git_global_hooks_path(tok, next_tok)
        if deny is not None:
            return deny, "", []
        if tok in GIT_GLOBAL_VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        return None, tok, tokens[idx + 1 :]
    return None, "", []


def _scan_commit_short_cluster(short: str) -> tuple[PolicyDecision | None, bool]:
    """Scan a `git commit` short-flag cluster; return (deny_decision, consumes_next_argv)."""
    for pos, ch in enumerate(short):
        if ch == "n":
            return (
                PolicyDecision(
                    action=PreToolAction.DENY,
                    rule_id="commit-no-verify",
                    reason="Denied by unpolar safeguard (section 20.6): `git commit -n` (`--no-verify`) is forbidden.",
                ),
                False,
            )
        if ch in GIT_COMMIT_SHORT_REQ_VALUE:
            return None, pos == len(short) - 1
        if ch in GIT_COMMIT_SHORT_OPT_VALUE:
            return None, False
    return None, False


def _check_git_commit(args: list[str]) -> PolicyDecision | None:
    idx = 0
    while idx < len(args):
        tok = args[idx]
        if tok == "--":
            break
        if tok == "--no-verify":
            return PolicyDecision(
                action=PreToolAction.DENY,
                rule_id="commit-no-verify",
                reason="Denied by unpolar safeguard (section 20.6): `git commit --no-verify` is forbidden.",
            )
        if tok in GIT_COMMIT_VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith("--"):
            idx += 1
            continue
        if tok.startswith("-") and len(tok) > 1:
            deny, consumes_next = _scan_commit_short_cluster(tok[1:])
            if deny is not None:
                return deny
            idx += 2 if consumes_next else 1
            continue
        idx += 1
    return None


def _scan_push_short_cluster(short: str) -> tuple[PolicyDecision | None, bool]:
    """Scan a `git push` short-flag cluster; return (deny_decision, consumes_next_argv)."""
    for pos, ch in enumerate(short):
        if ch == "f":
            return (
                PolicyDecision(
                    action=PreToolAction.DENY,
                    rule_id="force-push",
                    reason="Denied by unpolar safeguard (section 20.6): `git push -f` (force push) is forbidden.",
                ),
                False,
            )
        if ch == "o":
            return None, pos == len(short) - 1
    return None, False


def _check_push_long_flag(tok: str) -> PolicyDecision | None:
    if tok == "--no-verify":
        return PolicyDecision(
            action=PreToolAction.DENY,
            rule_id="push-no-verify",
            reason="Denied by unpolar safeguard (section 20.6): `git push --no-verify` is forbidden.",
        )
    if tok in ("--force", "--force-with-lease", "--force-if-includes") or tok.startswith("--force-with-lease="):
        return PolicyDecision(
            action=PreToolAction.DENY,
            rule_id="force-push",
            reason="Denied by unpolar safeguard (section 20.6): force pushes are forbidden.",
        )
    return None


def _check_git_push(args: list[str]) -> PolicyDecision | None:
    idx = 0
    positionals: list[str] = []
    after_sep = False
    while idx < len(args):
        tok = args[idx]
        if not after_sep and tok == "--":
            after_sep = True
            idx += 1
            continue
        if not after_sep:
            deny = _check_push_long_flag(tok)
            if deny is not None:
                return deny
            if tok in GIT_PUSH_VALUE_FLAGS:
                idx += 2
                continue
            if tok.startswith("--"):
                idx += 1
                continue
            if tok.startswith("-") and len(tok) > 1:
                short_deny, consumes_next = _scan_push_short_cluster(tok[1:])
                if short_deny is not None:
                    return short_deny
                idx += 2 if consumes_next else 1
                continue
        positionals.append(tok)
        idx += 1

    # Any positional starting with '+' force-updates the remote ref (`git push origin +HEAD:main`, `--repo=origin +HEAD:main`, or `+HEAD:main`).
    for refspec in positionals:
        if refspec.startswith("+"):
            return PolicyDecision(
                action=PreToolAction.DENY,
                rule_id="force-push",
                reason="Denied by unpolar safeguard (section 20.6): force-push refspec (`+<ref>`) is forbidden.",
            )
    return None


def _check_git_config(args: list[str]) -> PolicyDecision | None:
    if not any(HOOKS_PATH_KEY in tok.lower() for tok in args):
        return None
    is_read = False
    is_write = False
    positionals: list[str] = []
    idx = 0
    while idx < len(args):
        tok = args[idx]
        if tok == "--":
            positionals.extend(args[idx + 1 :])
            break
        if tok in GIT_CONFIG_WRITE_FLAGS:
            is_write = True
            idx += 1
            continue
        if tok in GIT_CONFIG_READ_FLAGS:
            is_read = True
            idx += 1
            continue
        if tok in GIT_CONFIG_VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        positionals.append(tok)
        idx += 1

    if positionals and positionals[0] in ("get", "list"):
        return None
    if positionals and positionals[0] in ("set", "unset"):
        is_write = True
    if not is_write and (is_read or len(positionals) <= 1):
        return None
    return _deny_hooks_path("modifying `core.hooksPath` is forbidden")


def _is_entire_trail_create(tokens: list[str]) -> bool:
    if not tokens or Path(tokens[0]).name != "entire":
        return False
    positionals: list[str] = []
    idx = 1
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "--":
            break
        if tok in ENTIRE_VALUE_FLAGS:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        positionals.append(tok)
        idx += 1
    return len(positionals) >= 2 and positionals[0] == "trail" and positionals[1] == "create"


def _evaluate_segment(tokens: list[str]) -> PolicyDecision:
    env_assigns, cmd = _strip_env_and_wrappers(tokens)
    if _has_hooks_path_env_assignment(env_assigns):
        return _deny_hooks_path("setting `core.hooksPath` via GIT_CONFIG env is forbidden")
    if not cmd:
        return PolicyDecision(action=PreToolAction.ALLOW, rule_id="allow")

    nested_script = _extract_shell_c_payload(cmd)
    if nested_script is not None:
        return evaluate_shell_command(nested_script)

    exe = Path(cmd[0]).name
    if exe == "export" and _has_hooks_path_env_assignment(cmd[1:]):
        return _deny_hooks_path("exporting `core.hooksPath` via GIT_CONFIG env is forbidden")

    if exe == "git":
        early_deny, subcmd, sub_args = _parse_git_invocation(cmd)
        if early_deny is not None:
            return early_deny
        if subcmd == "commit":
            return _check_git_commit(sub_args) or PolicyDecision(action=PreToolAction.ALLOW, rule_id="allow")
        if subcmd == "push":
            return _check_git_push(sub_args) or PolicyDecision(action=PreToolAction.ALLOW, rule_id="allow")
        if subcmd == "config":
            return _check_git_config(sub_args) or PolicyDecision(action=PreToolAction.ALLOW, rule_id="allow")
        return PolicyDecision(action=PreToolAction.ALLOW, rule_id="allow")

    if _is_entire_trail_create(cmd):
        return PolicyDecision(
            action=PreToolAction.CHECK_FAST_THEN_ALLOW,
            rule_id="trail-create-check-fast",
            reason="Running `make check-fast` before `entire trail create` (Task 015 / P14 safeguard).",
        )
    return PolicyDecision(action=PreToolAction.ALLOW, rule_id="allow")


def _evaluate_raw_fallback(command: str) -> PolicyDecision:
    for rule_id, pattern, reason in RAW_FALLBACK_DENY_RULES:
        if pattern.search(command) is not None:
            return PolicyDecision(action=PreToolAction.DENY, rule_id=rule_id, reason=reason)
    if RAW_FALLBACK_TRAIL_RE.search(command) is not None:
        return PolicyDecision(
            action=PreToolAction.CHECK_FAST_THEN_ALLOW,
            rule_id="trail-create-check-fast",
            reason="Running `make check-fast` before `entire trail create` (Task 015 / P14 safeguard).",
        )
    return PolicyDecision(action=PreToolAction.ALLOW, rule_id="allow")


def evaluate_shell_command(command: str) -> PolicyDecision:
    """Evaluate a shell command string against B1 (bypass rules) and B3 (`entire trail create`)."""
    stripped = command.strip()
    if not stripped:
        return PolicyDecision(action=PreToolAction.ALLOW, rule_id="allow")

    decisions: list[PolicyDecision] = [
        evaluate_shell_command(nested) for nested in _extract_nested_commands(stripped)
    ]
    segments = _split_shell_segments(stripped)
    if segments is None:
        decisions.append(_evaluate_raw_fallback(stripped))
    else:
        decisions.extend(_evaluate_segment(segment) for segment in segments)

    for decision in decisions:
        if decision.action is PreToolAction.DENY:
            return decision
    for decision in decisions:
        if decision.action is PreToolAction.CHECK_FAST_THEN_ALLOW:
            return decision
    return PolicyDecision(action=PreToolAction.ALLOW, rule_id="allow")


def _extract_command_from_payload(harness: HarnessKind, payload: dict[str, Any]) -> str | None:
    """Extract the shell command string from a harness PreToolUse JSON payload."""
    if harness is HarnessKind.AGY:
        tool_call = payload.get("toolCall")
        if not isinstance(tool_call, dict):
            return None
        tool_name = str(tool_call.get("name", ""))
        if tool_name and tool_name != "run_command":
            return None
        args = tool_call.get("args")
        if isinstance(args, dict) and isinstance(args.get("CommandLine"), str):
            return args["CommandLine"]
        return None

    tool_name = str(payload.get("tool_name", ""))
    if tool_name and tool_name not in ("Bash", "bash", "shell", "exec_command"):
        return None
    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict):
        for key in ("command", "cmd"):
            if isinstance(tool_input.get(key), str):
                return tool_input[key]
    return None


def _resolve_repo_root(payload: dict[str, Any]) -> Path:
    """Resolve the git repository root from payload `cwd` or fallback to this file's repo."""
    raw_cwd = payload.get("cwd")
    candidates: list[Path] = []
    if isinstance(raw_cwd, str) and raw_cwd.strip():
        candidates.append(Path(raw_cwd.strip()))
    candidates.append(Path.cwd())
    for candidate in candidates:
        if not candidate.exists():
            continue
        proc = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=candidate,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return Path(proc.stdout.strip()).resolve()
    return Path(__file__).resolve().parents[2]


def _truncate_output(text: str) -> str:
    cleaned = text.strip()
    if len(cleaned) <= MAX_OUTPUT_CHARS:
        return cleaned
    return "... (truncated) ...\n" + cleaned[-MAX_OUTPUT_CHARS:]


def _run_make_check_fast(repo_root: Path) -> tuple[bool, str]:
    """Execute `make check-fast` in `repo_root` with clean Make environment variables."""
    env = {k: v for k, v in os.environ.items() if k not in NESTED_ENV_STRIP}
    proc = subprocess.run(
        ["make", "check-fast"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if proc.returncode == 0:
        return True, ""
    combined = "\n".join(part for part in (proc.stdout.strip(), proc.stderr.strip()) if part)
    detail = _truncate_output(combined) or "(no output)"
    return False, f"`make check-fast` failed (exit {proc.returncode}):\n{detail}"


def _parse_stdin_json(raw_stdin: str) -> dict[str, Any]:
    if not raw_stdin.strip():
        return {}
    try:
        parsed: Any = json.loads(raw_stdin)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _emit_pre_tool_result(
    harness: HarnessKind,
    *,
    allow: bool,
    reason: str = "",
) -> tuple[int, str, str]:
    if harness is HarnessKind.AGY:
        body: dict[str, str] = {"decision": "allow"} if allow else {"decision": "deny", "reason": reason}
        return 0, json.dumps(body) + "\n", ""
    if allow:
        return 0, "", ""
    return 2, "", reason.rstrip() + "\n"


def _emit_stop_result(
    harness: HarnessKind,
    *,
    allow_stop: bool,
    reason: str = "",
) -> tuple[int, str, str]:
    if harness is HarnessKind.AGY:
        body: dict[str, str] = {"decision": "stop"} if allow_stop else {"decision": "continue", "reason": reason}
        return 0, json.dumps(body) + "\n", ""
    if allow_stop:
        return 0, "", ""
    return 2, "", reason.rstrip() + "\n"


def handle_pre_tool(harness: HarnessKind, raw_stdin: str) -> tuple[int, str, str]:
    """Run PreToolUse safeguard for one harness; return (exit_code, stdout, stderr)."""
    payload = _parse_stdin_json(raw_stdin)
    command = _extract_command_from_payload(harness, payload)
    if command is None:
        return _emit_pre_tool_result(harness, allow=True)

    decision = evaluate_shell_command(command)
    if decision.action is PreToolAction.DENY:
        return _emit_pre_tool_result(harness, allow=False, reason=decision.reason)
    if decision.action is PreToolAction.CHECK_FAST_THEN_ALLOW:
        repo_root = _resolve_repo_root(payload)
        ok, failure_output = _run_make_check_fast(repo_root)
        if not ok:
            reason = (
                "Denied `entire trail create` by unpolar safeguard (Task 015 / P14): "
                f"{failure_output}"
            )
            return _emit_pre_tool_result(harness, allow=False, reason=reason)
    return _emit_pre_tool_result(harness, allow=True)


def handle_stop(harness: HarnessKind, raw_stdin: str) -> tuple[int, str, str]:
    """Run end-of-turn Stop safeguard (`make check-fast`) for one harness."""
    payload = _parse_stdin_json(raw_stdin)
    if harness is HarnessKind.AGY:
        term_reason = str(payload.get("terminationReason", "")).strip()
        if term_reason and term_reason != "NO_TOOL_CALL":
            return _emit_stop_result(harness, allow_stop=True)

    repo_root = _resolve_repo_root(payload)
    ok, failure_output = _run_make_check_fast(repo_root)
    if ok:
        return _emit_stop_result(harness, allow_stop=True)
    reason = f"End-of-turn safeguard blocked stop (section 20.6): {failure_output}"
    return _emit_stop_result(harness, allow_stop=False, reason=reason)


def _read_repo_file(root: Path, rel_path: str, *, staged: bool) -> str | None:
    """Read a tracked file from the git index (staged) or working tree (stdlib-only)."""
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
    """Extract `make <target>` targets and `tools/repo <cmd>` subcommands from code blocks and inline spans."""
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
        if not any(HOOK_SCRIPT_REL in c and "pre-tool" in c for c in pre_cmds):
            errors.append(f"GEN-01 (harness-safeguards): '{rel_path}' missing PreToolUse safeguard command")
        if not any(HOOK_SCRIPT_REL in c and "stop" in c for c in stop_cmds):
            errors.append(f"GEN-01 (harness-safeguards): '{rel_path}' missing Stop safeguard command")
    return errors, {"harness_configs_checked": checked}


def check_harness_safeguards(root: Path, *, staged: bool = False) -> tuple[list[str], dict[str, int]]:
    """Run all static harness safeguard checks (configs + local R1 guidance A2)."""
    cfg_errs, cfg_stats = check_harness_configs(root, staged=staged)
    guide_errs, guide_stats = check_guidance_commands(root, staged=staged)
    return [*cfg_errs, *guide_errs], {**cfg_stats, **guide_stats}


def dispatch_hook_event(event: str, harness: HarnessKind) -> int:
    """Read hook stdin JSON, execute the safeguard event handler, and write outputs."""
    raw_stdin = sys.stdin.read()
    if event == "pre-tool":
        code, out, err = handle_pre_tool(harness, raw_stdin)
    else:
        code, out, err = handle_stop(harness, raw_stdin)
    if out:
        sys.stdout.write(out)
    if err:
        sys.stderr.write(err)
    return code


def run_cli(argv: list[str] | None = None) -> int:
    """CLI entry point for direct hook invocation (`harness_hooks.py <pre-tool|stop> --harness ...`)."""
    parser = argparse.ArgumentParser(prog="harness_hooks.py", description="unpolar agent-harness safeguard hooks")
    sub = parser.add_subparsers(dest="event", required=True)
    for event_name in ("pre-tool", "stop"):
        p_ev = sub.add_parser(event_name)
        p_ev.add_argument(
            "--harness",
            choices=[h.value for h in HarnessKind],
            required=True,
        )
    args = parser.parse_args(argv)
    return dispatch_hook_event(args.event, HarnessKind(args.harness))


if __name__ == "__main__":
    raise SystemExit(run_cli())
