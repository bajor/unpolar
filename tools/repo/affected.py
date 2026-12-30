"""Authoritative affected-change selection, closure reasons, and CI output formatting (Task 009)."""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Any

from .git_ops import (
    list_changed_files_strict,
    match_glob,
    run_git,
)
from .ownership import (
    ModuleEntry,
    ModuleRegistry,
    OwnerKind,
    classify_path,
    load_module_registry,
    validate_module_dependencies,
)

ZERO_SHA = "0" * 40


class SelectionOrigin(Enum):
    """How a module entered the affected closure."""

    DIRECT = "direct"
    EXTRA_INPUT = "extra_input"
    TRANSITIVE = "transitive"
    ROOT_SET = "root_set"
    FULL_SCOPE = "full_scope"


class OutputFormat(Enum):
    """Supported output formats for tools/repo affected."""

    TEXT = "text"
    JSON = "json"
    GITHUB_OUTPUTS = "github-outputs"


@dataclass(frozen=True)
class FileAttribution:
    """Ownership and extra-input attribution for one changed path."""

    path: str
    owner_kind: OwnerKind
    module_id: str | None
    is_root_set: bool
    extra_input_modules: tuple[str, ...]


@dataclass(frozen=True)
class SelectedModule:
    """One module in the affected closure along with explanatory selection reasons."""

    module_id: str
    path: str
    kind: str
    languages: tuple[str, ...]
    device_perf: bool
    origin: SelectionOrigin
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class ModuleCheckTask:
    """One language-specific module check dispatched for an affected module."""

    module_id: str
    language: str
    command: str
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class AlwaysRunCheck:
    """One unconditional repository check emitted with its selection reason."""

    name: str
    command: str
    reason: str


ALWAYS_RUN_CHECKS: tuple[AlwaysRunCheck, ...] = (
    AlwaysRunCheck(
        name="check-fast-portable",
        command="make check-fast-portable",
        reason="always-run: unconditional portable repository gates (section 5.5 / 24.2)",
    ),
    AlwaysRunCheck(
        name="check-repo",
        command="make check-repo",
        reason="always-run: unconditional changelog, behavioral coverage, traceability, and test-inventory gates (CHG-01, BDD-01, TRACE-01, TINV-01; section 5.5 / 24.2)",
    ),
    AlwaysRunCheck(
        name="check-hygiene",
        command="make check-hygiene",
        reason="always-run: unconditional shared secrets and repo-hygiene checks (HYG-01; section 24.2)",
    ),
    AlwaysRunCheck(
        name="policy-gate",
        command="make policy-gate",
        reason="always-run: unconditional protected-path policy evaluation (POL-01; section 24.2)",
    ),
)


@dataclass(frozen=True)
class AffectedSelection:
    """Complete explained affected closure shared by make impact and CI."""

    changed_files: tuple[str, ...]
    attributions: tuple[FileAttribution, ...]
    root_set_files: tuple[str, ...]
    all_modules_selected: bool
    selected_modules: tuple[SelectedModule, ...]
    all_module_ids: tuple[str, ...]
    module_tasks: tuple[ModuleCheckTask, ...]
    always_run_checks: tuple[AlwaysRunCheck, ...]
    docs_only: bool
    product_closure_selected: bool
    perf_closure_selected: bool
    swift_checks_needed: bool
    base_ref: str | None = None
    head_ref: str = "HEAD"
    merge_base: str | None = None
    full_scope_reason: str | None = None

    @property
    def selected_module_ids(self) -> tuple[str, ...]:
        """Return sorted IDs of selected modules."""
        return tuple(mod.module_id for mod in self.selected_modules)

    def reasons_by_module(self) -> dict[str, list[str]]:
        """Return mapping of module ID -> list of explanatory reasons."""
        return {mod.module_id: list(mod.reasons) for mod in self.selected_modules}

    def to_dict(self) -> dict[str, Any]:
        """Serialize selection as deterministic JSON-ready dictionary."""
        return {
            "base_ref": self.base_ref,
            "head_ref": self.head_ref,
            "merge_base": self.merge_base,
            "full_scope_reason": self.full_scope_reason,
            "changed_files": list(self.changed_files),
            "attributions": [
                {
                    "path": item.path,
                    "owner_kind": item.owner_kind.value,
                    "module_id": item.module_id,
                    "is_root_set": item.is_root_set,
                    "extra_input_modules": list(item.extra_input_modules),
                }
                for item in self.attributions
            ],
            "root_set_files": list(self.root_set_files),
            "all_modules_selected": self.all_modules_selected,
            "docs_only": self.docs_only,
            "product_closure_selected": self.product_closure_selected,
            "perf_closure_selected": self.perf_closure_selected,
            "swift_checks_needed": self.swift_checks_needed,
            "selected_modules": [
                {
                    "id": mod.module_id,
                    "path": mod.path,
                    "kind": mod.kind,
                    "languages": list(mod.languages),
                    "device_perf": mod.device_perf,
                    "origin": mod.origin.value,
                    "reasons": list(mod.reasons),
                }
                for mod in self.selected_modules
            ],
            "module_tasks": [
                {
                    "module": task.module_id,
                    "language": task.language,
                    "command": task.command,
                    "reasons": list(task.reasons),
                }
                for task in self.module_tasks
            ],
            "always_run_checks": [
                {
                    "name": check.name,
                    "command": check.command,
                    "reason": check.reason,
                }
                for check in self.always_run_checks
            ],
        }

    def render_text(self) -> str:
        """Render human-readable output for make impact."""
        lines = [
            f"Changed files ({len(self.changed_files)}):",
            *(_format_attribution_line(attr) for attr in self.attributions),
        ]
        if not self.attributions:
            lines.append("  (none)")
        if self.root_set_files:
            lines.append(f"Root set triggers ({len(self.root_set_files)}):")
            lines.extend(f"  - {path}" for path in self.root_set_files)
        if self.full_scope_reason:
            lines.append(f"Full scope reason: {self.full_scope_reason}")
        lines.append(f"Affected modules ({len(self.selected_modules)}):")
        if not self.selected_modules:
            lines.append("  (none)")
        else:
            for mod in self.selected_modules:
                langs = ",".join(mod.languages) if mod.languages else "none"
                reason_text = "; ".join(mod.reasons)
                lines.append(f"  - {mod.module_id} [{mod.kind}; languages={langs}]: {reason_text}")
        lines.append(f"Module checks ({len(self.module_tasks)}):")
        if not self.module_tasks:
            lines.append("  (none)")
        else:
            for task in self.module_tasks:
                lines.append(f"  - {task.command} ({'; '.join(task.reasons)})")
        lines.append(f"Always-run checks ({len(self.always_run_checks)}):")
        for check in self.always_run_checks:
            lines.append(f"  - {check.command}: {check.reason}")
        lines.append(
            "Scope flags: "
            f"docs_only={'true' if self.docs_only else 'false'} "
            f"root_set_changed={'true' if self.root_set_files else 'false'} "
            f"product_closure={'true' if self.product_closure_selected else 'false'} "
            f"perf_closure={'true' if self.perf_closure_selected else 'false'} "
            f"swift_checks={'true' if self.swift_checks_needed else 'false'}"
        )
        return "\n".join(lines)


def _format_attribution_line(attr: FileAttribution) -> str:
    owner = f"module:{attr.module_id}" if attr.module_id else "root_set"
    flags: list[str] = []
    if attr.is_root_set and attr.module_id is not None:
        flags.append("root_set")
    if attr.extra_input_modules:
        flags.append("extra_inputs=" + ",".join(attr.extra_input_modules))
    suffix = f" ({'; '.join(flags)})" if flags else ""
    return f"  - {attr.path} -> {owner}{suffix}"


def _find_dependency_cycles(modules: tuple[ModuleEntry, ...]) -> list[str]:
    """Detect cycles in declared module depends_on edges using deterministic 3-color DFS."""
    deps_by_id = {mod.id: tuple(sorted(mod.depends_on)) for mod in modules}
    state: dict[str, int] = {}
    stack: list[str] = []
    errors: list[str] = []
    reported: set[tuple[str, ...]] = set()

    def _visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for dep in deps_by_id.get(node, ()):
            dep_state = state.get(dep, 0)
            if dep_state == 1 and dep in stack:
                cycle = (*stack[stack.index(dep) :], dep)
                key = tuple(sorted(cycle[:-1]))
                if key not in reported:
                    reported.add(key)
                    errors.append(f"AFFECTED-01: dependency cycle detected: {' -> '.join(cycle)}")
            elif dep_state == 0 and dep in deps_by_id:
                _visit(dep)
        stack.pop()
        state[node] = 2

    for mod_id in sorted(deps_by_id):
        if state.get(mod_id, 0) == 0:
            _visit(mod_id)
    return errors


def validate_dependency_graph(modules: tuple[ModuleEntry, ...]) -> list[str]:
    """Validate that all depends_on edges resolve to declared modules with no cycles."""
    dep_errors = validate_module_dependencies(modules)
    cycle_errors = _find_dependency_cycles(modules)
    return [*dep_errors, *cycle_errors]


def _attribute_changed_files(
    changed_files: list[str],
    registry: ModuleRegistry,
) -> tuple[list[FileAttribution], dict[str, list[str]], dict[str, list[str]], list[str], list[str]]:
    attributions: list[FileAttribution] = []
    direct_reasons: dict[str, list[str]] = {}
    extra_reasons: dict[str, list[str]] = {}
    root_set_files: list[str] = []
    errors: list[str] = []

    seen_norm: set[str] = set()
    for raw_path in sorted(set(changed_files)):
        classification, err = classify_path(raw_path, registry)
        if err is not None or classification is None:
            errors.append(err or f"OWN-01: {raw_path}: unowned file")
            continue
        norm = classification.path
        if norm in seen_norm:
            continue
        seen_norm.add(norm)
        matched_extras: list[str] = []
        for mod in registry.modules:
            matched_pats = [pat for pat in mod.extra_inputs if match_glob(norm, pat)]
            if matched_pats:
                matched_extras.append(mod.id)
                for pat in matched_pats:
                    extra_reasons.setdefault(mod.id, []).append(f"extra_input: {norm} (pattern: {pat})")
        attributions.append(
            FileAttribution(
                path=norm,
                owner_kind=classification.owner_kind,
                module_id=classification.module_id,
                is_root_set=classification.is_root_set,
                extra_input_modules=tuple(sorted(set(matched_extras))),
            )
        )
        if classification.is_root_set:
            root_set_files.append(norm)
        if classification.module_id is not None:
            direct_reasons.setdefault(classification.module_id, []).append(f"direct: {norm}")

    return attributions, direct_reasons, extra_reasons, sorted(set(root_set_files)), errors


def _build_reverse_dependency_map(modules: tuple[ModuleEntry, ...]) -> dict[str, tuple[str, ...]]:
    rev: dict[str, list[str]] = {mod.id: [] for mod in modules}
    for mod in modules:
        for dep in mod.depends_on:
            rev.setdefault(dep, []).append(mod.id)
    return {mod_id: tuple(sorted(set(dependents))) for mod_id, dependents in rev.items()}


def _expand_reverse_closure(
    direct_reasons: dict[str, list[str]],
    extra_reasons: dict[str, list[str]],
    modules: tuple[ModuleEntry, ...],
) -> tuple[dict[str, SelectionOrigin], dict[str, tuple[str, ...]]]:
    reverse_deps = _build_reverse_dependency_map(modules)
    origins: dict[str, SelectionOrigin] = {}
    reasons: dict[str, list[str]] = {}
    seed_trigger: dict[str, str] = {}

    for mod_id in sorted(set(direct_reasons) | set(extra_reasons)):
        if mod_id in direct_reasons:
            origins[mod_id] = SelectionOrigin.DIRECT
            reasons[mod_id] = list(direct_reasons[mod_id])
            if mod_id in extra_reasons:
                reasons[mod_id].extend(extra_reasons[mod_id])
            seed_trigger[mod_id] = direct_reasons[mod_id][0]
        else:
            origins[mod_id] = SelectionOrigin.EXTRA_INPUT
            reasons[mod_id] = list(extra_reasons[mod_id])
            seed_trigger[mod_id] = extra_reasons[mod_id][0]

    queue: deque[tuple[str, tuple[str, ...], str]] = deque(
        (mod_id, (mod_id,), seed_trigger[mod_id]) for mod_id in sorted(origins)
    )
    visited = set(origins)
    while queue:
        current, path_from_seed, trigger = queue.popleft()
        for dependent in reverse_deps.get(current, ()):
            if dependent in visited:
                continue
            visited.add(dependent)
            chain_to_seed = (dependent, *reversed(path_from_seed))
            origins[dependent] = SelectionOrigin.TRANSITIVE
            reasons[dependent] = [f"depends_on: {' -> '.join(chain_to_seed)} ({trigger})"]
            queue.append((dependent, (*path_from_seed, dependent), trigger))

    return origins, {mod_id: tuple(items) for mod_id, items in reasons.items()}


def _forward_dependency_closure(
    seed_ids: set[str],
    module_by_id: dict[str, ModuleEntry],
) -> frozenset[str]:
    closure = set(seed_ids)
    queue: deque[str] = deque(sorted(seed_ids))
    while queue:
        current = queue.popleft()
        mod = module_by_id.get(current)
        if mod is None:
            continue
        for dep in mod.depends_on:
            if dep not in closure:
                closure.add(dep)
                queue.append(dep)
    return frozenset(closure)


def _build_selected_modules(
    registry: ModuleRegistry,
    origins: dict[str, SelectionOrigin],
    reasons: dict[str, tuple[str, ...]],
) -> tuple[SelectedModule, ...]:
    module_by_id = {mod.id: mod for mod in registry.modules}
    return tuple(
        SelectedModule(
            module_id=mod_id,
            path=module_by_id[mod_id].path,
            kind=module_by_id[mod_id].kind,
            languages=module_by_id[mod_id].languages,
            device_perf=module_by_id[mod_id].device_perf,
            origin=origins[mod_id],
            reasons=reasons[mod_id],
        )
        for mod_id in sorted(origins)
    )


def _build_module_tasks(selected: tuple[SelectedModule, ...]) -> tuple[ModuleCheckTask, ...]:
    tasks: list[ModuleCheckTask] = []
    for mod in selected:
        for lang in mod.languages:
            tasks.append(
                ModuleCheckTask(
                    module_id=mod.module_id,
                    language=lang,
                    command=f"make module-check MODULE={mod.module_id} LANG={lang}",
                    reasons=mod.reasons,
                )
            )
    return tuple(tasks)


def _select_origins_and_reasons(
    registry: ModuleRegistry,
    direct_reasons: dict[str, list[str]],
    extra_reasons: dict[str, list[str]],
    root_set_files: list[str],
    full_scope_reason: str | None,
) -> tuple[dict[str, SelectionOrigin], dict[str, tuple[str, ...]], bool]:
    if full_scope_reason is not None:
        all_reasons = (
            tuple(f"root_set: {path}" for path in root_set_files)
            if root_set_files
            else (f"full_scope: {full_scope_reason}",)
        )
        return (
            {mod.id: SelectionOrigin.FULL_SCOPE for mod in registry.modules},
            {mod.id: all_reasons for mod in registry.modules},
            True,
        )
    if root_set_files:
        root_reasons = tuple(f"root_set: {path}" for path in root_set_files)
        return (
            {mod.id: SelectionOrigin.ROOT_SET for mod in registry.modules},
            {mod.id: root_reasons for mod in registry.modules},
            True,
        )
    origins, reasons = _expand_reverse_closure(direct_reasons, extra_reasons, registry.modules)
    return origins, reasons, False


def select_affected(
    changed_files: list[str],
    registry: ModuleRegistry,
    *,
    base_ref: str | None = None,
    head_ref: str = "HEAD",
    merge_base: str | None = None,
    full_scope_reason: str | None = None,
) -> tuple[AffectedSelection | None, list[str]]:
    """Compute the explained affected module closure for changed_files against registry."""
    graph_errors = validate_dependency_graph(registry.modules)
    if graph_errors:
        return None, graph_errors

    attributions, direct_reasons, extra_reasons, root_set_files, attr_errors = _attribute_changed_files(
        changed_files, registry
    )
    if attr_errors:
        return None, attr_errors

    origins, reasons, all_selected = _select_origins_and_reasons(
        registry, direct_reasons, extra_reasons, root_set_files, full_scope_reason
    )
    selected = _build_selected_modules(registry, origins, reasons)
    selected_ids = frozenset(mod.module_id for mod in selected)
    module_by_id = {mod.id: mod for mod in registry.modules}
    product_closure = _forward_dependency_closure(
        {mod.id for mod in registry.modules if mod.kind == "platform"}, module_by_id
    )
    perf_closure = _forward_dependency_closure({mod.id for mod in registry.modules if mod.device_perf}, module_by_id)
    docs_only = (
        bool(attributions) and not root_set_files and full_scope_reason is None and selected_ids == frozenset({"docs"})
    )
    return (
        AffectedSelection(
            changed_files=tuple(item.path for item in attributions),
            attributions=tuple(attributions),
            root_set_files=tuple(root_set_files),
            all_modules_selected=all_selected,
            selected_modules=selected,
            all_module_ids=tuple(sorted(module_by_id)),
            module_tasks=_build_module_tasks(selected),
            always_run_checks=ALWAYS_RUN_CHECKS,
            docs_only=docs_only,
            product_closure_selected=bool(selected_ids & product_closure),
            perf_closure_selected=bool(selected_ids & perf_closure),
            swift_checks_needed=any("swift" in mod.languages for mod in selected),
            base_ref=base_ref,
            head_ref=head_ref,
            merge_base=merge_base,
            full_scope_reason=full_scope_reason,
        ),
        [],
    )


def compute_affected_for_repo(
    root: Path,
    *,
    staged: bool = False,
    base: str | None = None,
    head: str = "HEAD",
    include_worktree: bool = True,
    changed_files: list[str] | None = None,
    registry_path: Path | None = None,
    full_scope_reason: str | None = None,
) -> tuple[AffectedSelection | None, list[str]]:
    """Load the module registry, collect changed files fail-closed, and compute affected closure."""
    registry, reg_errors = load_module_registry(root, staged=staged, registry_path=registry_path)
    if reg_errors or registry is None:
        return None, reg_errors

    merge_base: str | None = None
    if changed_files is not None:
        resolved_files = list(changed_files)
    elif full_scope_reason is not None and base is None and not staged:
        resolved_files = []
    else:
        resolved_files, merge_base, git_err = list_changed_files_strict(
            root,
            staged=staged,
            base=base,
            head=head,
            include_deleted=True,
            include_worktree=include_worktree,
        )
        if git_err is not None:
            return None, [git_err]

    return select_affected(
        resolved_files,
        registry,
        base_ref=base,
        head_ref=head,
        merge_base=merge_base,
        full_scope_reason=full_scope_reason,
    )


def module_output_key(module_id: str) -> str:
    """Return canonical GitHub Actions output flag name for a module ID."""
    return f"run_{module_id.replace('-', '_')}"


def touches_workflow_paths(changed_files: tuple[str, ...] | list[str]) -> bool:
    """Return True if any changed path edits GitHub Actions workflows or actionlint config."""
    for path in changed_files:
        parts = PurePosixPath(path).parts
        if len(parts) >= 2 and parts[0] == ".github" and parts[1] in ("workflows", "actionlint.yaml"):
            return True
    return False


def resolve_push_before_base(root: Path, before_sha: str) -> str | None:
    """Return validated before_sha commit ref when present and non-zero for a push event."""
    cleaned = before_sha.strip()
    if not cleaned or cleaned == ZERO_SHA:
        return None
    verify = run_git(root, ["cat-file", "-e", f"{cleaned}^{{commit}}"], check=False)
    return cleaned if verify.returncode == 0 else None


def format_github_outputs(
    selection: AffectedSelection,
    *,
    base_sha: str = "",
    diff_scoped: bool = False,
    run_actionlint: bool = False,
    docs_only_override: bool | None = None,
    device_lab_eligible: bool = False,
    device_lab_enabled: bool = False,
    run_device_lab: bool = False,
    run_perf_evidence: bool = False,
    bundled_models_lock_sha256: str = "none",
) -> dict[str, str]:
    """Build deterministic key=value outputs for GitHub Actions plan job consumption."""
    effective_docs_only = selection.docs_only if docs_only_override is None else docs_only_override
    selected_set = set(selection.selected_module_ids)
    outputs: dict[str, str] = {
        "base_sha": base_sha,
        "diff_scoped": "true" if diff_scoped else "false",
        "run_actionlint": "true" if run_actionlint else "false",
        "run_apple": "true" if (selection.product_closure_selected or selection.perf_closure_selected) else "false",
        "docs_only": "true" if effective_docs_only else "false",
        "root_set_changed": "true" if selection.root_set_files else "false",
        "run_swift_checks": "true" if selection.swift_checks_needed else "false",
        "run_product_closure": "true" if selection.product_closure_selected else "false",
        "run_perf_closure": "true" if selection.perf_closure_selected else "false",
        "run_behavioral_evidence": "true",
        "device_lab_eligible": "true" if device_lab_eligible else "false",
        "device_lab_enabled": "true" if device_lab_enabled else "false",
        "run_device_lab": "true" if run_device_lab else "false",
        "run_perf_evidence": "true" if run_perf_evidence else "false",
        "bundled_models_lock_sha256": bundled_models_lock_sha256,
        "affected_modules": json.dumps(list(selection.selected_module_ids), separators=(",", ":")),
        "affected_reasons": json.dumps(selection.reasons_by_module(), separators=(",", ":"), sort_keys=True),
    }
    for mod_id in selection.all_module_ids:
        outputs[module_output_key(mod_id)] = "true" if mod_id in selected_set else "false"
    return outputs


def configure_affected_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo affected`."""
    parser.add_argument(
        "--format",
        choices=[fmt.value for fmt in OutputFormat],
        default=OutputFormat.TEXT.value,
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--changed-files",
        action="store_true",
        help="Print only the resolved changed-file paths (aliased by `tools/repo changed-files`)",
    )
    parser.add_argument(
        "--changed-file",
        action="append",
        default=None,
        help="Explicit changed repo-relative path (repeatable; skips git diff)",
    )
    parser.add_argument("--staged", action="store_true", help="Inspect only staged git index changes")
    parser.add_argument("--base", default=None, help="Base git ref for merge-base diff")
    parser.add_argument("--head", default="HEAD", help="Head git ref (default: HEAD)")
    parser.add_argument(
        "--include-deleted",
        action="store_true",
        help="Include deleted paths (always active for affected selection; retained for CLI parity)",
    )
    parser.add_argument("--event", default="", help="Optional CI event name for --format github-outputs")
    parser.add_argument("--ref", default="", help="Optional CI ref name for --format github-outputs")
    parser.add_argument("--before", default="", help="Optional CI push before SHA")
    parser.add_argument("--github-output", default=None, help="Path to $GITHUB_OUTPUT file")
    parser.add_argument("--registry", type=Path, default=None, help="Override module registry path")
    parser.add_argument("-z", "--zero", action="store_true", help="NUL-terminate paths with --changed-files")


def configure_changed_files_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo changed-files` (alias for `affected --changed-files`)."""
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--base", default=None)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--include-deleted", action="store_true")
    parser.add_argument("-z", "--zero", action="store_true")


def emit_changed_files_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo affected --changed-files` and its `changed-files` alias."""
    paths, _, err = list_changed_files_strict(
        root,
        staged=args.staged,
        base=args.base,
        head=args.head,
        include_deleted=True,
        include_worktree=args.base is None,
    )
    if err is not None:
        print(err, file=sys.stderr)
        return 1
    if getattr(args, "zero", False):
        for rel_path in paths:
            sys.stdout.write(f"{rel_path}\x00")
    else:
        for rel_path in paths:
            print(rel_path)
    return 0


def run_affected_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo affected` across text, json, github-outputs, and --changed-files modes."""
    if args.changed_files:
        return emit_changed_files_cli(root, args)

    fmt = OutputFormat(args.format)
    if fmt is OutputFormat.GITHUB_OUTPUTS:
        from .policy import run_plan

        code, errors, output = run_plan(
            root,
            event_name=args.event,
            ref_name=args.ref,
            before_sha=args.before,
            base_sha=args.base or "",
            head=args.head,
            staged=args.staged,
            changed_files=args.changed_file,
            registry_path=args.registry,
            github_output=args.github_output,
        )
        if errors:
            for err in errors:
                print(err, file=sys.stderr)
            return 1
        if output:
            print(output)
        return code

    selection, errors = compute_affected_for_repo(
        root,
        staged=args.staged,
        base=args.base,
        head=args.head,
        include_worktree=args.base is None,
        changed_files=args.changed_file,
        registry_path=args.registry,
    )
    if errors or selection is None:
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    if fmt is OutputFormat.JSON:
        print(json.dumps(selection.to_dict(), indent=2))
    else:
        print(selection.render_text())
    return 0
