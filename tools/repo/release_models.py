"""Typed domain models and strict schema validation for R1 release manifests (P16)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import Enum
from pathlib import PurePosixPath
from typing import Any

from .changelog import ALLOWED_SUBSECTIONS_SET, ChangelogEntry
from .release_cut import SemVer

MANIFEST_SCHEMA_VERSION = 1
INFERENCE_REPO = "github.com/bajor/unpolar-inference"
SITES_REPO = "github.com/bajor/unpolar-sites"
SITES_PACKAGE = "@unpolar/sites"

HEX_40_RE = re.compile(r"\A[0-9a-f]{40}\Z")
HEX_64_RE = re.compile(r"\A[0-9a-f]{64}\Z")


class ReleaseTarget(Enum):
    """Supported R1 Apple delivery targets."""

    IOS = "ios"
    MACOS = "macos"


class ArtifactKind(Enum):
    """Artifact categories carried in a sealed release manifest."""

    APP_ARCHIVE = "app_archive"
    STORE_EXPORT = "store_export"
    DEVICE_LAB_EXPORT = "device_lab_export"
    TEST_PRODUCTS = "test_products"
    DECISION_KIT = "decision_kit"
    SITES_BUNDLE = "sites_bundle"
    BUNDLED_MODEL = "bundled_model"
    OTHER = "other"


class ModelSourceKind(Enum):
    """Provenance kind for a bundled R1 model artifact (ADR-0037, ADR-0055, ADR-0064)."""

    INFERENCE_DERIVED = "inference_derived"
    UPSTREAM_PUBLISHED = "upstream_published"


@dataclass(frozen=True)
class InferenceDerivedModelSource:
    """Provenance for an R1 derived model (pico-t) produced by unpolar-inference (card 071, ADR-0055)."""

    repository: str
    producing_tag: str

    def to_dict(self) -> dict[str, str]:
        """Serialize derived model provenance."""
        return {
            "kind": ModelSourceKind.INFERENCE_DERIVED.value,
            "repository": self.repository,
            "producing_tag": self.producing_tag,
        }


@dataclass(frozen=True)
class UpstreamPublishedModelSource:
    """Provenance for a stock upstream model (pico) bundled as published (ADR-0037, ADR-0064)."""

    upstream_repository: str
    upstream_revision: str
    upstream_sha256: str

    def to_dict(self) -> dict[str, str]:
        """Serialize upstream model provenance."""
        return {
            "kind": ModelSourceKind.UPSTREAM_PUBLISHED.value,
            "upstream_repository": self.upstream_repository,
            "upstream_revision": self.upstream_revision,
            "upstream_sha256": self.upstream_sha256,
        }


ModelArtifactSource = InferenceDerivedModelSource | UpstreamPublishedModelSource


@dataclass(frozen=True)
class ReleaseEntryRecord:
    """Serialized changelog entry included in a release manifest and notes."""

    entry_id: str
    capability_id: str
    subsection: str
    summary: str

    @classmethod
    def from_changelog_entry(cls, entry: ChangelogEntry) -> ReleaseEntryRecord:
        """Convert a parsed CHANGELOG.md entry into a release entry record."""
        return cls(
            entry_id=entry.entry_id,
            capability_id=entry.capability_id,
            subsection=entry.subsection,
            summary=entry.summary,
        )

    def to_dict(self) -> dict[str, str]:
        """Serialize entry record for release-manifest.json."""
        return {
            "entry_id": self.entry_id,
            "capability_id": self.capability_id,
            "subsection": self.subsection,
            "summary": self.summary,
        }


@dataclass(frozen=True)
class AppReleaseMetadata:
    """Target app identity and build version."""

    name: str
    version: SemVer
    build: str

    def to_dict(self) -> dict[str, str]:
        """Serialize app metadata."""
        return {
            "name": self.name,
            "version": self.version.format(),
            "build": self.build,
        }


@dataclass(frozen=True)
class DecisionKitPin:
    """Pinned DecisionKit release and model import contract metadata."""

    repository: str
    tag: str
    revision: str
    contract_version: str
    changed: bool
    changelog_entries: tuple[ReleaseEntryRecord, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize DecisionKit pin metadata."""
        return {
            "repository": self.repository,
            "tag": self.tag,
            "revision": self.revision,
            "contract_version": self.contract_version,
            "changed": self.changed,
            "changelog_entries": [entry.to_dict() for entry in self.changelog_entries],
        }


@dataclass(frozen=True)
class SitesPin:
    """Pinned @unpolar/sites release and SitePlugin contract metadata (ADR-0068)."""

    package: str
    repository: str
    tag: str
    source_commit: str
    site_plugin_version: str
    tarball_sha256: str
    changed: bool
    changelog_entries: tuple[ReleaseEntryRecord, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize @unpolar/sites pin metadata."""
        return {
            "package": self.package,
            "repository": self.repository,
            "tag": self.tag,
            "source_commit": self.source_commit,
            "site_plugin_version": self.site_plugin_version,
            "tarball_sha256": self.tarball_sha256,
            "changed": self.changed,
            "changelog_entries": [entry.to_dict() for entry in self.changelog_entries],
        }


@dataclass(frozen=True)
class ComponentReleaseRecord:
    """Component version, commit, change flag, and new entries for one release."""

    id: str
    path: str
    version: SemVer
    previous_version: SemVer | None
    source_commit: str
    changed: bool
    new_entries: tuple[ReleaseEntryRecord, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize component release state."""
        return {
            "id": self.id,
            "path": self.path,
            "version": self.version.format(),
            "previous_version": self.previous_version.format() if self.previous_version else None,
            "source_commit": self.source_commit,
            "changed": self.changed,
            "new_entries": [entry.to_dict() for entry in self.new_entries],
        }


@dataclass(frozen=True)
class ReleaseArtifactRecord:
    """One verified artifact entry in release-manifest.json."""

    name: str
    kind: ArtifactKind
    path: str
    sha256: str
    size_bytes: int | None
    pinned_tag: str | None
    source_commit: str | None
    contract_version: str | None
    model_source: ModelArtifactSource | None

    def to_dict(self) -> dict[str, Any]:
        """Serialize artifact metadata deterministically."""
        payload: dict[str, Any] = {
            "name": self.name,
            "kind": self.kind.value,
            "path": self.path,
            "sha256": self.sha256,
        }
        if self.size_bytes is not None:
            payload["size_bytes"] = self.size_bytes
        if self.pinned_tag is not None:
            payload["pinned_tag"] = self.pinned_tag
        if self.source_commit is not None:
            payload["source_commit"] = self.source_commit
        if self.contract_version is not None:
            payload["contract_version"] = self.contract_version
        if self.model_source is not None:
            payload["model_source"] = self.model_source.to_dict()
        return payload


@dataclass(frozen=True)
class ReleaseManifest:
    """Complete deterministic release manifest for one iOS or macOS R1 release."""

    schema_version: int
    target_release: str
    target_tier: str
    target: ReleaseTarget
    app: AppReleaseMetadata
    source_commit: str
    previous_manifest_sha256: str | None
    decision_kit: DecisionKitPin
    sites: SitesPin
    components: tuple[ComponentReleaseRecord, ...]
    artifacts: tuple[ReleaseArtifactRecord, ...]

    def to_dict(self) -> dict[str, Any]:
        """Return deterministic dictionary representation with zero wall-clock fields."""
        return {
            "schema_version": self.schema_version,
            "target_release": self.target_release,
            "target_tier": self.target_tier,
            "target": self.target.value,
            "app": self.app.to_dict(),
            "source_commit": self.source_commit,
            "previous_manifest_sha256": self.previous_manifest_sha256,
            "pins": {
                "decision_kit": self.decision_kit.to_dict(),
                "sites": self.sites.to_dict(),
            },
            "components": [comp.to_dict() for comp in self.components],
            "artifacts": [artifact.to_dict() for artifact in self.artifacts],
        }

    def to_json(self) -> str:
        """Render byte-identical canonical JSON text."""
        return json.dumps(self.to_dict(), indent=2) + "\n"


def require_non_empty_str(mapping: dict[str, Any], field: str, owner: str) -> tuple[str | None, str | None]:
    """Validate that mapping[field] is a non-empty string."""
    raw = mapping.get(field)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None, f"REL-01: {owner} is missing required field '{field}'"
    if not isinstance(raw, str):
        return None, f"REL-01: {owner} field '{field}' must be a string"
    return raw.strip(), None


def require_hex(
    mapping: dict[str, Any],
    field: str,
    owner: str,
    pattern: re.Pattern[str],
    expected: str,
) -> tuple[str | None, str | None]:
    """Validate that mapping[field] matches a fixed-length lowercase hex pattern."""
    value, err = require_non_empty_str(mapping, field, owner)
    if err is not None or value is None:
        return None, err
    if pattern.match(value) is None:
        return None, f"REL-01: {owner} has invalid '{field}' (expected {expected})"
    return value, None


def _validate_rel_posix_path(raw: str, owner: str) -> str | None:
    if raw.startswith("/") or "\\" in raw:
        return f"REL-01: {owner} field 'path' must be a relative POSIX path"
    parts = PurePosixPath(raw).parts
    if not parts or any(part in ("", ".", "..") for part in parts):
        return f"REL-01: {owner} field 'path' contains invalid traversal segment"
    return None


def parse_entry_records(raw: Any, owner: str) -> tuple[tuple[ReleaseEntryRecord, ...], list[str]]:
    """Parse and validate a list of serialized changelog entries."""
    if raw is None:
        return (), []
    if not isinstance(raw, list):
        return (), [f"REL-01: {owner} field 'changelog_entries' must be a list"]
    entries: list[ReleaseEntryRecord] = []
    errors: list[str] = []
    for idx, item in enumerate(raw):
        item_owner = f"{owner}.changelog_entries[{idx}]"
        if not isinstance(item, dict):
            errors.append(f"REL-01: {item_owner} must be an object")
            continue
        entry_id, e1 = require_non_empty_str(item, "entry_id", item_owner)
        cap_id, e2 = require_non_empty_str(item, "capability_id", item_owner)
        subsection, e3 = require_non_empty_str(item, "subsection", item_owner)
        summary, e4 = require_non_empty_str(item, "summary", item_owner)
        item_errs = [e for e in (e1, e2, e3, e4) if e is not None]
        if subsection is not None and subsection not in ALLOWED_SUBSECTIONS_SET:
            item_errs.append(f"REL-01: {item_owner} has unsupported subsection '{subsection}'")
        errors.extend(item_errs)
        if not item_errs and entry_id and cap_id and subsection and summary:
            entries.append(ReleaseEntryRecord(entry_id, cap_id, subsection, summary))
    return tuple(entries), errors


def parse_app_metadata(raw: Any) -> tuple[AppReleaseMetadata | None, list[str]]:
    """Parse and validate the manifest's app metadata object."""
    if not isinstance(raw, dict):
        return None, ["REL-01: release input is missing required object 'app'"]
    name, e1 = require_non_empty_str(raw, "name", "app")
    ver_raw, e2 = require_non_empty_str(raw, "version", "app")
    build, e3 = require_non_empty_str(raw, "build", "app")
    errors = [err for err in (e1, e2, e3) if err is not None]
    version = SemVer.parse(ver_raw) if ver_raw is not None else None
    if ver_raw is not None and version is None:
        errors.append(f"REL-01: app has invalid 'version' '{ver_raw}' (expected SemVer MAJOR.MINOR.PATCH)")
    if errors or name is None or version is None or build is None:
        return None, errors
    return AppReleaseMetadata(name=name, version=version, build=build), []


def parse_decision_kit_pin(
    raw: Any,
    *,
    previous_tag: str | None,
) -> tuple[DecisionKitPin | None, list[str]]:
    """Parse and validate the pinned DecisionKit release record."""
    owner = "pins.decision_kit"
    if not isinstance(raw, dict):
        return None, [f"REL-01: release input is missing required object '{owner}'"]
    repo_raw = raw.get("repository", INFERENCE_REPO)
    repo = repo_raw.strip() if isinstance(repo_raw, str) else ""
    errors: list[str] = []
    if repo != INFERENCE_REPO:
        errors.append(f"REL-01: {owner} field 'repository' must be '{INFERENCE_REPO}'")
    tag, e1 = require_non_empty_str(raw, "tag", owner)
    revision, e2 = require_hex(raw, "revision", owner, HEX_40_RE, "40-character lowercase hex SHA")
    contract_ver, e3 = require_non_empty_str(raw, "contract_version", owner)
    entries, entry_errs = parse_entry_records(raw.get("changelog_entries"), owner)
    errors.extend(err for err in (e1, e2, e3) if err is not None)
    errors.extend(entry_errs)
    if errors or tag is None or revision is None or contract_ver is None:
        return None, errors
    changed = (tag != previous_tag) if previous_tag is not None else bool(entries)
    return DecisionKitPin(repo, tag, revision, contract_ver, changed, entries if changed else ()), []


def parse_sites_pin(
    raw: Any,
    *,
    previous_tag: str | None,
) -> tuple[SitesPin | None, list[str]]:
    """Parse and validate the pinned @unpolar/sites release record (ADR-0068)."""
    owner = "pins.sites (@unpolar/sites)"
    if not isinstance(raw, dict):
        return None, [f"REL-01: release input is missing required object '{owner}'"]
    pkg_raw = raw.get("package", SITES_PACKAGE)
    repo_raw = raw.get("repository", SITES_REPO)
    pkg = pkg_raw.strip() if isinstance(pkg_raw, str) else ""
    repo = repo_raw.strip() if isinstance(repo_raw, str) else ""
    errors: list[str] = []
    if pkg != SITES_PACKAGE:
        errors.append(f"REL-01: {owner} field 'package' must be '{SITES_PACKAGE}'")
    if repo != SITES_REPO:
        errors.append(f"REL-01: {owner} field 'repository' must be '{SITES_REPO}'")
    tag, e1 = require_non_empty_str(raw, "tag", owner)
    commit, e2 = require_hex(raw, "source_commit", owner, HEX_40_RE, "40-character lowercase hex SHA")
    plugin_ver, e3 = require_non_empty_str(raw, "site_plugin_version", owner)
    tar_sha, e4 = require_hex(raw, "tarball_sha256", owner, HEX_64_RE, "64-character lowercase hex SHA-256")
    entries, entry_errs = parse_entry_records(raw.get("changelog_entries"), owner)
    errors.extend(err for err in (e1, e2, e3, e4) if err is not None)
    errors.extend(entry_errs)
    if errors or tag is None or commit is None or plugin_ver is None or tar_sha is None:
        return None, errors
    changed = (tag != previous_tag) if previous_tag is not None else bool(entries)
    return SitesPin(pkg, repo, tag, commit, plugin_ver, tar_sha, changed, entries if changed else ()), []


def _parse_inference_derived_source(
    raw_source: dict[str, Any],
    artifact_owner: str,
) -> tuple[InferenceDerivedModelSource | None, list[str]]:
    scope = f"{artifact_owner} model_source"
    repo, repo_err = require_non_empty_str(raw_source, "repository", scope)
    tag, tag_err = require_non_empty_str(raw_source, "producing_tag", scope)
    errors = [e for e in (repo_err, tag_err) if e is not None]
    if repo is not None and repo != INFERENCE_REPO:
        errors.append(
            f"REL-01: {artifact_owner} field 'model_source.repository' must be '{INFERENCE_REPO}' in R1"
        )
    if errors or repo is None or tag is None:
        return None, errors
    return InferenceDerivedModelSource(repository=repo, producing_tag=tag), []


def _parse_upstream_published_source(
    raw_source: dict[str, Any],
    artifact_owner: str,
    artifact_sha256: str | None,
) -> tuple[UpstreamPublishedModelSource | None, list[str]]:
    scope = f"{artifact_owner} model_source"
    up_repo, e1 = require_non_empty_str(raw_source, "upstream_repository", scope)
    up_rev, e2 = require_non_empty_str(raw_source, "upstream_revision", scope)
    up_sha, e3 = require_hex(
        raw_source, "upstream_sha256", scope, HEX_64_RE, "64-character lowercase hex SHA-256"
    )
    errors = [e for e in (e1, e2, e3) if e is not None]
    if up_sha is not None and artifact_sha256 is not None and up_sha != artifact_sha256:
        errors.append(
            f"REL-01: {artifact_owner} has mismatched 'model_source.upstream_sha256' and 'sha256'"
        )
    if errors or up_repo is None or up_rev is None or up_sha is None:
        return None, errors
    return UpstreamPublishedModelSource(up_repo, up_rev, up_sha), []


def _parse_model_source(
    raw_source: Any,
    artifact_owner: str,
    artifact_sha256: str | None,
) -> tuple[ModelArtifactSource | None, list[str]]:
    if not isinstance(raw_source, dict):
        return None, [f"REL-01: {artifact_owner} is missing required field 'model_source'"]
    kind_raw, kind_err = require_non_empty_str(raw_source, "kind", f"{artifact_owner} model_source")
    if kind_err is not None or kind_raw is None:
        return None, [f"REL-01: {artifact_owner} is missing required field 'model_source.kind'"]
    try:
        source_kind = ModelSourceKind(kind_raw)
    except ValueError:
        allowed = ", ".join(k.value for k in ModelSourceKind)
        return None, [
            f"REL-01: {artifact_owner} has invalid 'model_source.kind' '{kind_raw}' (allowed: {allowed})"
        ]
    if source_kind is ModelSourceKind.INFERENCE_DERIVED:
        return _parse_inference_derived_source(raw_source, artifact_owner)
    return _parse_upstream_published_source(raw_source, artifact_owner, artifact_sha256)


def _parse_optional_size(raw: Any, owner: str) -> tuple[int | None, str | None]:
    if raw is None:
        return None, None
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
        return None, f"REL-01: {owner} field 'size_bytes' must be a non-negative integer"
    return raw, None


def _parse_decision_kit_artifact_fields(
    raw: dict[str, Any],
    owner: str,
    decision_kit: DecisionKitPin | None,
) -> tuple[tuple[str | None, str | None, str | None, ModelArtifactSource | None], list[str]]:
    tag, e1 = require_non_empty_str(raw, "pinned_tag", owner)
    cver, e2 = require_non_empty_str(raw, "contract_version", owner)
    errors = [e for e in (e1, e2) if e is not None]
    if decision_kit is not None and tag is not None and tag != decision_kit.tag:
        errors.append(f"REL-01: {owner} pinned_tag '{tag}' disagrees with pins.decision_kit.tag")
    if decision_kit is not None and cver is not None and cver != decision_kit.contract_version:
        errors.append(f"REL-01: {owner} contract_version '{cver}' disagrees with pins.decision_kit")
    return (tag, None, cver, None), errors


def _parse_sites_artifact_fields(
    raw: dict[str, Any],
    owner: str,
    sha256: str | None,
    sites: SitesPin | None,
) -> tuple[tuple[str | None, str | None, str | None, ModelArtifactSource | None], list[str]]:
    tag, e1 = require_non_empty_str(raw, "pinned_tag", owner)
    commit, e2 = require_hex(raw, "source_commit", owner, HEX_40_RE, "40-character lowercase hex SHA")
    cver, e3 = require_non_empty_str(raw, "contract_version", owner)
    errors = [e for e in (e1, e2, e3) if e is not None]
    if sites is not None and tag is not None and tag != sites.tag:
        errors.append(f"REL-01: {owner} pinned_tag '{tag}' disagrees with pins.sites.tag")
    if sites is not None and commit is not None and commit != sites.source_commit:
        errors.append(f"REL-01: {owner} source_commit '{commit}' disagrees with pins.sites")
    if sites is not None and cver is not None and cver != sites.site_plugin_version:
        errors.append(f"REL-01: {owner} contract_version '{cver}' disagrees with pins.sites")
    if sites is not None and sha256 is not None and sha256 != sites.tarball_sha256:
        errors.append(f"REL-01: {owner} sha256 disagrees with pins.sites.tarball_sha256")
    return (tag, commit, cver, None), errors


def _parse_kind_specific_fields(
    raw: dict[str, Any],
    kind: ArtifactKind,
    owner: str,
    sha256: str | None,
    decision_kit: DecisionKitPin | None,
    sites: SitesPin | None,
) -> tuple[tuple[str | None, str | None, str | None, ModelArtifactSource | None], list[str]]:
    if kind is ArtifactKind.DECISION_KIT:
        return _parse_decision_kit_artifact_fields(raw, owner, decision_kit)
    if kind is ArtifactKind.SITES_BUNDLE:
        return _parse_sites_artifact_fields(raw, owner, sha256, sites)
    if kind is ArtifactKind.BUNDLED_MODEL:
        source, src_errs = _parse_model_source(raw.get("model_source"), owner, sha256)
        return (None, None, None, source), src_errs
    return (None, None, None, None), []


def _parse_artifact_kind(kind_raw: str | None, owner: str) -> tuple[ArtifactKind | None, str | None]:
    if kind_raw is None:
        return None, None
    try:
        return ArtifactKind(kind_raw), None
    except ValueError:
        allowed = ", ".join(k.value for k in ArtifactKind)
        return None, f"REL-01: {owner} has invalid 'kind' '{kind_raw}' (allowed: {allowed})"


def _parse_single_artifact(
    raw: Any,
    idx: int,
    decision_kit: DecisionKitPin | None,
    sites: SitesPin | None,
) -> tuple[ReleaseArtifactRecord | None, list[str]]:
    if not isinstance(raw, dict):
        return None, [f"REL-01: artifacts[{idx}] must be an object"]
    name, name_err = require_non_empty_str(raw, "name", f"artifacts[{idx}]")
    owner = f"artifact '{name}'" if name is not None else f"artifacts[{idx}]"
    kind_raw, kind_err = require_non_empty_str(raw, "kind", owner)
    path_raw, path_err = require_non_empty_str(raw, "path", owner)
    sha256, sha_err = require_hex(raw, "sha256", owner, HEX_64_RE, "64-character lowercase hex SHA-256")
    size_bytes, size_err = _parse_optional_size(raw.get("size_bytes"), owner)
    kind, kind_val_err = _parse_artifact_kind(kind_raw, owner)
    rel_err = _validate_rel_posix_path(path_raw, owner) if path_raw is not None else None
    errors = [e for e in (name_err, kind_err, kind_val_err, path_err, rel_err, sha_err, size_err) if e]

    extras = (None, None, None, None)
    if kind is not None:
        extras, extra_errs = _parse_kind_specific_fields(raw, kind, owner, sha256, decision_kit, sites)
        errors.extend(extra_errs)
    if errors or name is None or kind is None or path_raw is None or sha256 is None:
        return None, errors
    pinned_tag, source_commit, contract_version, model_source = extras
    return (
        ReleaseArtifactRecord(
            name=name,
            kind=kind,
            path=path_raw,
            sha256=sha256,
            size_bytes=size_bytes,
            pinned_tag=pinned_tag,
            source_commit=source_commit,
            contract_version=contract_version,
            model_source=model_source,
        ),
        [],
    )


def parse_artifacts_list(
    raw: Any,
    decision_kit: DecisionKitPin | None,
    sites: SitesPin | None,
) -> tuple[tuple[ReleaseArtifactRecord, ...], list[str]]:
    """Parse, validate, and deterministically sort all release artifacts."""
    if not isinstance(raw, list) or not raw:
        return (), ["REL-01: release input must define a non-empty 'artifacts' list"]
    records: list[ReleaseArtifactRecord] = []
    seen_names: set[str] = set()
    errors: list[str] = []
    for idx, item in enumerate(raw):
        record, item_errs = _parse_single_artifact(item, idx, decision_kit, sites)
        errors.extend(item_errs)
        if record is None:
            continue
        if record.name in seen_names:
            errors.append(f"REL-01: duplicate artifact name '{record.name}'")
        else:
            seen_names.add(record.name)
            records.append(record)
    records.sort(key=lambda r: (r.name, r.path))
    return tuple(records), errors


def parse_manifest_component(raw: Any, idx: int) -> tuple[ComponentReleaseRecord | None, list[str]]:
    """Parse one serialized component record from an existing release-manifest.json."""
    owner = f"components[{idx}]"
    if not isinstance(raw, dict):
        return None, [f"REL-01: {owner} must be an object"]
    cid, e1 = require_non_empty_str(raw, "id", owner)
    path_raw, e2 = require_non_empty_str(raw, "path", owner)
    ver_raw, e3 = require_non_empty_str(raw, "version", owner)
    commit, e4 = require_hex(raw, "source_commit", owner, HEX_40_RE, "40-character lowercase hex SHA")
    changed = raw.get("changed")
    errors = [e for e in (e1, e2, e3, e4) if e is not None]
    if not isinstance(changed, bool):
        errors.append(f"REL-01: {owner} field 'changed' must be a boolean")
    ver = SemVer.parse(ver_raw) if ver_raw is not None else None
    if ver_raw is not None and ver is None:
        errors.append(f"REL-01: {owner} has invalid 'version' '{ver_raw}'")
    prev_raw = raw.get("previous_version")
    prev_ver: SemVer | None = None
    if prev_raw is not None and (
        not isinstance(prev_raw, str) or (prev_ver := SemVer.parse(prev_raw)) is None
    ):
        errors.append(f"REL-01: {owner} has invalid 'previous_version'")
    entries, entry_errs = parse_entry_records(raw.get("new_entries"), owner)
    errors.extend(entry_errs)
    if errors or cid is None or path_raw is None or ver is None or commit is None or not isinstance(changed, bool):
        return None, errors
    return ComponentReleaseRecord(cid, path_raw, ver, prev_ver, commit, changed, entries), []
