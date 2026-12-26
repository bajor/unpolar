"""Component SemVer derivation and changelog release-cut tooling (P16, section 11)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .changelog import (
    ALLOWED_SUBSECTIONS,
    CHANGELOG_FILENAME,
    RELEASED_HEADING_RE,
    UNRELEASED_HEADING,
    ChangelogEntry,
    ChangelogSection,
    ParsedChangelog,
    load_all_changelogs,
    parse_changelog,
)
from .ownership import ModuleEntry, load_module_registry

SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
BREAKING_PREFIXES: tuple[str, ...] = ("BREAKING:", "BREAKING CHANGE:")
RELEASE_ORDER: dict[str, int] = {"R1": 1, "R2": 2, "R3": 3, "R4": 4, "R5": 5}


@dataclass(frozen=True, order=True)
class SemVer:
    """Validated Semantic Versioning triple (MAJOR.MINOR.PATCH)."""

    major: int
    minor: int
    patch: int

    def __post_init__(self) -> None:
        for field_name, value in (
            ("major", self.major),
            ("minor", self.minor),
            ("patch", self.patch),
        ):
            if isinstance(value, bool) or value < 0:
                raise ValueError(f"SemVer {field_name} must be a non-negative integer, got {value!r}")

    def format(self) -> str:
        """Return canonical MAJOR.MINOR.PATCH text."""
        return f"{self.major}.{self.minor}.{self.patch}"

    @classmethod
    def parse(cls, raw: str) -> SemVer | None:
        """Parse a strict SemVer string without leading zeros or suffixes."""
        match = SEMVER_RE.match(raw.strip())
        if match is None:
            return None
        return cls(
            major=int(match.group(1)),
            minor=int(match.group(2)),
            patch=int(match.group(3)),
        )


INITIAL_COMPONENT_VERSION = SemVer(major=0, minor=0, patch=0)


@dataclass(frozen=True)
class ComponentCutRecord:
    """Result of cutting one component's Unreleased section into a SemVer release."""

    module_id: str
    rel_path: str
    previous_version: SemVer
    new_version: SemVer
    release_date: str
    entry_count: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize cut record for deterministic CLI JSON output."""
        return {
            "module_id": self.module_id,
            "path": self.rel_path,
            "previous_version": self.previous_version.format(),
            "new_version": self.new_version.format(),
            "release_date": self.release_date,
            "entry_count": self.entry_count,
        }


@dataclass(frozen=True)
class ReleaseCutResult:
    """Structured result of running tools/repo release-cut."""

    release_date: str
    dry_run: bool
    cuts: tuple[ComponentCutRecord, ...]
    skipped_modules: tuple[str, ...]
    errors: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize result for deterministic CLI JSON output."""
        return {
            "release_date": self.release_date,
            "dry_run": self.dry_run,
            "cuts": [record.to_dict() for record in self.cuts],
            "skipped_modules": list(self.skipped_modules),
        }


def is_module_in_target_release(module_release: str, target_release: str) -> bool:
    """Return True when module_release is admitted under target_release (REL-01)."""
    mod_rank = RELEASE_ORDER.get(module_release)
    target_rank = RELEASE_ORDER.get(target_release)
    if mod_rank is None or target_rank is None:
        return False
    return mod_rank <= target_rank


def is_valid_iso_date(raw: str) -> bool:
    """Return True when raw is a valid YYYY-MM-DD calendar date."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        return False
    try:
        datetime.strptime(raw, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def parse_released_section_version(section: ChangelogSection) -> SemVer | None:
    """Extract SemVer from a validated released H2 heading ('X.Y.Z - YYYY-MM-DD')."""
    match = RELEASED_HEADING_RE.match(section.heading)
    if match is None:
        return None
    return SemVer(
        major=int(match.group(1)),
        minor=int(match.group(2)),
        patch=int(match.group(3)),
    )


def validate_released_sections_order(parsed: ParsedChangelog) -> str | None:
    """Verify released sections are ordered in strictly descending SemVer order."""
    previous_ver: SemVer | None = None
    for section in parsed.released:
        ver = parse_released_section_version(section)
        if ver is None:
            return f"REL-01: {parsed.rel_path}: malformed released section heading '## {section.heading}'"
        if previous_ver is not None and ver >= previous_ver:
            return (
                f"REL-01: {parsed.rel_path}: released section '{ver.format()}' appears below "
                f"'{previous_ver.format()}' (released sections must be strictly descending SemVer)"
            )
        previous_ver = ver
    return None


def latest_released_version(parsed: ParsedChangelog) -> SemVer:
    """Return the latest released SemVer in parsed, or 0.0.0 if none exist yet."""
    if not parsed.released:
        return INITIAL_COMPONENT_VERSION
    version = parse_released_section_version(parsed.released[0])
    return version if version is not None else INITIAL_COMPONENT_VERSION


def _is_breaking_entry(entry: ChangelogEntry) -> bool:
    stripped = entry.summary.strip()
    return any(stripped.startswith(prefix) for prefix in BREAKING_PREFIXES)


def derive_next_component_version(
    previous: SemVer,
    entries: tuple[ChangelogEntry, ...],
    *,
    breaking: bool = False,
) -> SemVer:
    """Derive the next SemVer strictly from architecture section 11 rule 5.

    - No entries -> keep previous version unchanged.
    - Breaking contract change (explicit flag or BREAKING: summary prefix) -> bump MAJOR.
    - Any Added entry -> bump MINOR.
    - Changed/Fixed/Removed compatibility updates -> bump PATCH.
    """
    if not entries:
        return previous
    if breaking or any(_is_breaking_entry(entry) for entry in entries):
        return SemVer(major=previous.major + 1, minor=0, patch=0)
    if any(entry.subsection == "Added" for entry in entries):
        return SemVer(major=previous.major, minor=previous.minor + 1, patch=0)
    return SemVer(major=previous.major, minor=previous.minor, patch=previous.patch + 1)


def _format_released_section_lines(
    version: SemVer,
    release_date: str,
    entries: tuple[ChangelogEntry, ...],
) -> list[str]:
    grouped: dict[str, list[ChangelogEntry]] = {sub: [] for sub in ALLOWED_SUBSECTIONS}
    for entry in entries:
        grouped[entry.subsection].append(entry)

    lines = [f"## {version.format()} - {release_date}"]
    for subsection in ALLOWED_SUBSECTIONS:
        sub_entries = grouped[subsection]
        if not sub_entries:
            continue
        lines.extend(["", f"### {subsection}", ""])
        for entry in sub_entries:
            lines.append(f"- [{entry.entry_id}] ({entry.capability_id}) {entry.summary}")
    return lines


def _locate_h2_boundaries(lines: list[str]) -> tuple[int | None, int | None]:
    unreleased_idx: int | None = None
    first_released_idx: int | None = None
    for idx, line in enumerate(lines):
        if not line.startswith("## "):
            continue
        if unreleased_idx is None and line[3:].strip() == UNRELEASED_HEADING:
            unreleased_idx = idx
        elif unreleased_idx is not None:
            first_released_idx = idx
            break
    return unreleased_idx, first_released_idx


def render_cut_changelog(
    original_text: str,
    parsed: ParsedChangelog,
    new_version: SemVer,
    release_date: str,
) -> tuple[str | None, str | None]:
    """Move Unreleased entries into a new SemVer heading while keeping released sections intact."""
    raw_lines = original_text.splitlines()
    unreleased_idx, first_released_idx = _locate_h2_boundaries(raw_lines)
    if unreleased_idx is None:
        return None, f"REL-01: {parsed.rel_path}: missing '## {UNRELEASED_HEADING}' heading"

    preamble = list(raw_lines[:unreleased_idx])
    while preamble and not preamble[-1].strip():
        preamble.pop()

    out_lines: list[str] = []
    if preamble:
        out_lines.extend(preamble)
        out_lines.append("")
    out_lines.append(f"## {UNRELEASED_HEADING}")
    out_lines.append("")
    out_lines.extend(_format_released_section_lines(new_version, release_date, parsed.unreleased.entries))

    if first_released_idx is not None:
        out_lines.append("")
        out_lines.extend(raw_lines[first_released_idx:])

    rendered = "\n".join(out_lines) + "\n"
    reparsed, reparse_errors = parse_changelog(parsed.rel_path, parsed.module_id, rendered)
    if reparsed is None or reparse_errors:
        joined = "; ".join(reparse_errors)
        return None, f"REL-01: {parsed.rel_path}: rendered cut changelog failed validation ({joined})"
    return rendered, None


def _validate_cut_arguments(
    in_scope_by_id: dict[str, ModuleEntry],
    *,
    release_date: str,
    modules: tuple[str, ...],
    explicit_version: str | None,
    breaking_modules: tuple[str, ...],
) -> tuple[list[ModuleEntry], SemVer | None, list[str]]:
    errors: list[str] = []
    if not is_valid_iso_date(release_date):
        errors.append(f"REL-01: invalid --date '{release_date}' (expected valid YYYY-MM-DD)")

    for mod_id in (*modules, *breaking_modules):
        if mod_id not in in_scope_by_id:
            errors.append(f"REL-01: unknown, docs, or out-of-release module '{mod_id}'")

    parsed_explicit: SemVer | None = None
    if explicit_version is not None:
        if len(modules) != 1:
            errors.append("REL-01: --version requires exactly one --module")
        parsed_explicit = SemVer.parse(explicit_version)
        if parsed_explicit is None:
            errors.append(f"REL-01: invalid --version '{explicit_version}' (expected SemVer MAJOR.MINOR.PATCH)")

    selected_ids = sorted(set(modules)) if modules else sorted(in_scope_by_id)
    selected = [in_scope_by_id[mod_id] for mod_id in selected_ids if mod_id in in_scope_by_id]
    return selected, parsed_explicit, errors


def _validate_target_version(
    parsed: ParsedChangelog,
    *,
    explicit_version: SemVer | None,
    breaking: bool,
) -> tuple[SemVer | None, SemVer | None, str | None]:
    order_err = validate_released_sections_order(parsed)
    if order_err is not None:
        return None, None, order_err

    prev_ver = latest_released_version(parsed)
    derived_ver = derive_next_component_version(prev_ver, parsed.unreleased.entries, breaking=breaking)
    if explicit_version is not None and explicit_version != derived_ver:
        return (
            None,
            None,
            (
                f"REL-01: explicit version '{explicit_version.format()}' for module '{parsed.module_id}' "
                f"violates section 11 version rule (expected '{derived_ver.format()}')"
            ),
        )
    existing_versions = [ver for sec in parsed.released if (ver := parse_released_section_version(sec)) is not None]
    highest = max(existing_versions, default=INITIAL_COMPONENT_VERSION)
    if derived_ver <= highest:
        return (
            None,
            None,
            (
                f"REL-01: derived version '{derived_ver.format()}' for module '{parsed.module_id}' "
                f"is not strictly newer than highest released version '{highest.format()}'"
            ),
        )
    return prev_ver, derived_ver, None


def _plan_single_module_cut(
    root: Path,
    mod: ModuleEntry,
    parsed: ParsedChangelog,
    *,
    release_date: str,
    explicit_version: SemVer | None,
    breaking: bool,
) -> tuple[tuple[ComponentCutRecord, Path, str] | None, bool, list[str]]:
    rel_path = f"{mod.path}/{CHANGELOG_FILENAME}"
    target = root / rel_path
    if not parsed.unreleased.entries:
        if explicit_version is not None:
            msg = (
                f"REL-01: module '{mod.id}' has no Unreleased entries; cannot cut version '{explicit_version.format()}'"
            )
            return None, False, [msg]
        return None, True, []

    prev_ver, derived_ver, ver_err = _validate_target_version(
        parsed, explicit_version=explicit_version, breaking=breaking
    )
    if ver_err is not None or prev_ver is None or derived_ver is None:
        return None, False, [ver_err or f"REL-01: failed to derive version for '{mod.id}'"]

    original_text = target.read_text(encoding="utf-8")
    rendered, render_err = render_cut_changelog(original_text, parsed, derived_ver, release_date)
    if render_err is not None or rendered is None:
        return None, False, [render_err or f"REL-01: failed to render '{rel_path}'"]

    record = ComponentCutRecord(
        module_id=mod.id,
        rel_path=rel_path,
        previous_version=prev_ver,
        new_version=derived_ver,
        release_date=release_date,
        entry_count=len(parsed.unreleased.entries),
    )
    return (record, target, rendered), False, []


def run_release_cut(
    root: Path,
    *,
    release_date: str,
    modules: tuple[str, ...] = (),
    explicit_version: str | None = None,
    breaking_modules: tuple[str, ...] = (),
    dry_run: bool = False,
) -> ReleaseCutResult:
    """Cut Unreleased changelog entries into SemVer sections under section 11 rules."""
    registry, reg_errors = load_module_registry(root)
    if reg_errors or registry is None:
        return ReleaseCutResult(release_date, dry_run, (), (), tuple(reg_errors))

    in_scope = [
        mod
        for mod in registry.modules
        if mod.kind != "docs" and is_module_in_target_release(mod.release, registry.target_release)
    ]
    in_scope_by_id = {mod.id: mod for mod in in_scope}
    selected, parsed_explicit, arg_errors = _validate_cut_arguments(
        in_scope_by_id,
        release_date=release_date,
        modules=modules,
        explicit_version=explicit_version,
        breaking_modules=breaking_modules,
    )
    if arg_errors:
        return ReleaseCutResult(release_date, dry_run, (), (), tuple(arg_errors))

    parsed_by_id, load_errors = load_all_changelogs(root, in_scope)
    if load_errors:
        return ReleaseCutResult(release_date, dry_run, (), (), tuple(load_errors))

    breaking_set = frozenset(breaking_modules)
    planned_writes: list[tuple[ComponentCutRecord, Path, str]] = []
    skipped: list[str] = []
    errors: list[str] = []

    for mod in selected:
        planned, was_skipped, mod_errors = _plan_single_module_cut(
            root,
            mod,
            parsed_by_id[mod.id],
            release_date=release_date,
            explicit_version=parsed_explicit,
            breaking=mod.id in breaking_set,
        )
        errors.extend(mod_errors)
        if was_skipped:
            skipped.append(mod.id)
        elif planned is not None:
            planned_writes.append(planned)

    if errors:
        return ReleaseCutResult(release_date, dry_run, (), tuple(skipped), tuple(errors))

    if not dry_run:
        for _, target_path, rendered_text in planned_writes:
            target_path.write_text(rendered_text, encoding="utf-8")

    return ReleaseCutResult(
        release_date,
        dry_run,
        tuple(item[0] for item in planned_writes),
        tuple(skipped),
        (),
    )
