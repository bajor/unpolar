"""Deterministic R1 release manifest assembly and release notes rendering (P16, section 24.1)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .changelog import ALLOWED_SUBSECTIONS, ParsedChangelog, load_all_changelogs
from .git_ops import run_git
from .ownership import (
    VALID_RELEASES,
    VALID_TIERS,
    ModuleEntry,
    ModuleRegistry,
    load_module_registry,
)
from .release_cut import (
    INITIAL_COMPONENT_VERSION,
    SemVer,
    derive_next_component_version,
    is_module_in_target_release,
    latest_released_version,
    parse_released_section_version,
    validate_released_sections_order,
)
from .release_models import (
    HEX_40_RE,
    HEX_64_RE,
    MANIFEST_SCHEMA_VERSION,
    AppReleaseMetadata,
    ComponentReleaseRecord,
    DecisionKitPin,
    ReleaseEntryRecord,
    ReleaseManifest,
    ReleaseTarget,
    SitesPin,
    parse_app_metadata,
    parse_artifacts_list,
    parse_decision_kit_pin,
    parse_manifest_component,
    parse_sites_pin,
    require_hex,
    require_non_empty_str,
)

DEFAULT_INPUT_REL = Path("build/release/release-inputs.json")


def _load_input_document(input_path: Path) -> tuple[dict[str, Any] | None, list[str]]:
    if not input_path.is_file():
        return None, [f"REL-01: release input file '{input_path}' does not exist"]
    try:
        loaded: Any = json.loads(input_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"REL-01: failed to parse release input '{input_path}' ({exc})"]
    if not isinstance(loaded, dict):
        return None, [f"REL-01: release input '{input_path}' root must be a JSON object"]
    return loaded, []


def _parse_manifest_pins(
    pins_raw: Any,
) -> tuple[DecisionKitPin | None, SitesPin | None, list[str]]:
    pins = pins_raw if isinstance(pins_raw, dict) else {}
    dk_raw, sites_raw = pins.get("decision_kit"), pins.get("sites")
    dk_pin, dk_errs = parse_decision_kit_pin(dk_raw, previous_tag=None)
    sites_pin, sites_errs = parse_sites_pin(sites_raw, previous_tag=None)
    errors = [*dk_errs, *sites_errs]
    if isinstance(dk_raw, dict):
        dk_changed = dk_raw.get("changed")
        if not isinstance(dk_changed, bool):
            errors.append("REL-01: pins.decision_kit field 'changed' must be a boolean")
            dk_pin = None
        elif dk_pin is not None:
            dk_pin = DecisionKitPin(
                dk_pin.repository,
                dk_pin.tag,
                dk_pin.revision,
                dk_pin.contract_version,
                dk_changed,
                dk_pin.changelog_entries if dk_changed else (),
            )
    if isinstance(sites_raw, dict):
        sites_changed = sites_raw.get("changed")
        if not isinstance(sites_changed, bool):
            errors.append("REL-01: pins.sites field 'changed' must be a boolean")
            sites_pin = None
        elif sites_pin is not None:
            sites_pin = SitesPin(
                sites_pin.package,
                sites_pin.repository,
                sites_pin.tag,
                sites_pin.source_commit,
                sites_pin.site_plugin_version,
                sites_pin.tarball_sha256,
                sites_changed,
                sites_pin.changelog_entries if sites_changed else (),
            )
    return dk_pin, sites_pin, errors


def _parse_manifest_header(
    doc: dict[str, Any],
) -> tuple[tuple[ReleaseTarget | None, str | None, str | None, str | None, str | None], list[str]]:
    errors: list[str] = []
    schema_version = doc.get("schema_version")
    if isinstance(schema_version, bool) or schema_version != MANIFEST_SCHEMA_VERSION:
        errors.append(f"REL-01: manifest has unsupported schema_version (expected {MANIFEST_SCHEMA_VERSION})")
    target_raw, t_err = require_non_empty_str(doc, "target", "manifest")
    target_release, tr_err = require_non_empty_str(doc, "target_release", "manifest")
    target_tier, tt_err = require_non_empty_str(doc, "target_tier", "manifest")
    src_commit, sc_err = require_hex(doc, "source_commit", "manifest", HEX_40_RE, "40-char hex SHA")
    errors.extend(e for e in (t_err, tr_err, tt_err, sc_err) if e is not None)

    if target_release is not None and target_release not in VALID_RELEASES:
        errors.append(f"REL-01: manifest has invalid target_release '{target_release}'")
    if target_tier is not None and target_tier not in VALID_TIERS:
        errors.append(f"REL-01: manifest has invalid target_tier '{target_tier}'")

    target: ReleaseTarget | None = None
    if target_raw is not None:
        try:
            target = ReleaseTarget(target_raw)
        except ValueError:
            errors.append(f"REL-01: manifest has invalid target '{target_raw}'")

    prev_sha = doc.get("previous_manifest_sha256")
    if prev_sha is not None and (not isinstance(prev_sha, str) or HEX_64_RE.fullmatch(prev_sha) is None):
        errors.append("REL-01: manifest has invalid 'previous_manifest_sha256'")
        prev_sha = None
    return (target, target_release, target_tier, src_commit, prev_sha), errors


def _parse_manifest_components(raw_comps: Any) -> tuple[tuple[ComponentReleaseRecord, ...], list[str]]:
    if not isinstance(raw_comps, list):
        return (), ["REL-01: manifest is missing 'components' list"]
    components: list[ComponentReleaseRecord] = []
    seen_ids: set[str] = set()
    errors: list[str] = []
    for idx, item in enumerate(raw_comps):
        comp, c_errs = parse_manifest_component(item, idx)
        errors.extend(c_errs)
        if comp is None:
            continue
        if comp.id in seen_ids:
            errors.append(f"REL-01: manifest has duplicate component id '{comp.id}'")
        else:
            seen_ids.add(comp.id)
            components.append(comp)
    return tuple(components), errors


def load_release_manifest(manifest_path: Path) -> tuple[ReleaseManifest | None, list[str]]:
    """Load and strictly validate an existing release-manifest.json (fail-closed)."""
    doc, load_errs = _load_input_document(manifest_path)
    if load_errs or doc is None:
        return None, load_errs

    header, hdr_errs = _parse_manifest_header(doc)
    target, target_release, target_tier, src_commit, prev_sha = header
    app_meta, app_errs = parse_app_metadata(doc.get("app"))
    dk_pin, sites_pin, pin_errs = _parse_manifest_pins(doc.get("pins"))
    artifacts, art_errs = parse_artifacts_list(doc.get("artifacts"), dk_pin, sites_pin)
    components, comp_errs = _parse_manifest_components(doc.get("components"))
    errors = [*hdr_errs, *app_errs, *pin_errs, *art_errs, *comp_errs]

    if (
        errors
        or target is None
        or target_release is None
        or target_tier is None
        or app_meta is None
        or src_commit is None
        or dk_pin is None
        or sites_pin is None
    ):
        return None, errors

    return (
        ReleaseManifest(
            schema_version=MANIFEST_SCHEMA_VERSION,
            target_release=target_release,
            target_tier=target_tier,
            target=target,
            app=app_meta,
            source_commit=src_commit,
            previous_manifest_sha256=prev_sha,
            decision_kit=dk_pin,
            sites=sites_pin,
            components=components,
            artifacts=artifacts,
        ),
        [],
    )


def _load_previous_manifest(path: Path) -> tuple[ReleaseManifest | None, str | None, list[str]]:
    """Load --previous-manifest via the single strict manifest validator and hash its raw bytes."""
    if not path.is_file():
        return None, None, [f"REL-01: previous manifest '{path}' does not exist"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest, errors = load_release_manifest(path)
    if errors or manifest is None:
        prefixed = [f"REL-01: invalid previous manifest '{path}': {err}" for err in errors]
        return None, None, prefixed
    return manifest, digest, []


def _resolve_repo_source_commit(
    root: Path,
    *,
    cli_override: str | None,
    input_doc: dict[str, Any],
) -> tuple[str | None, str | None]:
    raw = cli_override if cli_override is not None else input_doc.get("source_commit")
    if raw is not None:
        if not isinstance(raw, str) or HEX_40_RE.match(raw.strip()) is None:
            return None, "REL-01: invalid 'source_commit' (expected 40-character lowercase hex SHA)"
        return raw.strip(), None
    try:
        proc = run_git(root, ["rev-parse", "HEAD"], check=False)
    except OSError as exc:
        return None, f"REL-01: cannot resolve 'source_commit' ({exc}); pass --source-commit or set it in input"
    if proc.returncode != 0:
        return None, "REL-01: cannot resolve git HEAD; pass --source-commit or set 'source_commit' in input"
    sha = proc.stdout.decode("utf-8", errors="replace").strip()
    if HEX_40_RE.match(sha) is None:
        return None, f"REL-01: unexpected git HEAD commit '{sha}'"
    return sha, None


def _resolve_component_commit(
    root: Path,
    mod: ModuleEntry,
    *,
    repo_commit: str,
    explicit_commits: dict[str, str],
) -> str:
    explicit = explicit_commits.get(mod.id)
    if explicit is not None:
        return explicit
    if not (root / ".git").exists():
        return repo_commit
    try:
        proc = run_git(root, ["log", "-n", "1", "--format=%H", repo_commit, "--", mod.path], check=False)
    except OSError:
        return repo_commit
    if proc.returncode != 0:
        return repo_commit
    sha = proc.stdout.decode("utf-8", errors="replace").strip()
    return sha if HEX_40_RE.match(sha) is not None else repo_commit


def _collect_entries_since_version(
    parsed: ParsedChangelog,
    previous_version: SemVer,
) -> tuple[tuple[ReleaseEntryRecord, ...], str | None]:
    if previous_version == INITIAL_COMPONENT_VERSION:
        all_rel = [ReleaseEntryRecord.from_changelog_entry(e) for s in parsed.released for e in s.entries]
        return tuple(all_rel), None

    newer: list[ReleaseEntryRecord] = []
    for section in parsed.released:
        sec_ver = parse_released_section_version(section)
        if sec_ver == previous_version:
            return tuple(newer), None
        newer.extend(ReleaseEntryRecord.from_changelog_entry(e) for e in section.entries)
    return (), (
        f"REL-01: {parsed.rel_path}: previously released version '{previous_version.format()}' "
        "is missing from CHANGELOG.md (released sections are immutable)"
    )


def _assemble_initial_component(
    mod: ModuleEntry,
    parsed: ParsedChangelog,
    *,
    mod_commit: str,
    breaking: bool,
) -> ComponentReleaseRecord:
    unreleased_recs = tuple(ReleaseEntryRecord.from_changelog_entry(e) for e in parsed.unreleased.entries)
    all_rel = tuple(ReleaseEntryRecord.from_changelog_entry(e) for s in parsed.released for e in s.entries)
    latest_ver = latest_released_version(parsed)
    if unreleased_recs:
        ver = derive_next_component_version(latest_ver, parsed.unreleased.entries, breaking=breaking)
        return ComponentReleaseRecord(mod.id, mod.path, ver, None, mod_commit, True, (*unreleased_recs, *all_rel))
    if parsed.released:
        return ComponentReleaseRecord(mod.id, mod.path, latest_ver, None, mod_commit, True, all_rel)
    return ComponentReleaseRecord(mod.id, mod.path, INITIAL_COMPONENT_VERSION, None, mod_commit, False, ())


def _assemble_single_component(
    root: Path,
    mod: ModuleEntry,
    parsed: ParsedChangelog,
    *,
    repo_commit: str,
    explicit_commits: dict[str, str],
    previous_version: SemVer | None,
    breaking: bool,
) -> tuple[ComponentReleaseRecord | None, list[str]]:
    order_err = validate_released_sections_order(parsed)
    if order_err is not None:
        return None, [order_err]

    mod_commit = _resolve_component_commit(
        root, mod, repo_commit=repo_commit, explicit_commits=explicit_commits
    )
    if previous_version is None:
        return _assemble_initial_component(mod, parsed, mod_commit=mod_commit, breaking=breaking), []

    latest_ver = latest_released_version(parsed)
    if latest_ver < previous_version:
        msg = (
            f"REL-01: {parsed.rel_path}: latest released version '{latest_ver.format()}' "
            f"regressed below previous release version '{previous_version.format()}'"
        )
        return None, [msg]

    newer_rel_recs, immut_err = _collect_entries_since_version(parsed, previous_version)
    if immut_err is not None:
        return None, [immut_err]

    unreleased_recs = tuple(ReleaseEntryRecord.from_changelog_entry(e) for e in parsed.unreleased.entries)
    if unreleased_recs:
        ver = derive_next_component_version(latest_ver, parsed.unreleased.entries, breaking=breaking)
        return (
            ComponentReleaseRecord(
                mod.id, mod.path, ver, previous_version, mod_commit, True, (*unreleased_recs, *newer_rel_recs)
            ),
            [],
        )
    if latest_ver > previous_version:
        return (
            ComponentReleaseRecord(
                mod.id, mod.path, latest_ver, previous_version, mod_commit, True, newer_rel_recs
            ),
            [],
        )
    return ComponentReleaseRecord(mod.id, mod.path, previous_version, previous_version, mod_commit, False, ()), []


def _parse_component_commits(raw: Any) -> tuple[dict[str, str], list[str]]:
    if raw is None:
        return {}, []
    if not isinstance(raw, dict):
        return {}, ["REL-01: 'component_commits' must be an object mapping module ID to 40-char SHA"]
    result: dict[str, str] = {}
    errors: list[str] = []
    for mod_id, sha in raw.items():
        if not isinstance(mod_id, str) or not isinstance(sha, str) or HEX_40_RE.match(sha.strip()) is None:
            errors.append(f"REL-01: invalid component_commits entry for '{mod_id}'")
        else:
            result[mod_id] = sha.strip()
    return result, errors


def _validate_target_and_previous(
    input_doc: dict[str, Any],
    registry: ModuleRegistry,
    *,
    target: ReleaseTarget,
    previous_manifest_path: Path | None,
) -> tuple[ReleaseManifest | None, str | None, AppReleaseMetadata | None, list[str]]:
    errors: list[str] = []
    input_target = input_doc.get("target")
    if input_target is not None and input_target != target.value:
        errors.append(f"REL-01: release input target '{input_target}' does not match --target '{target.value}'")
    input_release = input_doc.get("target_release")
    if input_release is not None and input_release != registry.target_release:
        errors.append(
            f"REL-01: release input target_release '{input_release}' does not match registry "
            f"'{registry.target_release}'"
        )
    input_tier = input_doc.get("target_tier")
    if input_tier is not None and input_tier != registry.target_tier:
        errors.append(
            f"REL-01: release input target_tier '{input_tier}' does not match registry "
            f"'{registry.target_tier}'"
        )

    prev_manifest: ReleaseManifest | None = None
    prev_sha: str | None = None
    if previous_manifest_path is not None:
        prev_manifest, prev_sha, prev_errs = _load_previous_manifest(previous_manifest_path)
        errors.extend(prev_errs)

    app_meta, app_errs = parse_app_metadata(input_doc.get("app"))
    errors.extend(app_errs)
    if prev_manifest is not None and app_meta is not None:
        if prev_manifest.target is not target or prev_manifest.app.name != app_meta.name:
            errors.append(
                f"REL-01: previous manifest belongs to '{prev_manifest.app.name}' ({prev_manifest.target.value}), "
                f"expected '{app_meta.name}' ({target.value})"
            )
        if prev_manifest.target_release != registry.target_release or prev_manifest.target_tier != registry.target_tier:
            errors.append(
                f"REL-01: previous manifest scope ({prev_manifest.target_release}/{prev_manifest.target_tier}) "
                f"does not match registry ({registry.target_release}/{registry.target_tier})"
            )
    return prev_manifest, prev_sha, app_meta, errors


def _assemble_components(
    root: Path,
    in_scope: list[ModuleEntry],
    *,
    repo_commit: str | None,
    explicit_commits: dict[str, str],
    prev_manifest: ReleaseManifest | None,
    breaking_modules: tuple[str, ...],
) -> tuple[tuple[ComponentReleaseRecord, ...], list[str]]:
    errors: list[str] = []
    in_scope_ids = frozenset(mod.id for mod in in_scope)
    for mod_id in breaking_modules:
        if mod_id not in in_scope_ids:
            errors.append(f"REL-01: --breaking references unknown, docs, or out-of-release module '{mod_id}'")

    parsed_by_id, load_errors = load_all_changelogs(root, in_scope)
    errors.extend(load_errors)
    if errors or repo_commit is None:
        return (), errors

    prev_versions = (
        {comp.id: comp.version for comp in prev_manifest.components} if prev_manifest is not None else {}
    )
    breaking_set = frozenset(breaking_modules)
    components: list[ComponentReleaseRecord] = []
    for mod in in_scope:
        comp, comp_errs = _assemble_single_component(
            root,
            mod,
            parsed_by_id[mod.id],
            repo_commit=repo_commit,
            explicit_commits=explicit_commits,
            previous_version=prev_versions.get(mod.id),
            breaking=mod.id in breaking_set,
        )
        errors.extend(comp_errs)
        if comp is not None:
            components.append(comp)
    return tuple(components), errors


def assemble_release_manifest(
    root: Path,
    *,
    target: ReleaseTarget,
    input_path: Path | None = None,
    previous_manifest_path: Path | None = None,
    source_commit: str | None = None,
    breaking_modules: tuple[str, ...] = (),
) -> tuple[ReleaseManifest | None, list[str]]:
    """Assemble and strictly validate one deterministic release-manifest.json without building anything."""
    registry, reg_errors = load_module_registry(root)
    if reg_errors or registry is None:
        return None, reg_errors

    resolved_input = input_path if input_path is not None else (root / DEFAULT_INPUT_REL)
    input_doc, input_errs = _load_input_document(resolved_input)
    if input_errs or input_doc is None:
        return None, input_errs

    prev_manifest, prev_sha, app_meta, errors = _validate_target_and_previous(
        input_doc, registry, target=target, previous_manifest_path=previous_manifest_path
    )
    repo_commit, commit_err = _resolve_repo_source_commit(
        root, cli_override=source_commit, input_doc=input_doc
    )
    if commit_err is not None:
        errors.append(commit_err)

    raw_pins_in = input_doc.get("pins")
    pins_raw = raw_pins_in if isinstance(raw_pins_in, dict) else {}
    decision_kit, dk_errs = parse_decision_kit_pin(
        pins_raw.get("decision_kit"),
        previous_tag=prev_manifest.decision_kit.tag if prev_manifest is not None else None,
    )
    sites, sites_errs = parse_sites_pin(
        pins_raw.get("sites"),
        previous_tag=prev_manifest.sites.tag if prev_manifest is not None else None,
    )
    artifacts, art_errs = parse_artifacts_list(input_doc.get("artifacts"), decision_kit, sites)
    explicit_commits, comp_commit_errs = _parse_component_commits(input_doc.get("component_commits"))
    in_scope = sorted(
        (
            mod
            for mod in registry.modules
            if mod.kind != "docs" and is_module_in_target_release(mod.release, registry.target_release)
        ),
        key=lambda m: m.id,
    )
    components, comp_errs = _assemble_components(
        root,
        in_scope,
        repo_commit=repo_commit,
        explicit_commits=explicit_commits,
        prev_manifest=prev_manifest,
        breaking_modules=breaking_modules,
    )
    errors.extend([*dk_errs, *sites_errs, *art_errs, *comp_commit_errs, *comp_errs])
    if errors or app_meta is None or repo_commit is None or decision_kit is None or sites is None:
        return None, errors

    return (
        ReleaseManifest(
            schema_version=MANIFEST_SCHEMA_VERSION,
            target_release=registry.target_release,
            target_tier=registry.target_tier,
            target=target,
            app=app_meta,
            source_commit=repo_commit,
            previous_manifest_sha256=prev_sha,
            decision_kit=decision_kit,
            sites=sites,
            components=components,
            artifacts=artifacts,
        ),
        [],
    )


def _append_grouped_entries(
    lines: list[str],
    heading: str,
    entries: tuple[ReleaseEntryRecord, ...],
) -> None:
    grouped: dict[str, list[ReleaseEntryRecord]] = {sub: [] for sub in ALLOWED_SUBSECTIONS}
    for entry in entries:
        grouped[entry.subsection].append(entry)
    lines.extend(["", f"## {heading}"])
    for subsection in ALLOWED_SUBSECTIONS:
        sub_entries = grouped[subsection]
        if not sub_entries:
            continue
        lines.extend(["", f"### {subsection}", ""])
        for entry in sub_entries:
            lines.append(f"- [{entry.entry_id}] ({entry.capability_id}) {entry.summary}")


def render_release_notes(manifest: ReleaseManifest) -> str:
    """Render deterministic release notes grouped by changed component."""
    lines: list[str] = [
        f"# {manifest.app.name} {manifest.app.version.format()} (build {manifest.app.build})"
    ]
    wrote_section = False

    for component in sorted(manifest.components, key=lambda c: c.id):
        if not component.changed or not component.new_entries:
            continue
        _append_grouped_entries(
            lines,
            f"{component.id} ({component.version.format()})",
            component.new_entries,
        )
        wrote_section = True

    if manifest.decision_kit.changed and manifest.decision_kit.changelog_entries:
        _append_grouped_entries(
            lines,
            f"DecisionKit ({manifest.decision_kit.tag})",
            manifest.decision_kit.changelog_entries,
        )
        wrote_section = True

    if manifest.sites.changed and manifest.sites.changelog_entries:
        _append_grouped_entries(
            lines,
            f"{manifest.sites.package} ({manifest.sites.tag})",
            manifest.sites.changelog_entries,
        )
        wrote_section = True

    if not wrote_section:
        lines.extend(["", "_No component changelog changes since the previous release._"])

    return "\n".join(lines) + "\n"
