"""Component changelog validation and merge-base coverage gate (CHG-01, P07)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .git_ops import list_changed_files, list_diff_paths, run_git
from .ownership import (
    ModuleEntry,
    ModuleRegistry,
    OwnerKind,
    classify_path,
    load_module_registry,
)

CHANGELOG_FILENAME = "CHANGELOG.md"
UNRELEASED_HEADING = "Unreleased"
ALLOWED_SUBSECTIONS: tuple[str, ...] = ("Added", "Changed", "Fixed", "Removed")
ALLOWED_SUBSECTIONS_SET: frozenset[str] = frozenset(ALLOWED_SUBSECTIONS)

RELEASED_HEADING_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)\s+-\s+(\d{4}-\d{2}-\d{2})$"
)
ENTRY_LINE_RE = re.compile(
    r"^-\s+\[([a-z][a-z0-9-]*-\d{8}-\d{2,})\]\s+\(([A-Za-z0-9][A-Za-z0-9._-]*)\)\s+(.+)$"
)
ENTRY_SUFFIX_RE = re.compile(r"^(\d{8})-(\d{2,})$")
NO_BEHAVIOR_CHANGE_RE = re.compile(r"^No-Behavior-Change:\s*(.*)$", re.IGNORECASE)
DECLARATION_BODY_RE = re.compile(r"^([a-z][a-z0-9-]*)\s*:\s*(.+)$")
MIN_REASON_LENGTH = 3


@dataclass(frozen=True)
class ChangelogEntry:
    """Single validated entry inside a component CHANGELOG.md."""

    entry_id: str
    capability_id: str
    subsection: str
    summary: str
    line: int
    rel_path: str


@dataclass(frozen=True)
class ChangelogSection:
    """One H2 section (Unreleased or released SemVer) of a component CHANGELOG.md."""

    heading: str
    lines: tuple[str, ...]
    entries: tuple[ChangelogEntry, ...]


@dataclass(frozen=True)
class ParsedChangelog:
    """Validated structure of one component CHANGELOG.md."""

    rel_path: str
    module_id: str
    unreleased: ChangelogSection
    released: tuple[ChangelogSection, ...]

    @property
    def all_entries(self) -> tuple[ChangelogEntry, ...]:
        """Return every entry in Unreleased followed by released sections."""
        entries = list(self.unreleased.entries)
        for section in self.released:
            entries.extend(section.entries)
        return tuple(entries)

    @property
    def unreleased_ids(self) -> frozenset[str]:
        """Return entry IDs currently listed under Unreleased."""
        return frozenset(entry.entry_id for entry in self.unreleased.entries)


@dataclass(frozen=True)
class NoBehaviorChangeDeclaration:
    """Validated commit-trailer exemption for a changed module without behavior changes."""

    module_id: str
    reason: str
    commit_sha: str


@dataclass(frozen=True)
class ChangelogCheckResult:
    """Result of running CHG-01 check-changelog."""

    errors: list[str]
    declarations: list[NoBehaviorChangeDeclaration]
    stats: dict[str, int]


def _is_valid_calendar_date(raw: str, fmt: str) -> bool:
    try:
        datetime.strptime(raw, fmt)
    except ValueError:
        return False
    return True


def _trim_trailing_blank_lines(lines: tuple[str, ...]) -> tuple[str, ...]:
    end = len(lines)
    while end > 0 and not lines[end - 1].strip():
        end -= 1
    return lines[:end]


def _validate_entry_id(entry_id: str, module_id: str) -> str | None:
    prefix = f"{module_id}-"
    if not entry_id.startswith(prefix):
        return f"entry ID must start with '{prefix}'"
    match = ENTRY_SUFFIX_RE.match(entry_id[len(prefix) :])
    if match is None:
        return "entry ID must match '<module>-<YYYYMMDD>-<seq>'"
    date_part, seq_part = match.group(1), match.group(2)
    if not _is_valid_calendar_date(date_part, "%Y%m%d"):
        return f"invalid calendar date '{date_part}'"
    if int(seq_part) < 1:
        return "sequence number must be at least 01"
    return None


def _split_h2_sections(
    rel_path: str,
    lines: list[str],
) -> tuple[list[tuple[str, int, list[tuple[int, str]]]], list[str]]:
    """Split Markdown lines into (heading, heading_lineno, body_lines) blocks."""
    sections: list[tuple[str, int, list[tuple[int, str]]]] = []
    errors: list[str] = []

    for lineno, raw_line in enumerate(lines, start=1):
        if raw_line.startswith("## "):
            sections.append((raw_line[3:].strip(), lineno, []))
            continue
        if sections:
            sections[-1][2].append((lineno, raw_line))
        elif raw_line.strip().startswith(("### ", "- ")):
            errors.append(
                f"CHG-01: {rel_path}:{lineno}: content '{raw_line.strip()}' appears before '## {UNRELEASED_HEADING}'"
            )
    return sections, errors


def _parse_entry_line(
    rel_path: str,
    module_id: str,
    subsection: str,
    lineno: int,
    line: str,
) -> tuple[ChangelogEntry | None, str | None]:
    match = ENTRY_LINE_RE.match(line)
    if match is None:
        return None, (
            f"CHG-01: {rel_path}:{lineno}: malformed changelog entry '{line}' "
            f"(expected '- [<module>-<YYYYMMDD>-<seq>] (<capability-id>) <summary>')"
        )
    entry_id, capability_id, raw_summary = match.group(1), match.group(2), match.group(3)
    id_err = _validate_entry_id(entry_id, module_id)
    if id_err is not None:
        return None, f"CHG-01: {rel_path}:{lineno}: malformed entry ID '{entry_id}' ({id_err})"
    summary = raw_summary.strip()
    if not summary:
        return None, f"CHG-01: {rel_path}:{lineno}: malformed changelog entry with empty summary"
    return ChangelogEntry(entry_id, capability_id, subsection, summary, lineno, rel_path), None


def _parse_subsection_heading(
    rel_path: str,
    heading: str,
    lineno: int,
    raw_line: str,
    seen_subs: set[str],
) -> tuple[str | None, str | None]:
    sub = raw_line[4:].strip()
    if sub not in ALLOWED_SUBSECTIONS_SET:
        allowed = ", ".join(ALLOWED_SUBSECTIONS)
        return None, f"CHG-01: {rel_path}:{lineno}: unsupported subsection '### {sub}' (allowed: {allowed})"
    if sub in seen_subs:
        return None, f"CHG-01: {rel_path}:{lineno}: duplicate subsection '### {sub}' in '## {heading}'"
    seen_subs.add(sub)
    return sub, None


def _parse_body_line(
    rel_path: str,
    module_id: str,
    heading: str,
    lineno: int,
    raw_line: str,
    current_sub: str | None,
    seen_subs: set[str],
) -> tuple[str | None, ChangelogEntry | None, str | None]:
    if raw_line.startswith("### "):
        new_sub, sub_err = _parse_subsection_heading(rel_path, heading, lineno, raw_line, seen_subs)
        return new_sub, None, sub_err
    if current_sub is None:
        err = f"CHG-01: {rel_path}:{lineno}: malformed changelog line outside Added/Changed/Fixed/Removed subsection"
        return None, None, err
    entry, entry_err = _parse_entry_line(rel_path, module_id, current_sub, lineno, raw_line)
    return current_sub, entry, entry_err


def _parse_section_body(
    rel_path: str,
    module_id: str,
    heading: str,
    body_lines: list[tuple[int, str]],
) -> tuple[ChangelogSection, list[str]]:
    errors: list[str] = []
    entries: list[ChangelogEntry] = []
    seen_subs: set[str] = set()
    current_sub: str | None = None

    for lineno, raw_line in body_lines:
        if not raw_line.strip():
            continue
        current_sub, entry, err = _parse_body_line(
            rel_path, module_id, heading, lineno, raw_line, current_sub, seen_subs
        )
        if err is not None:
            errors.append(err)
        elif entry is not None:
            entries.append(entry)

    raw_tuple = _trim_trailing_blank_lines((f"## {heading}", *(line for _, line in body_lines)))
    return ChangelogSection(heading=heading, lines=raw_tuple, entries=tuple(entries)), errors


def _validate_released_heading(
    rel_path: str,
    heading: str,
    lineno: int,
    seen_versions: set[str],
) -> str | None:
    if heading == UNRELEASED_HEADING:
        return f"CHG-01: {rel_path}:{lineno}: duplicate '## {UNRELEASED_HEADING}' section"
    match = RELEASED_HEADING_RE.match(heading)
    if match is None:
        return (
            f"CHG-01: {rel_path}:{lineno}: malformed released section heading '## {heading}' "
            f"(expected '## <MAJOR>.<MINOR>.<PATCH> - <YYYY-MM-DD>')"
        )
    version = f"{match.group(1)}.{match.group(2)}.{match.group(3)}"
    date_part = match.group(4)
    if not _is_valid_calendar_date(date_part, "%Y-%m-%d"):
        return f"CHG-01: {rel_path}:{lineno}: invalid release date '{date_part}' in '## {heading}'"
    if version in seen_versions:
        return f"CHG-01: {rel_path}:{lineno}: duplicate released version '{version}'"
    seen_versions.add(version)
    return None


def _parse_released_sections(
    rel_path: str,
    module_id: str,
    raw_released: list[tuple[str, int, list[tuple[int, str]]]],
) -> tuple[tuple[ChangelogSection, ...], list[str]]:
    sections: list[ChangelogSection] = []
    errors: list[str] = []
    seen_versions: set[str] = set()
    for heading, lineno, body in raw_released:
        heading_err = _validate_released_heading(rel_path, heading, lineno, seen_versions)
        if heading_err is not None:
            errors.append(heading_err)
        section, sec_errs = _parse_section_body(rel_path, module_id, heading, body)
        errors.extend(sec_errs)
        sections.append(section)
    return tuple(sections), errors


def parse_changelog(
    rel_path: str,
    module_id: str,
    text: str,
) -> tuple[ParsedChangelog | None, list[str]]:
    """Parse and validate a component CHANGELOG.md according to architecture section 11."""
    raw_sections, errors = _split_h2_sections(rel_path, text.splitlines())
    if not raw_sections:
        return None, [*errors, f"CHG-01: {rel_path}: missing required '## {UNRELEASED_HEADING}' section"]

    first_heading, first_line, first_body = raw_sections[0]
    if first_heading != UNRELEASED_HEADING:
        errors.append(
            f"CHG-01: {rel_path}:{first_line}: first H2 section must be '## {UNRELEASED_HEADING}', "
            f"found '## {first_heading}'"
        )
        return None, errors

    unreleased_sec, unreleased_errs = _parse_section_body(rel_path, module_id, first_heading, first_body)
    released_secs, released_errs = _parse_released_sections(rel_path, module_id, raw_sections[1:])
    return (
        ParsedChangelog(rel_path, module_id, unreleased_sec, released_secs),
        [*errors, *unreleased_errs, *released_errs],
    )


def is_exempt_module_path(module: ModuleEntry, rel_path: str) -> bool:
    """Return True when changes to rel_path inside module need no changelog entry."""
    if module.kind == "docs":
        return True
    prefix = f"{module.path}/"
    if not rel_path.startswith(prefix):
        return False
    sub_rel = rel_path[len(prefix) :]
    if sub_rel.lower().endswith(".md"):
        return True
    return sub_rel in (".agents/skills", ".claude/skills") or sub_rel.startswith(
        (".agents/skills/", ".claude/skills/")
    )


def _read_git_blob_text(root: Path, ref: str, rel_path: str) -> str | None:
    proc = run_git(root, ["show", f"{ref}:{rel_path}"], check=False)
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


def _read_current_changelog(
    root: Path,
    rel_path: str,
    *,
    head: str,
    use_git_blob: bool,
) -> str | None:
    if use_git_blob:
        return _read_git_blob_text(root, head, rel_path)
    target = root / rel_path
    return target.read_text(encoding="utf-8", errors="replace") if target.is_file() else None


def resolve_merge_base(
    root: Path,
    *,
    base: str | None,
    head: str = "HEAD",
    gate_id: str = "CHG-01",
) -> tuple[str | None, str | None]:
    """Return (merge_base_sha, error). Fails closed when neither --base nor origin/main exists."""
    target_base = base
    if target_base is None:
        verify = run_git(root, ["rev-parse", "--verify", "origin/main"], check=False)
        if verify.returncode != 0:
            return None, (
                f"{gate_id}: cannot resolve merge base because 'origin/main' does not exist; "
                "fetch origin or pass --base <ref>"
            )
        target_base = "origin/main"
    proc = run_git(root, ["merge-base", target_base, head], check=False)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        return None, f"{gate_id}: failed to compute merge-base for '{target_base}' and '{head}': {err}"
    return proc.stdout.decode("utf-8").strip(), None


def _check_duplicate_entry_ids(parsed_changelogs: list[ParsedChangelog]) -> list[str]:
    errors: list[str] = []
    seen: dict[str, tuple[str, int]] = {}
    all_entries = [entry for parsed in parsed_changelogs for entry in parsed.all_entries]
    for entry in all_entries:
        first = seen.get(entry.entry_id)
        if first is not None:
            errors.append(
                f"CHG-01: {entry.rel_path}:{entry.line}: duplicate entry ID '{entry.entry_id}' "
                f"(first seen at {first[0]}:{first[1]})"
            )
        else:
            seen[entry.entry_id] = (entry.rel_path, entry.line)
    return errors


def _diff_released_section(
    rel_path: str,
    base_sec: ChangelogSection,
    current_by_heading: dict[str, ChangelogSection],
) -> str | None:
    current_sec = current_by_heading.get(base_sec.heading)
    if current_sec is None:
        return (
            f"CHG-01: {rel_path}: released section '## {base_sec.heading}' was removed "
            f"(released sections are immutable)"
        )
    if current_sec.lines != base_sec.lines:
        return (
            f"CHG-01: {rel_path}: released section '## {base_sec.heading}' was modified "
            f"(released sections are immutable)"
        )
    return None


def _check_released_sections_immutable(
    root: Path,
    merge_base: str,
    parsed: ParsedChangelog,
) -> list[str]:
    base_text = _read_git_blob_text(root, merge_base, parsed.rel_path)
    if base_text is None:
        return []
    base_parsed, base_errors = parse_changelog(parsed.rel_path, parsed.module_id, base_text)
    if base_parsed is None:
        return [
            (
                f"CHG-01: {parsed.rel_path}: base changelog at {merge_base[:12]} could not be parsed "
                f"({'; '.join(base_errors)})"
            )
        ]
    current_by_heading = {sec.heading: sec for sec in parsed.released}
    diffs = [_diff_released_section(parsed.rel_path, sec, current_by_heading) for sec in base_parsed.released]
    return [err for err in diffs if err is not None]


def _parse_declaration_line(
    sha: str,
    raw_line: str,
    non_docs_ids: frozenset[str],
) -> tuple[NoBehaviorChangeDeclaration | None, str | None]:
    stripped = raw_line.strip()
    trailer_match = NO_BEHAVIOR_CHANGE_RE.match(stripped)
    if trailer_match is None:
        return None, None
    body_match = DECLARATION_BODY_RE.match(trailer_match.group(1).strip())
    if body_match is None:
        return None, (
            f"CHG-01: commit {sha[:12]}: malformed No-Behavior-Change declaration '{stripped}' "
            f"(expected 'No-Behavior-Change: <module>: <reason>')"
        )
    mod_id, reason = body_match.group(1), body_match.group(2).strip()
    if mod_id not in non_docs_ids:
        return None, (
            f"CHG-01: commit {sha[:12]}: No-Behavior-Change references unknown or docs module '{mod_id}'"
        )
    if len(reason) < MIN_REASON_LENGTH:
        return None, (
            f"CHG-01: commit {sha[:12]}: No-Behavior-Change for '{mod_id}' requires a descriptive reason"
        )
    return NoBehaviorChangeDeclaration(mod_id, reason, sha), None


def _parse_commit_declarations(
    sha: str,
    body: str,
    non_docs_ids: frozenset[str],
) -> tuple[list[NoBehaviorChangeDeclaration], list[str]]:
    decls: list[NoBehaviorChangeDeclaration] = []
    errors: list[str] = []
    for line in body.splitlines():
        decl, err = _parse_declaration_line(sha, line, non_docs_ids)
        if err is not None:
            errors.append(err)
        elif decl is not None:
            decls.append(decl)
    return decls, errors


def _load_no_behavior_change_declarations(
    root: Path,
    merge_base: str,
    head: str,
    non_docs_ids: frozenset[str],
) -> tuple[dict[str, list[NoBehaviorChangeDeclaration]], list[str]]:
    proc = run_git(root, ["log", "--format=%H%x1f%B%x1e", f"{merge_base}..{head}"], check=False)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        return {}, [f"CHG-01: failed to read commit trailers for {merge_base[:12]}..{head}: {err}"]

    by_module: dict[str, list[NoBehaviorChangeDeclaration]] = {}
    errors: list[str] = []
    for record in proc.stdout.decode("utf-8", errors="replace").split("\x1e"):
        if "\x1f" not in record:
            continue
        sha, body = record.split("\x1f", 1)
        commit_decls, commit_errs = _parse_commit_declarations(sha.strip(), body, non_docs_ids)
        errors.extend(commit_errs)
        for decl in commit_decls:
            by_module.setdefault(decl.module_id, []).append(decl)
    return by_module, errors


def _collect_required_modules(
    changed_files: list[str],
    registry: ModuleRegistry,
    module_by_id: dict[str, ModuleEntry],
) -> tuple[set[str], list[str]]:
    required: set[str] = set()
    errors: list[str] = []
    for rel_path in changed_files:
        classification, err = classify_path(rel_path, registry)
        if err is not None or classification is None:
            errors.append(err or f"CHG-01: failed to classify changed path '{rel_path}'")
            continue
        if classification.owner_kind is OwnerKind.ROOT or classification.module_id is None:
            continue
        mod = module_by_id[classification.module_id]
        if not is_exempt_module_path(mod, rel_path):
            required.add(mod.id)
    return required, errors


def load_all_changelogs(
    root: Path,
    non_docs_modules: list[ModuleEntry],
    *,
    head: str = "HEAD",
    use_git_blob: bool = False,
) -> tuple[dict[str, ParsedChangelog], list[str]]:
    """Load and parse CHANGELOG.md for every non-docs module."""
    parsed_by_id: dict[str, ParsedChangelog] = {}
    errors: list[str] = []
    for mod in non_docs_modules:
        rel_path = f"{mod.path}/{CHANGELOG_FILENAME}"
        text = _read_current_changelog(root, rel_path, head=head, use_git_blob=use_git_blob)
        if text is None:
            errors.append(f"CHG-01: module '{mod.id}' is missing required changelog '{rel_path}'")
            continue
        parsed, parse_errors = parse_changelog(rel_path, mod.id, text)
        errors.extend(parse_errors)
        if parsed is not None:
            parsed_by_id[mod.id] = parsed
    errors.extend(_check_duplicate_entry_ids(list(parsed_by_id.values())))
    return parsed_by_id, errors


def _base_unreleased_ids(root: Path, merge_base: str, mod: ModuleEntry) -> frozenset[str]:
    rel_path = f"{mod.path}/{CHANGELOG_FILENAME}"
    base_text = _read_git_blob_text(root, merge_base, rel_path)
    if base_text is None:
        return frozenset()
    base_parsed, _ = parse_changelog(rel_path, mod.id, base_text)
    return base_parsed.unreleased_ids if base_parsed is not None else frozenset()


def collect_new_unreleased_entries(
    root: Path,
    merge_base: str,
    non_docs_modules: list[ModuleEntry],
    parsed_by_id: dict[str, ParsedChangelog],
) -> list[ChangelogEntry]:
    """Return every Unreleased changelog entry added relative to merge_base."""
    new_entries: list[ChangelogEntry] = []
    for mod in non_docs_modules:
        parsed = parsed_by_id.get(mod.id)
        if parsed is None:
            continue
        base_ids = _base_unreleased_ids(root, merge_base, mod)
        new_entries.extend(
            entry for entry in parsed.unreleased.entries if entry.entry_id not in base_ids
        )
    return new_entries


def _evaluate_single_module(
    root: Path,
    merge_base: str,
    mod: ModuleEntry,
    parsed: ParsedChangelog | None,
    mod_decls: list[NoBehaviorChangeDeclaration],
) -> tuple[str | None, list[NoBehaviorChangeDeclaration], int]:
    new_ids = (
        parsed.unreleased_ids - _base_unreleased_ids(root, merge_base, mod)
        if parsed is not None
        else frozenset()
    )
    if new_ids and mod_decls:
        err = (
            f"CHG-01: module '{mod.id}' has both new changelog entries and a No-Behavior-Change "
            f"declaration; record either a changelog entry or a declaration, not both"
        )
        return err, [], 0
    if new_ids:
        return None, [], len(new_ids)
    if mod_decls:
        return None, mod_decls, 0
    err = (
        f"CHG-01: module '{mod.id}' changed owned files without a new Unreleased entry in "
        f"'{mod.path}/{CHANGELOG_FILENAME}' or a 'No-Behavior-Change: {mod.id}: <reason>' commit trailer"
    )
    return err, [], 0


def _evaluate_changed_modules(
    root: Path,
    merge_base: str,
    required_modules: set[str],
    module_by_id: dict[str, ModuleEntry],
    parsed_by_id: dict[str, ParsedChangelog],
    decls_by_module: dict[str, list[NoBehaviorChangeDeclaration]],
) -> tuple[list[str], list[NoBehaviorChangeDeclaration], int]:
    errors: list[str] = []
    used_declarations: list[NoBehaviorChangeDeclaration] = []
    new_entries_count = 0

    for mod_id in sorted(required_modules):
        err, decls, added = _evaluate_single_module(
            root, merge_base, module_by_id[mod_id], parsed_by_id.get(mod_id), decls_by_module.get(mod_id, [])
        )
        if err is not None:
            errors.append(err)
        used_declarations.extend(decls)
        new_entries_count += added
    return errors, used_declarations, new_entries_count


def _empty_result(errors: list[str], *, changelogs: int = 0) -> ChangelogCheckResult:
    return ChangelogCheckResult(
        errors=errors,
        declarations=[],
        stats={"changelogs": changelogs, "changed_modules": 0, "new_entries": 0, "declarations": 0},
    )


def _check_diff_against_merge_base(
    root: Path,
    registry: ModuleRegistry,
    parsed_by_id: dict[str, ParsedChangelog],
    *,
    merge_base: str,
    base: str | None,
    head: str,
    existing_errors: list[str],
) -> ChangelogCheckResult:
    module_by_id = {mod.id: mod for mod in registry.modules}
    non_docs_ids = frozenset(mod.id for mod in registry.modules if mod.kind != "docs")
    immut_errs = [
        err for p in parsed_by_id.values() for err in _check_released_sections_immutable(root, merge_base, p)
    ]
    changed = (
        list_diff_paths(root, base=merge_base, head=head, include_deleted=True)
        if (base is not None or head != "HEAD")
        else list_changed_files(root, include_deleted=True)
    )
    req_mods, cls_errs = _collect_required_modules(changed, registry, module_by_id)
    decls, decl_errs = _load_no_behavior_change_declarations(root, merge_base, head, non_docs_ids)
    mod_errs, used_decls, new_entries = _evaluate_changed_modules(
        root, merge_base, req_mods, module_by_id, parsed_by_id, decls
    )
    stats = {
        "changelogs": len(parsed_by_id),
        "changed_modules": len(req_mods),
        "new_entries": new_entries,
        "declarations": len(used_decls),
    }
    return ChangelogCheckResult([*existing_errors, *immut_errs, *cls_errs, *decl_errs, *mod_errs], used_decls, stats)


def check_changelog(
    root: Path,
    *,
    base: str | None = None,
    head: str = "HEAD",
) -> ChangelogCheckResult:
    """Run CHG-01: verify all non-docs changelogs and require entries or declarations for changed modules."""
    registry, reg_errors = load_module_registry(root)
    if reg_errors or registry is None:
        return _empty_result(reg_errors)

    non_docs_modules = [mod for mod in registry.modules if mod.kind != "docs"]
    committed_mode = base is not None or head != "HEAD"
    parsed_by_id, errors = load_all_changelogs(
        root, non_docs_modules, head=head, use_git_blob=committed_mode
    )
    merge_base, mb_err = resolve_merge_base(root, base=base, head=head)
    if mb_err is not None or merge_base is None:
        return _empty_result(
            [*errors, mb_err or "CHG-01: failed to resolve merge base"],
            changelogs=len(parsed_by_id),
        )
    return _check_diff_against_merge_base(
        root, registry, parsed_by_id, merge_base=merge_base, base=base, head=head, existing_errors=errors
    )
