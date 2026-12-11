"""Protected-path gate (POL-01, PKG-01) and fail-fast CI scope planning."""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .git_ops import list_diff_paths, match_glob, run_git
from .ownership import REGISTRY_FILENAME, diff_protected_registry_fields

PROTECTED_PATHS_REL = Path("tools/repo/protected-paths.yaml")


def _load_policy_doc(root: Path) -> tuple[dict[str, Any] | None, list[str]]:
    config_path = root / PROTECTED_PATHS_REL
    if not config_path.is_file():
        return None, [f"POL-01: {PROTECTED_PATHS_REL.as_posix()} is missing"]
    try:
        loaded: Any = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        return None, [f"POL-01: {PROTECTED_PATHS_REL.as_posix()} failed to parse ({exc})"]
    if not isinstance(loaded, dict):
        return None, [f"POL-01: {PROTECTED_PATHS_REL.as_posix()} must be a YAML mapping"]
    return loaded, []


def load_protected_patterns(root: Path) -> tuple[list[str], list[str]]:
    """Load authoritative protected-path patterns from tools/repo/protected-paths.yaml."""
    loaded, errors = _load_policy_doc(root)
    if errors or loaded is None:
        return [], errors

    raw_patterns = loaded.get("protected_paths")
    if not isinstance(raw_patterns, list) or not raw_patterns:
        return [], [f"POL-01: {PROTECTED_PATHS_REL.as_posix()} must define non-empty protected_paths"]

    patterns: list[str] = []
    for item in raw_patterns:
        if not isinstance(item, str) or not item.strip():
            return [], [f"POL-01: {PROTECTED_PATHS_REL.as_posix()} contains invalid pattern entry"]
        patterns.append(item.strip())
    return patterns, []


def load_protected_registry_fields(
    root: Path,
) -> tuple[tuple[str, ...], tuple[str, ...], list[str]]:
    """Load protected module registry field names from the authoritative policy file."""
    loaded, errors = _load_policy_doc(root)
    if errors or loaded is None:
        return (), (), errors
    raw_fields = loaded.get("protected_registry_fields")
    if not isinstance(raw_fields, dict):
        return (), (), []
    top_raw = raw_fields.get("top_level", [])
    mod_raw = raw_fields.get("module_level", [])
    if not isinstance(top_raw, list) or not all(isinstance(v, str) and v.strip() for v in top_raw):
        return (), (), [f"POL-01: {PROTECTED_PATHS_REL.as_posix()} has invalid top_level fields"]
    if not isinstance(mod_raw, list) or not all(isinstance(v, str) and v.strip() for v in mod_raw):
        return (), (), [f"POL-01: {PROTECTED_PATHS_REL.as_posix()} has invalid module_level fields"]
    return (
        tuple(v.strip() for v in top_raw),
        tuple(v.strip() for v in mod_raw),
        [],
    )


def _read_git_blob(root: Path, ref: str, rel_path: str) -> bytes | None:
    proc = run_git(root, ["show", f"{ref}:{rel_path}"], check=False)
    return proc.stdout if proc.returncode == 0 else None


def match_protected_paths(changed_paths: list[str], patterns: list[str]) -> list[str]:
    """Return sorted changed paths matching any protected-path pattern."""
    return sorted(
        path
        for path in changed_paths
        if any(match_glob(path, pattern) for pattern in patterns)
    )


def _write_github_outputs(path_str: str | None, values: dict[str, str]) -> None:
    if not path_str:
        return
    with Path(path_str).open("a", encoding="utf-8") as fh:
        fh.writelines(f"{key}={val}\n" for key, val in values.items())


def _append_step_summary(lines: list[str]) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if not summary_path:
        return
    with Path(summary_path).open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def _changed_registry_fields(
    root: Path,
    base: str,
    head: str,
    matched: list[str],
) -> tuple[list[str], list[str]]:
    if REGISTRY_FILENAME not in matched:
        return [], []
    top_fields, mod_fields, field_errors = load_protected_registry_fields(root)
    if field_errors:
        return [], field_errors
    return (
        diff_protected_registry_fields(
            _read_git_blob(root, base, REGISTRY_FILENAME),
            _read_git_blob(root, head, REGISTRY_FILENAME),
            top_level_fields=top_fields,
            module_level_fields=mod_fields,
        ),
        [],
    )


def run_policy_gate(
    root: Path,
    *,
    base: str,
    head: str = "HEAD",
    github_output: str | None = None,
) -> tuple[int, list[str], str]:
    """Evaluate POL-01/PKG-01 protected paths for base..head and write CI outputs."""
    patterns, errors = load_protected_patterns(root)
    if errors:
        return 1, errors, ""

    changed = list_diff_paths(root, base=base, head=head, include_deleted=True)
    matched = match_protected_paths(changed, patterns)
    protected_fields, field_errors = _changed_registry_fields(root, base, head, matched)
    if field_errors:
        return 1, field_errors, ""

    needs_approval = "true" if matched else "false"
    _write_github_outputs(github_output, {"needs_maintainer_approval": needs_approval})
    _append_step_summary(
        _format_policy_summary(base, head, len(changed), matched, protected_fields, needs_approval)
    )

    lines = [f"needs_maintainer_approval={needs_approval}"]
    lines.extend(f"protected={path}" for path in matched)
    lines.extend(f"protected_field={field}" for field in protected_fields)
    return 0, [], "\n".join(lines)


def _format_policy_summary(
    base: str,
    head: str,
    changed_count: int,
    matched: list[str],
    protected_fields: list[str],
    needs_approval: str,
) -> list[str]:
    summary_lines = [
        "## Policy Gate (POL-01 / PKG-01)",
        "",
        f"- Base: `{base}`",
        f"- Head: `{head}`",
        f"- Changed files: `{changed_count}`",
        f"- Protected matches: `{len(matched)}`",
        f"- `needs_maintainer_approval`: `{needs_approval}`",
        "",
    ]
    if matched:
        summary_lines.extend(f"- Protected: `{path}`" for path in matched)
        summary_lines.extend(f"- Protected field: `{field}`" for field in protected_fields)
        summary_lines.append("")
    return summary_lines


def _touches_workflows(changed: list[str]) -> bool:
    for path in changed:
        parts = PurePosixPath(path).parts
        if len(parts) >= 2 and parts[0] == ".github" and parts[1] in ("workflows", "actionlint.yaml"):
            return True
    return False


def run_plan(
    root: Path,
    *,
    event_name: str,
    base_sha: str,
    head: str = "HEAD",
    github_output: str | None = None,
) -> tuple[int, list[str], str]:
    """Compute fail-fast and diff-scoped CI outputs for GitHub Actions."""
    patterns, errors = load_protected_patterns(root)
    if errors:
        return 1, errors, ""

    normalized_base = base_sha.strip()
    changed: list[str] = []
    if event_name != "pull_request" or not normalized_base:
        outputs = {
            "base_sha": normalized_base,
            "diff_scoped": "false",
            "run_actionlint": "true",
        }
    else:
        changed = list_diff_paths(root, base=normalized_base, head=head, include_deleted=True)
        touches_protected = bool(match_protected_paths(changed, patterns))
        outputs = {
            "base_sha": normalized_base,
            "diff_scoped": "false" if touches_protected else "true",
            "run_actionlint": "true" if (touches_protected or _touches_workflows(changed)) else "false",
        }

    _write_github_outputs(github_output, outputs)
    _append_step_summary(
        [
            "## CI Change Scope",
            "",
            f"- Event: `{event_name or 'local'}`",
            f"- Changed files: `{len(changed)}`",
            *(f"- `{key}`: `{val}`" for key, val in outputs.items()),
            "",
        ]
    )
    rendered = "\n".join(f"{key}={val}" for key, val in outputs.items())
    return 0, [], rendered
