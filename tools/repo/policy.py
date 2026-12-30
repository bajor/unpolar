"""Protected-path gate (POL-01, PKG-01, SKL-02) and fail-fast CI scope planning."""

from __future__ import annotations

import hashlib
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .affected import (
    AffectedSelection,
    compute_affected_for_repo,
    format_github_outputs,
    resolve_push_before_base,
    touches_workflow_paths,
)
from .device_lab import (
    DEVICE_LAB_ENABLED,
    WorkflowSurface,
    evaluate_device_lab_eligibility,
)
from .git_ops import (
    list_diff_paths,
    list_index_files,
    match_glob,
    read_staged_blobs_batch,
    run_git,
)
from .ownership import (
    REGISTRY_FILENAME,
    diff_protected_registry_fields,
    load_module_registry,
)
from .release_scope import validate_env_release_scope
from .traceability import RemovedTest, diff_test_inventory

PROTECTED_PATHS_REL = Path("tools/repo/protected-paths.yaml")
PROTECTED_PATHS_KEY = "protected_paths"
VERIFICATION_SKILLS_KEY = "verification_skills"
SINGLE_SOURCE_SCAN_DIRS: tuple[str, ...] = (
    ".githooks",
    ".github/workflows",
    "tools/repo",
)
DUPLICATE_VERIFICATION_SKILLS_RE = re.compile(r"(?m)^\s*verification_skills\s*[:=]")


@dataclass(frozen=True)
class PolicyMatch:
    """One changed path and every authoritative policy pattern that matched it."""

    path: str
    patterns: tuple[str, ...]


@dataclass(frozen=True)
class PolicyConfig:
    """Validated protected-path, verification-skill, and registry-field policy."""

    protected_path_patterns: tuple[str, ...]
    verification_skill_patterns: tuple[str, ...]
    top_level_fields: tuple[str, ...]
    module_level_fields: tuple[str, ...]

    @property
    def all_protected_patterns(self) -> tuple[str, ...]:
        """Return deduplicated union of protected_paths and verification_skills."""
        return tuple(dict.fromkeys((*self.protected_path_patterns, *self.verification_skill_patterns)))


def _parse_policy_bytes(raw: bytes, rel_str: str) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        loaded: Any = yaml.safe_load(raw.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        return None, [f"POL-01: {rel_str} failed to parse ({exc})"]
    if not isinstance(loaded, dict):
        return None, [f"POL-01: {rel_str} must be a YAML mapping"]
    return loaded, []


def _policy_display_path(root: Path, policy_path: Path | None) -> str:
    if policy_path is None:
        return PROTECTED_PATHS_REL.as_posix()
    try:
        return policy_path.relative_to(root).as_posix()
    except ValueError:
        return policy_path.as_posix()


def _load_policy_doc(
    root: Path,
    *,
    staged: bool = False,
    policy_path: Path | None = None,
) -> tuple[dict[str, Any] | None, list[str]]:
    rel_str = _policy_display_path(root, policy_path)
    if staged and policy_path is None:
        blobs = read_staged_blobs_batch(root, [rel_str])
        raw = blobs.get(rel_str)
        if raw is None:
            return None, [f"POL-01: {rel_str} is missing from the git index"]
        return _parse_policy_bytes(raw, rel_str)
    config_path = policy_path if policy_path is not None else (root / PROTECTED_PATHS_REL)
    if not config_path.is_file():
        return None, [f"POL-01: {rel_str} is missing"]
    return _parse_policy_bytes(config_path.read_bytes(), rel_str)


def _parse_pattern_list(loaded: dict[str, Any], key: str, rel_str: str) -> tuple[tuple[str, ...], list[str]]:
    raw_patterns = loaded.get(key)
    if not isinstance(raw_patterns, list) or not raw_patterns:
        return (), [f"POL-01: {rel_str} must define non-empty {key}"]

    seen: set[str] = set()
    patterns: list[str] = []
    for item in raw_patterns:
        if not isinstance(item, str) or not item.strip():
            return (), [f"POL-01: {rel_str} contains invalid {key} entry"]
        pat = item.strip()
        if pat in seen:
            return (), [f"POL-01: {rel_str} contains duplicate {key} entry '{pat}'"]
        seen.add(pat)
        patterns.append(pat)
    return tuple(patterns), []


def _parse_registry_fields(
    loaded: dict[str, Any],
    rel_str: str,
) -> tuple[tuple[str, ...], tuple[str, ...], list[str]]:
    raw_fields = loaded.get("protected_registry_fields")
    if not isinstance(raw_fields, dict):
        return (), (), []
    top_raw = raw_fields.get("top_level", [])
    mod_raw = raw_fields.get("module_level", [])
    if not isinstance(top_raw, list) or not all(isinstance(v, str) and v.strip() for v in top_raw):
        return (), (), [f"POL-01: {rel_str} has invalid top_level fields"]
    if not isinstance(mod_raw, list) or not all(isinstance(v, str) and v.strip() for v in mod_raw):
        return (), (), [f"POL-01: {rel_str} has invalid module_level fields"]
    return (
        tuple(v.strip() for v in top_raw),
        tuple(v.strip() for v in mod_raw),
        [],
    )


def load_policy_config(
    root: Path,
    *,
    staged: bool = False,
    policy_path: Path | None = None,
) -> tuple[PolicyConfig | None, list[str]]:
    """Load and validate tools/repo/protected-paths.yaml as a typed PolicyConfig."""
    rel_str = _policy_display_path(root, policy_path)
    loaded, errors = _load_policy_doc(root, staged=staged, policy_path=policy_path)
    if errors or loaded is None:
        return None, errors
    path_pats, path_errs = _parse_pattern_list(loaded, PROTECTED_PATHS_KEY, rel_str)
    skill_pats, skill_errs = _parse_pattern_list(loaded, VERIFICATION_SKILLS_KEY, rel_str)
    top_fields, mod_fields, field_errs = _parse_registry_fields(loaded, rel_str)
    all_errors = [*path_errs, *skill_errs, *field_errs]
    if all_errors:
        return None, all_errors
    return (
        PolicyConfig(
            protected_path_patterns=path_pats,
            verification_skill_patterns=skill_pats,
            top_level_fields=top_fields,
            module_level_fields=mod_fields,
        ),
        [],
    )


def load_protected_patterns(root: Path) -> tuple[list[str], list[str]]:
    """Load all authoritative protected patterns (protected_paths + verification_skills)."""
    config, errors = load_policy_config(root)
    if errors or config is None:
        return [], errors
    return list(config.all_protected_patterns), []


def load_verification_skill_patterns(
    root: Path,
    *,
    staged: bool = False,
) -> tuple[list[str], list[str]]:
    """Load authoritative verification_skills patterns from tools/repo/protected-paths.yaml."""
    config, errors = load_policy_config(root, staged=staged)
    if errors or config is None:
        return [], errors
    return list(config.verification_skill_patterns), []


def load_protected_registry_fields(
    root: Path,
) -> tuple[tuple[str, ...], tuple[str, ...], list[str]]:
    """Load protected module registry field names from the authoritative policy file."""
    config, errors = load_policy_config(root)
    if errors or config is None:
        return (), (), errors
    return config.top_level_fields, config.module_level_fields, []


def _read_git_blob(root: Path, ref: str, rel_path: str) -> bytes | None:
    proc = run_git(root, ["show", f"{ref}:{rel_path}"], check=False)
    return proc.stdout if proc.returncode == 0 else None


def _load_base_policy_config(root: Path, base: str) -> PolicyConfig | None:
    """Read tools/repo/protected-paths.yaml from base ref so a PR cannot unprotect its own edits."""
    rel_str = PROTECTED_PATHS_REL.as_posix()
    raw = _read_git_blob(root, base, rel_str)
    if raw is None:
        return None
    loaded, errors = _parse_policy_bytes(raw, rel_str)
    if errors or loaded is None:
        return None
    path_pats, path_errs = _parse_pattern_list(loaded, PROTECTED_PATHS_KEY, rel_str)
    skill_pats, skill_errs = _parse_pattern_list(loaded, VERIFICATION_SKILLS_KEY, rel_str)
    top_fields, mod_fields, field_errs = _parse_registry_fields(loaded, rel_str)
    if path_errs and skill_errs:
        return None
    return PolicyConfig(
        protected_path_patterns=() if path_errs else path_pats,
        verification_skill_patterns=() if skill_errs else skill_pats,
        top_level_fields=() if field_errs else top_fields,
        module_level_fields=() if field_errs else mod_fields,
    )


def _merge_policy_configs(head_cfg: PolicyConfig, base_cfg: PolicyConfig | None) -> PolicyConfig:
    """Union head and base policy rules so dropping patterns in HEAD cannot bypass protection."""
    if base_cfg is None:
        return head_cfg
    return PolicyConfig(
        protected_path_patterns=tuple(
            dict.fromkeys((*head_cfg.protected_path_patterns, *base_cfg.protected_path_patterns))
        ),
        verification_skill_patterns=tuple(
            dict.fromkeys((*head_cfg.verification_skill_patterns, *base_cfg.verification_skill_patterns))
        ),
        top_level_fields=tuple(dict.fromkeys((*head_cfg.top_level_fields, *base_cfg.top_level_fields))),
        module_level_fields=tuple(dict.fromkeys((*head_cfg.module_level_fields, *base_cfg.module_level_fields))),
    )


def match_protected_path_patterns(
    changed_paths: Sequence[str],
    patterns: Sequence[str],
) -> list[PolicyMatch]:
    """Return sorted PolicyMatch entries pairing each protected path with its matching patterns."""
    deduped_patterns = tuple(dict.fromkeys(patterns))
    matches: list[PolicyMatch] = []
    for path in sorted(set(changed_paths)):
        hit = tuple(pat for pat in deduped_patterns if match_glob(path, pat))
        if hit:
            matches.append(PolicyMatch(path=path, patterns=hit))
    return matches


def match_protected_paths(changed_paths: list[str], patterns: list[str]) -> list[str]:
    """Return sorted changed paths matching any protected-path pattern."""
    return [item.path for item in match_protected_path_patterns(changed_paths, patterns)]


def _is_single_source_scan_target(rel_path: str) -> bool:
    if rel_path == PROTECTED_PATHS_REL.as_posix():
        return False
    parts = PurePosixPath(rel_path).parts
    if "tests" in parts or "__pycache__" in parts:
        return False
    return any(rel_path.startswith(f"{prefix}/") for prefix in SINGLE_SOURCE_SCAN_DIRS)


def _iter_worktree_scan_paths(root: Path) -> list[tuple[str, Path]]:
    found: list[tuple[str, Path]] = []
    for directory in SINGLE_SOURCE_SCAN_DIRS:
        base_dir = root / directory
        if not base_dir.is_dir():
            continue
        for path in sorted(base_dir.rglob("*")):
            rel = path.relative_to(root).as_posix()
            if path.is_file() and _is_single_source_scan_target(rel):
                found.append((rel, path))
    return found


def _load_scan_texts(root: Path, *, staged: bool) -> dict[str, str]:
    if staged:
        targets = sorted(p for p in list_index_files(root) if _is_single_source_scan_target(p))
        blobs = read_staged_blobs_batch(root, targets)
        return {rel: raw.decode("utf-8", errors="replace") for rel, raw in blobs.items()}
    return {rel: path.read_text(encoding="utf-8", errors="replace") for rel, path in _iter_worktree_scan_paths(root)}


def _find_duplicate_skill_refs(
    rel_path: str,
    text: str,
    pattern_regexes: dict[str, re.Pattern[str]],
) -> list[str]:
    findings: list[str] = []
    if DUPLICATE_VERIFICATION_SKILLS_RE.search(text):
        findings.append(
            f"GEN-01: duplicate {VERIFICATION_SKILLS_KEY} definition in {rel_path}; "
            f"keep the sole list in {PROTECTED_PATHS_REL.as_posix()}"
        )
    findings.extend(
        f"GEN-01: verification skill pattern '{pat}' duplicated in {rel_path}; "
        f"read {PROTECTED_PATHS_REL.as_posix()} instead"
        for pat, regex in pattern_regexes.items()
        if regex.search(text)
    )
    return findings


def check_verification_skills_single_source(root: Path, *, staged: bool = False) -> list[str]:
    """Verify GEN-01: verification_skills lives only in tools/repo/protected-paths.yaml."""
    skill_patterns, errors = load_verification_skill_patterns(root, staged=staged)
    if errors:
        return errors
    pattern_regexes = {
        pat: re.compile(rf"(?<![A-Za-z0-9_.-]){re.escape(pat)}(?![A-Za-z0-9_./-])") for pat in skill_patterns
    }
    findings: list[str] = []
    for rel_path, text in sorted(_load_scan_texts(root, staged=staged).items()):
        findings.extend(_find_duplicate_skill_refs(rel_path, text, pattern_regexes))
    return findings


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
    changed: list[str],
    config: PolicyConfig,
) -> list[str]:
    if REGISTRY_FILENAME not in changed:
        return []
    return diff_protected_registry_fields(
        _read_git_blob(root, base, REGISTRY_FILENAME),
        _read_git_blob(root, head, REGISTRY_FILENAME),
        top_level_fields=config.top_level_fields,
        module_level_fields=config.module_level_fields,
    )


def run_policy_gate(
    root: Path,
    *,
    base: str,
    head: str = "HEAD",
    github_output: str | None = None,
    policy_path: Path | None = None,
) -> tuple[int, list[str], str]:
    """Evaluate POL-01/PKG-01/SKL-02 protected paths for base..head and write CI outputs."""
    config, errors = load_policy_config(root, policy_path=policy_path)
    if errors or config is None:
        return 1, errors, ""

    effective = (
        config if policy_path is not None else _merge_policy_configs(config, _load_base_policy_config(root, base))
    )
    changed = list_diff_paths(root, base=base, head=head, include_deleted=True)
    protected_matches = match_protected_path_patterns(changed, effective.all_protected_patterns)
    matched_skills = match_protected_paths(changed, list(effective.verification_skill_patterns))
    protected_fields = _changed_registry_fields(root, base, head, changed, effective)
    removed_tests, tinv_errors = diff_test_inventory(root, base=base, head=head, use_worktree=False)
    if tinv_errors:
        return 1, tinv_errors, ""

    needs_approval = "true" if (protected_matches or protected_fields or removed_tests) else "false"
    _write_github_outputs(github_output, {"needs_maintainer_approval": needs_approval})
    _append_step_summary(
        _format_policy_summary(
            base=base,
            head=head,
            changed_count=len(changed),
            protected_matches=protected_matches,
            matched_skills=matched_skills,
            protected_fields=protected_fields,
            removed_tests=removed_tests,
            needs_approval=needs_approval,
        )
    )
    lines = [
        f"needs_maintainer_approval={needs_approval}",
        *(f"protected={item.path}" for item in protected_matches),
        *(f"protected_match={item.path} pattern={pat}" for item in protected_matches for pat in item.patterns),
        *(f"verification_skill={path}" for path in matched_skills),
        *(f"protected_field={field}" for field in protected_fields),
        *(f"removed_test={item.test_id} file={item.file_path}" for item in removed_tests),
    ]
    return 0, [], "\n".join(lines)


def _format_policy_summary(
    *,
    base: str,
    head: str,
    changed_count: int,
    protected_matches: list[PolicyMatch],
    matched_skills: list[str],
    protected_fields: list[str],
    removed_tests: tuple[RemovedTest, ...],
    needs_approval: str,
) -> list[str]:
    summary_lines = [
        "## Policy Gate (POL-01 / PKG-01 / SKL-02 / TINV-01)",
        "",
        f"- Base: `{base}`",
        f"- Head: `{head}`",
        f"- Changed files: `{changed_count}`",
        f"- Protected matches: `{len(protected_matches)}`",
        f"- Verification skill matches (SKL-02): `{len(matched_skills)}`",
        f"- Removed tests (TINV-01): `{len(removed_tests)}`",
        f"- `needs_maintainer_approval`: `{needs_approval}`",
        "",
    ]
    if protected_matches or protected_fields or removed_tests:
        summary_lines.extend(
            f"- Protected: `{item.path}` (pattern: {', '.join(f'`{pat}`' for pat in item.patterns)})"
            for item in protected_matches
        )
        summary_lines.extend(f"- Verification skill (SKL-02): `{path}`" for path in matched_skills)
        summary_lines.extend(f"- Protected field: `{field}`" for field in protected_fields)
        summary_lines.extend(
            f"- Removed test (TINV-01): `{item.test_id}` (`{item.file_path}:{item.line}`)" for item in removed_tests
        )
        summary_lines.append("")
    return summary_lines


def _resolve_pr_selection(
    root: Path,
    *,
    base: str,
    head: str,
    changed_files: list[str] | None,
    registry_path: Path | None,
    patterns: list[str],
) -> tuple[AffectedSelection | None, bool, bool, bool, list[str]]:
    selection, errs = compute_affected_for_repo(
        root,
        base=base,
        head=head,
        include_worktree=False,
        changed_files=changed_files,
        registry_path=registry_path,
    )
    if errs or selection is None:
        return None, False, False, False, errs
    base_cfg = _load_base_policy_config(root, base)
    base_patterns = base_cfg.all_protected_patterns if base_cfg is not None else ()
    effective_patterns = list(dict.fromkeys((*patterns, *base_patterns)))
    touches_protected = bool(match_protected_paths(list(selection.changed_files), effective_patterns))
    diff_scoped = (not touches_protected) and (not selection.root_set_files)
    run_actionlint = (
        touches_protected or bool(selection.root_set_files) or touches_workflow_paths(selection.changed_files)
    )
    return selection, touches_protected, diff_scoped, run_actionlint, []


def _resolve_push_selection(
    root: Path,
    *,
    ref_name: str,
    before_sha: str,
    head: str,
    changed_files: list[str] | None,
    registry_path: Path | None,
    patterns: list[str],
) -> tuple[AffectedSelection | None, bool, bool, bool, list[str]]:
    push_base = resolve_push_before_base(root, before_sha)
    if push_base is None:
        full_sel, full_errs = compute_affected_for_repo(
            root,
            changed_files=changed_files,
            registry_path=registry_path,
            full_scope_reason=f"event=push ref={ref_name or 'main'}",
        )
        return full_sel, False, False, True, full_errs
    diff_sel, errs = compute_affected_for_repo(
        root,
        base=push_base,
        head=head,
        include_worktree=False,
        changed_files=changed_files,
        registry_path=registry_path,
    )
    if errs or diff_sel is None:
        return None, False, False, False, errs
    touches_protected = bool(match_protected_paths(list(diff_sel.changed_files), patterns))
    if diff_sel.docs_only and not touches_protected:
        return diff_sel, False, False, True, []
    full_sel, full_errs = compute_affected_for_repo(
        root,
        changed_files=list(diff_sel.changed_files),
        registry_path=registry_path,
        full_scope_reason=f"event=push ref={ref_name or 'main'}",
    )
    return full_sel, touches_protected, False, True, full_errs


def _resolve_plan_selection(
    root: Path,
    *,
    event_name: str,
    ref_name: str,
    normalized_base: str,
    before_sha: str,
    head: str,
    staged: bool,
    changed_files: list[str] | None,
    registry_path: Path | None,
    patterns: list[str],
) -> tuple[AffectedSelection | None, bool, bool, bool, list[str]]:
    """Compute (selection, touches_protected, diff_scoped, run_actionlint, errors) via affected."""
    if event_name == "pull_request" and normalized_base:
        return _resolve_pr_selection(
            root,
            base=normalized_base,
            head=head,
            changed_files=changed_files,
            registry_path=registry_path,
            patterns=patterns,
        )
    if event_name == "push":
        return _resolve_push_selection(
            root,
            ref_name=ref_name,
            before_sha=before_sha,
            head=head,
            changed_files=changed_files,
            registry_path=registry_path,
            patterns=patterns,
        )
    if event_name in ("workflow_dispatch", "schedule"):
        full_sel, full_errs = compute_affected_for_repo(
            root,
            changed_files=changed_files,
            registry_path=registry_path,
            full_scope_reason=f"event={event_name} ref={ref_name or head}",
        )
        return full_sel, False, False, True, full_errs

    selection, errs = compute_affected_for_repo(
        root,
        staged=staged,
        base=normalized_base or None,
        head=head,
        include_worktree=not bool(normalized_base),
        changed_files=changed_files,
        registry_path=registry_path,
    )
    if errs or selection is None:
        return None, False, False, False, errs
    touches_protected = bool(match_protected_paths(list(selection.changed_files), patterns))
    diff_scoped = bool(normalized_base) and (not touches_protected) and (not selection.root_set_files)
    run_actionlint = (
        touches_protected or bool(selection.root_set_files) or touches_workflow_paths(selection.changed_files)
    )
    return selection, touches_protected, diff_scoped, run_actionlint, []


def _compute_plan_outputs(
    root: Path,
    *,
    event_name: str,
    ref_name: str,
    normalized_base: str,
    before_sha: str,
    head: str,
    patterns: list[str],
    staged: bool = False,
    changed_files: list[str] | None = None,
    registry_path: Path | None = None,
    device_lab_enabled: bool = DEVICE_LAB_ENABLED,
) -> tuple[list[str], dict[str, str], list[str]]:
    selection, touches_protected, diff_scoped, run_actionlint, errs = _resolve_plan_selection(
        root,
        event_name=event_name,
        ref_name=ref_name,
        normalized_base=normalized_base,
        before_sha=before_sha,
        head=head,
        staged=staged,
        changed_files=changed_files,
        registry_path=registry_path,
        patterns=patterns,
    )
    if errs or selection is None:
        return [], {}, errs

    docs_only = (not touches_protected) and selection.docs_only if event_name else selection.docs_only
    eligibility = evaluate_device_lab_eligibility(
        surface=WorkflowSurface.CI,
        event_name=event_name,
        ref_name=ref_name,
        docs_only=docs_only,
        enabled=device_lab_enabled,
    )
    from .bundled_models import BUNDLED_MODELS_LOCK_REL
    from .r1_performance import is_perf_gated_change

    lock_file = root / BUNDLED_MODELS_LOCK_REL
    bundled_lock_sha = hashlib.sha256(lock_file.read_bytes()).hexdigest()[:16] if lock_file.is_file() else "none"
    run_perf_evidence = eligibility.eligible and (
        event_name == "workflow_dispatch"
        or not selection.changed_files
        or is_perf_gated_change(root, ref_name=ref_name, changed_files=selection.changed_files)
    )
    outputs = format_github_outputs(
        selection,
        base_sha=normalized_base,
        diff_scoped=diff_scoped,
        run_actionlint=run_actionlint,
        docs_only_override=docs_only,
        device_lab_eligible=eligibility.eligible,
        device_lab_enabled=eligibility.enabled,
        run_device_lab=eligibility.run_device_lab,
        run_perf_evidence=run_perf_evidence,
        bundled_models_lock_sha256=bundled_lock_sha,
    )
    return list(selection.changed_files), outputs, []


def run_plan(
    root: Path,
    *,
    event_name: str,
    base_sha: str,
    ref_name: str = "",
    before_sha: str = "",
    head: str = "HEAD",
    staged: bool = False,
    changed_files: list[str] | None = None,
    registry_path: Path | None = None,
    github_output: str | None = None,
    device_lab_enabled: bool = DEVICE_LAB_ENABLED,
) -> tuple[int, list[str], str]:
    """Compute fail-fast and affected-closure CI outputs for GitHub Actions."""
    registry, reg_errs = load_module_registry(root, staged=staged, registry_path=registry_path)
    if reg_errs or registry is None:
        return 1, reg_errs, ""
    env_errs = validate_env_release_scope(registry)
    if env_errs:
        return 1, env_errs, ""
    if event_name or (root / PROTECTED_PATHS_REL).is_file():
        patterns, errors = load_protected_patterns(root)
        if errors:
            return 1, errors, ""
    else:
        patterns = []
    changed, outputs, plan_errs = _compute_plan_outputs(
        root,
        event_name=event_name,
        ref_name=ref_name,
        normalized_base=base_sha.strip(),
        before_sha=before_sha.strip(),
        head=head,
        patterns=patterns,
        staged=staged,
        changed_files=changed_files,
        registry_path=registry_path,
        device_lab_enabled=device_lab_enabled,
    )
    if plan_errs:
        return 1, plan_errs, ""
    _write_github_outputs(github_output, outputs)
    _append_step_summary(
        [
            "## CI Change Scope",
            "",
            f"- Event: `{event_name or 'local'}`",
            f"- Ref: `{ref_name or 'local'}`",
            f"- Changed files: `{len(changed)}`",
            *(f"- `{key}`: `{val}`" for key, val in outputs.items()),
            "",
        ]
    )
    return 0, [], "\n".join(f"{key}={val}" for key, val in outputs.items())
