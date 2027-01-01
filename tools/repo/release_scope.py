"""Release and tier scope enforcement (REL-01; ADR-0036, ADR-0055, ADR-0062, ADR-0068, ADR-0071, ADR-0081)."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .docs_check import DOCS_02_REL, extract_defined_reqs
from .git_ops import list_repo_files, read_staged_blobs_batch
from .ownership import (
    REGISTRY_FILENAME,
    VALID_RELEASES,
    VALID_TIERS,
    ModuleEntry,
    ModuleRegistry,
    parse_module_registry,
)
from .release_cut import RELEASE_ORDER
from .web_extension import FIXTURE_LEAK_HOST_RE, FIXTURE_RESOURCE_NAMES

CONTRACT_REL = "docs/architecture/specs/r1-delivery-contract.yaml"
FORBIDDEN_LOCAL_SITES_PREFIX = "features/content-filtering/sites"
R1_ALLOWED_SITES = frozenset({"x", "instagram"})
PROD_MANIFEST_REL = "platform/web-extension/manifest.json"
PROD_SITE_CATALOG_REL = "shared/contracts/sites/catalog.json"
FORBIDDEN_COLLECTION_SYNC_MODULES = frozenset({"feedback-collection", "training-export", "device-sync"})
FORBIDDEN_TRAINING_MODULES = frozenset({"training", "local-training", "unpolar-training"})
FORBIDDEN_PREMIUM_MODULES = frozenset(
    {"unpolar-premium", "premium", "premium-billing", "premium-training", "premium-upload"}
)
FORBIDDEN_EXTERNAL_MODULES = frozenset({"decision-runtime"})
FORBIDDEN_ALWAYS_MODULES = (
    FORBIDDEN_COLLECTION_SYNC_MODULES
    | FORBIDDEN_TRAINING_MODULES
    | FORBIDDEN_PREMIUM_MODULES
    | FORBIDDEN_EXTERNAL_MODULES
)
FORBIDDEN_TRAINING_PATH_ROOTS = (
    "training",
    "local-training",
    "unpolar-training",
    "features/training",
    "features/local-training",
)
EXCLUDED_SOURCE_PREFIXES = (
    ".git/",
    ".venv/",
    ".build/",
    ".swiftpm/",
    ".e2e/",
    "node_modules/",
    "build/",
    "docs/",
    ".agents/",
    ".claude/",
    ".codex/",
    ".entire/",
    ".github/",
    ".githooks/",
    "tools/repo/",
)
C_STYLE_EXTS = frozenset(
    {".swift", ".m", ".mm", ".h", ".c", ".cpp", ".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs"}
)
APPLE_CODE_EXTS = frozenset({".swift", ".m", ".mm", ".h", ".c", ".cpp"})
MANIFEST_EXTS = frozenset({".entitlements", ".plist", ".json", ".xcconfig", ".pbxproj", ".yml", ".yaml"})
SKELETON_ALLOWED_SUFFIXES = frozenset({".md"})
SKELETON_ALLOWED_NAMES = frozenset({".gitkeep"})
C_COMMENT_OR_STRING_RE = re.compile(
    r"(?P<line_comment>//[^\n]*)"
    r"|(?P<block_comment>/\*[\s\S]*?\*/)"
    r'|(?P<string>"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`)'
)


ENV_RELEASE_VAR = "UNPOLAR_RELEASE"
MODULE_ROLE_PORTIONS: dict[str, str] = {
    "shared-contracts": "Swift/TypeScript message contract and golden fixtures (CON-01)",
    "tokens": "shared design token definitions and generated UI tokens (STYLE-01)",
    "consent": "R1 local-inference mandatory agreement (REQ-INFORMED-CONSENT)",
    "filter-settings": "user-written EN/PL domain filters and site controls (REQ-AGENCY, REQ-USER-FILTERS)",
    "content-filtering": "bundled X/Instagram plugins, dimming, and reveal precedence (REQ-SITE-CHOICE, REQ-REVEAL-PRECEDENCE)",
    "model-management": "on-device basal inference and prepared defaults (REQ-LOCAL-INFERENCE, REQ-MODEL-ATOMIC)",
    "platform-apple": "shared Apple app/extension composition and privacy stores (REQ-DEVICE-FLOOR, REQ-FREE, REQ-OPEN-SOURCE)",
    "platform-apple-ios": "iOS/iPadOS host app and Safari Web Extension targets (REQ-DEVICE-FLOOR, APL-01)",
    "platform-apple-macos": "macOS host app, Safari Web Extension, and XPC inference service (REQ-DEVICE-FLOOR, APL-01)",
    "platform-web-extension": "Safari Web Extension scripts and bounded feed bridge (REQ-SITE-CHOICE, PERF-06)",
    "perf": "on-device performance budgets, memory ledger, and benchmarks (REQ-EFFICIENCY)",
    "website": "static R1 project website, legal pages, and TestFlight links (WEB-01, LEGAL-01)",
}


class ReleaseValidationMode(Enum):
    """Validation scope for tools/repo check-release (REL-01)."""

    FOUNDATION = "foundation"
    RELEASE = "release"


@dataclass(frozen=True)
class ContractRequirementSets:
    """Requirement ID partitions derived from docs/architecture/specs/r1-delivery-contract.yaml."""

    r1_allowed: frozenset[str]
    r2_free_only: frozenset[str]
    training_only: frozenset[str]
    min_release_by_req: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ScopePatternRule:
    """One lexical REL-01 rule applied to first-party code or manifest files."""

    label: str
    pattern: re.Pattern[str]
    exts: frozenset[str] | None = None


ALWAYS_FORBIDDEN_SOURCE_RULES: tuple[ScopePatternRule, ...] = (
    ScopePatternRule(
        label="CloudKit/iCloud entitlement (ADR-0063, ADR-0081)",
        pattern=re.compile(
            r"\bCloudKit\b|\bCKContainer\b|"
            r"com\.apple\.developer\.(?:icloud-[a-z0-9-]+|ubiquity-kvstore-identifier)"
        ),
    ),
    ScopePatternRule(
        label="NLTagger redaction API in app code (ADR-0055, ADR-0081)",
        pattern=re.compile(r"\bNLTagger\b"),
        exts=APPLE_CODE_EXTS,
    ),
    ScopePatternRule(
        label="<all_urls> broad host permission (SITE-01)",
        pattern=re.compile(r"<all_urls>"),
        exts=MANIFEST_EXTS,
    ),
)

# ADR-0098 promotes exact `optional_host_permissions: ["https://*/*"]` into R1 (audited in
# `_audit_manifest_json_for_fixture_leaks` and `tools/repo/web_extension.py`).
PRE_R3_SOURCE_RULES: tuple[ScopePatternRule, ...] = ()

# FREE-01 StoreKit and Premium API banned imports/dependencies are owned exclusively by
# `tools/repo check-graph` (Task 010 A1); REL-01 retains closed-repo name references only.
FREE_TIER_SOURCE_RULES: tuple[ScopePatternRule, ...] = (
    ScopePatternRule(
        label="closed unpolar-premium reference in free build (ADR-0058, ADR-0071)",
        pattern=re.compile(r"unpolar[-_]premium", re.IGNORECASE),
    ),
)


def _strip_c_comments(text: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        if match.lastgroup == "string":
            return match.group(0)
        return "\n" * match.group(0).count("\n")

    return C_COMMENT_OR_STRING_RE.sub(_replace, text)


def _read_repo_bytes(root: Path, rel_path: str, *, staged: bool) -> bytes | None:
    if staged:
        return read_staged_blobs_batch(root, [rel_path]).get(rel_path)
    target = root / rel_path
    return target.read_bytes() if target.is_file() else None


def _load_raw_registry(
    root: Path,
    *,
    staged: bool,
    registry_path: Path | None,
) -> tuple[bytes | None, list[str]]:
    if staged and registry_path is None:
        raw = _read_repo_bytes(root, REGISTRY_FILENAME, staged=True)
        if raw is None:
            return None, [f"REL-01: {REGISTRY_FILENAME} is missing from the git index"]
        return raw, []
    target = registry_path or (root / REGISTRY_FILENAME)
    if not target.is_file():
        return None, [f"REL-01: {REGISTRY_FILENAME} is missing"]
    return target.read_bytes(), []


def _check_raw_header_scope(raw_bytes: bytes) -> list[str]:
    try:
        loaded: Any = yaml.safe_load(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        return [f"REL-01: {REGISTRY_FILENAME} failed to parse ({exc})"]
    if not isinstance(loaded, dict):
        return [f"REL-01: {REGISTRY_FILENAME} must be a YAML mapping"]
    errors: list[str] = []
    tier = loaded.get("target_tier")
    if not isinstance(tier, str) or tier not in VALID_TIERS:
        errors.append(
            f"REL-01: {REGISTRY_FILENAME}: target_tier '{tier}' is not permitted in public free builds "
            "(expected 'Free'; closed Premium lives in unpolar-premium)"
        )
    release = loaded.get("target_release")
    if not isinstance(release, str) or release not in VALID_RELEASES:
        errors.append(f"REL-01: {REGISTRY_FILENAME}: invalid target_release '{release}' (expected R1..R6)")
    return errors


def _is_forbidden_training_path(mod_path: str) -> bool:
    parts = PurePosixPath(mod_path).parts
    return bool(parts) and parts[-1] in FORBIDDEN_TRAINING_MODULES


def _check_module_identities(registry: ModuleRegistry) -> list[str]:
    errors: list[str] = []
    target_rank = RELEASE_ORDER[registry.target_release]
    for mod in registry.modules:
        if mod.id in FORBIDDEN_TRAINING_MODULES or _is_forbidden_training_path(mod.path):
            errors.append(
                f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: training module '{mod.id}' "
                f"(path '{mod.path}') is forbidden in unpolar (ADR-0036)"
            )
        elif mod.id in FORBIDDEN_PREMIUM_MODULES or "premium" in mod.id.split("-"):
            errors.append(
                f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: closed Premium module '{mod.id}' "
                "is forbidden in free builds (ADR-0081, ADR-0071)"
            )
        elif mod.id in FORBIDDEN_COLLECTION_SYNC_MODULES:
            errors.append(
                f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: collection/sync/export module '{mod.id}' "
                "is forbidden in every release (ADR-0081)"
            )
        elif mod.id in FORBIDDEN_EXTERNAL_MODULES:
            errors.append(
                f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: external module '{mod.id}' "
                "lives outside unpolar (ADR-0037)"
            )
        if RELEASE_ORDER[mod.release] > target_rank and (mod.languages or mod.depends_on or mod.requirements):
            errors.append(
                f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: unreleased {mod.release} module "
                f"exceeds target_release '{registry.target_release}' and must remain an empty skeleton"
            )
    return errors


def _find_dependency_cycles(modules: tuple[ModuleEntry, ...]) -> list[str]:
    adj = {mod.id: mod.depends_on for mod in modules}
    state: dict[str, int] = {}
    errors: list[str] = []

    def _visit(node: str, trail: list[str]) -> None:
        state[node] = 1
        trail.append(node)
        for dep in adj.get(node, ()):
            if dep not in adj:
                continue
            dep_state = state.get(dep, 0)
            if dep_state == 1:
                cycle = " -> ".join([*trail[trail.index(dep) :], dep])
                errors.append(f"REL-01: {REGISTRY_FILENAME}: dependency cycle detected ({cycle})")
            elif dep_state == 0:
                _visit(dep, trail)
        trail.pop()
        state[node] = 2

    for mod in modules:
        if state.get(mod.id, 0) == 0:
            _visit(mod.id, [])
    return errors


def _check_module_dependencies(registry: ModuleRegistry) -> list[str]:
    module_by_id = {mod.id: mod for mod in registry.modules}
    target_rank = RELEASE_ORDER[registry.target_release]
    errors: list[str] = []
    for mod in registry.modules:
        for dep in mod.depends_on:
            if dep in FORBIDDEN_ALWAYS_MODULES or "premium" in dep.split("-"):
                errors.append(f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: forbidden dependency '{dep}'")
                continue
            if dep == mod.id:
                errors.append(f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: module cannot depend on itself")
                continue
            target_mod = module_by_id.get(dep)
            if target_mod is None:
                errors.append(f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: unknown dependency '{dep}'")
                continue
            if RELEASE_ORDER[target_mod.release] > target_rank:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: cannot depend on "
                    f"unreleased {target_mod.release} module '{dep}' under target_release "
                    f"'{registry.target_release}'"
                )
    errors.extend(_find_dependency_cycles(registry.modules))
    return errors


def _check_sites_scope(registry: ModuleRegistry) -> list[str]:
    target_rank = RELEASE_ORDER[registry.target_release]
    errors: list[str] = []
    for mod in registry.modules:
        for site in mod.sites:
            if "fixture" in site.id.lower():
                errors.append(
                    f"REL-01/SITE-01: {REGISTRY_FILENAME}:modules.{mod.id}: fixture site '{site.id}' "
                    "must remain a test input and never enter live sites"
                )
            elif RELEASE_ORDER[site.release] > target_rank:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: site '{site.id}' "
                    f"({site.release}) is not scheduled for {registry.target_release}"
                )
            elif site.release == "R1" and site.id not in R1_ALLOWED_SITES:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: site '{site.id}' is not bundled in R1 (ADR-0062)"
                )
    return errors


def _audit_manifest_json_for_fixture_leaks(raw_bytes: bytes, label: str) -> list[str]:
    try:
        manifest = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"REL-01/SITE-01: {label}: invalid JSON ({exc})"]
    if not isinstance(manifest, dict):
        return [f"REL-01/SITE-01: {label}: manifest must be a JSON object"]
    errors: list[str] = []
    raw_opt = manifest.get("optional_host_permissions")
    if raw_opt != ["https://*/*"]:
        errors.append(
            f"REL-01/SITE-01: {label}: optional_host_permissions must equal ['https://*/*'] (ADR-0098; got {raw_opt!r})"
        )
    for key in ("host_permissions", "optional_host_permissions"):
        raw_hosts = manifest.get(key)
        if isinstance(raw_hosts, list):
            for perm in raw_hosts:
                perm_str = str(perm)
                if perm_str == "<all_urls>" or FIXTURE_LEAK_HOST_RE.search(perm_str):
                    errors.append(f"REL-01/SITE-01: {label}: leaked fixture/broad permission '{perm_str}' in {key}")
    raw_cs = manifest.get("content_scripts")
    if isinstance(raw_cs, list):
        for entry in raw_cs:
            if not isinstance(entry, dict):
                continue
            for pat in entry.get("matches") or ():
                pat_str = str(pat)
                if pat_str == "<all_urls>" or FIXTURE_LEAK_HOST_RE.search(pat_str):
                    errors.append(f"REL-01/SITE-01: {label}: leaked fixture content_scripts match '{pat_str}'")
            for js_file in entry.get("js") or ():
                js_str = str(js_file)
                if Path(js_str).name in FIXTURE_RESOURCE_NAMES or "fixture" in js_str.lower():
                    errors.append(f"REL-01/SITE-01: {label}: leaked fixture resource '{js_str}'")
    return errors


def _audit_catalog_json_for_fixture_leaks(raw_bytes: bytes, label: str) -> list[str]:
    try:
        catalog = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"REL-01/SITE-01: {label}: invalid JSON ({exc})"]
    if not isinstance(catalog, dict):
        return [f"REL-01/SITE-01: {label}: catalog must be a JSON object"]
    errors: list[str] = []
    if catalog.get("testOnly") is True:
        errors.append(f"REL-01/SITE-01: {label}: testOnly fixture catalog leaked into production")
    for site in catalog.get("sites") or ():
        if not isinstance(site, dict):
            continue
        site_id = str(site.get("siteId") or site.get("id") or "")
        if "fixture" in site_id.lower() or site.get("testOnly") is True:
            errors.append(
                f"REL-01/SITE-01: {label}: leaked fixture site '{site_id or 'unknown'}' in production catalog"
            )
        for pat in site.get("matches") or ():
            pat_str = str(pat.get("pattern") if isinstance(pat, dict) else pat)
            if pat_str == "<all_urls>" or FIXTURE_LEAK_HOST_RE.search(pat_str):
                errors.append(f"REL-01/SITE-01: {label}: leaked fixture host '{pat_str}' in production catalog")
    return errors


def audit_release_candidate_for_fixture_leaks(candidate_dir: Path, *, label: str = "release-candidate") -> list[str]:
    """Reject any leaked fixture permission, route, catalog entry, or resource in a Release candidate."""
    if not candidate_dir.is_dir():
        return [f"REL-01: missing release candidate directory '{candidate_dir}'"]
    errors: list[str] = []
    for path in sorted(candidate_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(candidate_dir).as_posix()
        name = path.name
        if name in FIXTURE_RESOURCE_NAMES or "fixture" in name.lower():
            errors.append(f"REL-01/SITE-01: {label}: leaked fixture resource '{rel}' in Release candidate")
        if name == "manifest.json":
            errors.extend(_audit_manifest_json_for_fixture_leaks(path.read_bytes(), f"{label}/{rel}"))
        elif name == "catalog.json":
            errors.extend(_audit_catalog_json_for_fixture_leaks(path.read_bytes(), f"{label}/{rel}"))
    return errors


def _check_production_manifest_and_catalog(root: Path, *, staged: bool) -> list[str]:
    errors: list[str] = []
    manifest_bytes = _read_repo_bytes(root, PROD_MANIFEST_REL, staged=staged)
    if manifest_bytes is not None:
        errors.extend(_audit_manifest_json_for_fixture_leaks(manifest_bytes, PROD_MANIFEST_REL))
    catalog_bytes = _read_repo_bytes(root, PROD_SITE_CATALOG_REL, staged=staged)
    if catalog_bytes is not None:
        errors.extend(_audit_catalog_json_for_fixture_leaks(catalog_bytes, PROD_SITE_CATALOG_REL))
    return errors


def load_contract_requirement_sets(
    root: Path,
    *,
    staged: bool = False,
) -> tuple[ContractRequirementSets | None, list[str]]:
    """Derive R1, R2-Free-only, and training-only REQ sets from synced r1-delivery-contract.yaml."""
    raw = _read_repo_bytes(root, CONTRACT_REL, staged=staged)
    if raw is None:
        return None, []
    try:
        doc: Any = yaml.safe_load(raw.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        return None, [f"REL-01: {CONTRACT_REL} failed to parse ({exc})"]
    if not isinstance(doc, dict):
        return None, [f"REL-01: {CONTRACT_REL} must be a YAML mapping"]

    r1_items = [*(doc.get("r1_core_obligations") or ()), *(doc.get("r1_group_i_obligations") or ())]
    excluded = doc.get("excluded_r2_and_premium_obligations") or ()
    r1_allowed = frozenset(
        item["req_id"] for item in r1_items if isinstance(item, dict) and isinstance(item.get("req_id"), str)
    )
    training_only = (
        frozenset(
            item["req_id"]
            for item in excluded
            if isinstance(item, dict) and item.get("category") == "training" and isinstance(item.get("req_id"), str)
        )
        - r1_allowed
    )
    r2_free_only = (
        frozenset(
            item["req_id"]
            for item in excluded
            if isinstance(item, dict)
            and item.get("release") == "R2"
            and item.get("tier") == "Free"
            and isinstance(item.get("req_id"), str)
        )
        - r1_allowed
    )
    if not r1_allowed:
        return None, [f"REL-01: {CONTRACT_REL} defines no R1 requirement IDs"]
    min_release_by_req: dict[str, str] = {req: "R1" for req in r1_allowed}
    for item in excluded:
        if not isinstance(item, dict) or item.get("category") == "training":
            continue
        req_id = item.get("req_id")
        rel = item.get("release")
        if isinstance(req_id, str) and isinstance(rel, str) and rel in RELEASE_ORDER:
            prev = min_release_by_req.get(req_id)
            if prev is None or RELEASE_ORDER[rel] < RELEASE_ORDER[prev]:
                min_release_by_req[req_id] = rel
    return ContractRequirementSets(r1_allowed, r2_free_only, training_only, min_release_by_req), []


def _check_module_requirements_scope(
    root: Path,
    registry: ModuleRegistry,
    *,
    staged: bool,
) -> list[str]:
    has_reqs = any(mod.requirements for mod in registry.modules)
    contract_sets, contract_errs = load_contract_requirement_sets(root, staged=staged)
    if contract_errs:
        return contract_errs
    if not has_reqs:
        return []

    raw_docs02 = _read_repo_bytes(root, DOCS_02_REL, staged=staged)
    if raw_docs02 is None:
        return [f"REL-01: missing authoritative REQ table '{DOCS_02_REL}'"]
    defined_reqs = extract_defined_reqs(raw_docs02.decode("utf-8", errors="replace"))
    if not defined_reqs:
        return [f"REL-01: no REQ-* rows parsed from '{DOCS_02_REL}'"]

    errors: list[str] = []
    if contract_sets is None:
        errors.append(f"REL-01: missing delivery contract '{CONTRACT_REL}' to validate module requirements")
    for mod in registry.modules:
        for req in mod.requirements:
            if req not in defined_reqs:
                errors.append(f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: unknown requirement ID '{req}'")
                continue
            if contract_sets is None:
                continue
            if req in contract_sets.training_only:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: requirement '{req}' belongs to "
                    "the training repository and is forbidden in unpolar"
                )
            elif registry.target_release == "R1" and req not in contract_sets.r1_allowed:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: requirement '{req}' "
                    "is not scheduled for R1 (ADR-0055, ADR-0071)"
                )
            elif registry.target_release == "R2" and req not in (contract_sets.r1_allowed | contract_sets.r2_free_only):
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: requirement '{req}' "
                    "is not scheduled for Free R2 (ADR-0071)"
                )
            else:
                min_rel = contract_sets.min_release_by_req.get(req)
                if min_rel is None:
                    errors.append(
                        f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: requirement '{req}' "
                        "is not scheduled for a supported release"
                    )
                elif RELEASE_ORDER[min_rel] > RELEASE_ORDER[registry.target_release]:
                    errors.append(
                        f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: requirement '{req}' "
                        f"({min_rel}) is not scheduled for {registry.target_release}"
                    )
    return errors


def _is_scannable_source(rel_path: str) -> bool:
    if any(rel_path.startswith(prefix) for prefix in EXCLUDED_SOURCE_PREFIXES):
        return False
    suffix = Path(rel_path).suffix.lower()
    return suffix in C_STYLE_EXTS or suffix in MANIFEST_EXTS or suffix == ".py"


def _scan_text_for_rules(
    rel_path: str,
    text: str,
    rules: tuple[ScopePatternRule, ...],
) -> list[str]:
    suffix = Path(rel_path).suffix.lower()
    effective = _strip_c_comments(text) if suffix in C_STYLE_EXTS else text
    return [
        f"REL-01: {rel_path}: forbidden {rule.label}"
        for rule in rules
        if (rule.exts is None or suffix in rule.exts) and rule.pattern.search(effective) is not None
    ]


def _check_repo_tree_scope(
    root: Path,
    registry: ModuleRegistry,
    *,
    staged: bool,
) -> tuple[list[str], int]:
    paths = list_repo_files(root, staged=staged)
    target_rank = RELEASE_ORDER[registry.target_release]
    unreleased_mods = [mod for mod in registry.modules if RELEASE_ORDER[mod.release] > target_rank]
    errors: list[str] = []
    if not staged and (
        (root / FORBIDDEN_LOCAL_SITES_PREFIX).exists() or (root / FORBIDDEN_LOCAL_SITES_PREFIX).is_symlink()
    ):
        errors.append(
            f"REL-01: {FORBIDDEN_LOCAL_SITES_PREFIX}: local site plugin directory is forbidden in unpolar (ADR-0068)"
        )
    for rel in paths:
        if rel == FORBIDDEN_LOCAL_SITES_PREFIX or rel.startswith(f"{FORBIDDEN_LOCAL_SITES_PREFIX}/"):
            errors.append(f"REL-01: {rel}: local site plugin path is forbidden in unpolar (ADR-0068)")
        elif any(rel == bad or rel.startswith(f"{bad}/") for bad in FORBIDDEN_TRAINING_PATH_ROOTS):
            errors.append(f"REL-01: {rel}: training directory is forbidden in unpolar (ADR-0036)")
        for mod in unreleased_mods:
            rel_posix = PurePosixPath(rel)
            if (
                rel.startswith(f"{mod.path}/")
                and rel_posix.suffix.lower() not in SKELETON_ALLOWED_SUFFIXES
                and rel_posix.name not in SKELETON_ALLOWED_NAMES
            ):
                errors.append(
                    f"REL-01: {rel}: unreleased {mod.release} module '{mod.id}' must remain an empty skeleton"
                )

    rules = (
        *FREE_TIER_SOURCE_RULES,
        *ALWAYS_FORBIDDEN_SOURCE_RULES,
        *(PRE_R3_SOURCE_RULES if target_rank < RELEASE_ORDER["R3"] else ()),
    )
    scan_targets = [rel for rel in paths if _is_scannable_source(rel)]
    blobs = read_staged_blobs_batch(root, scan_targets) if staged else {}
    scanned = 0
    for rel in scan_targets:
        raw = (
            blobs.get(rel)
            if staged
            else ((root / rel).read_bytes() if (root / rel).is_file() and not (root / rel).is_symlink() else None)
        )
        if raw is None:
            continue
        scanned += 1
        errors.extend(_scan_text_for_rules(rel, raw.decode("utf-8", errors="replace"), rules))
    return errors, scanned


def validate_env_release_scope(
    registry: ModuleRegistry,
    *,
    env: Mapping[str, str] | None = None,
) -> list[str]:
    """Fail if UNPOLAR_RELEASE attempts to lower or alter protected registry target_release (REL-01)."""
    environ = os.environ if env is None else env
    raw_override = environ.get(ENV_RELEASE_VAR)
    if raw_override is None or not raw_override.strip():
        return []
    override = raw_override.strip()
    if override not in VALID_RELEASES:
        return [
            f"REL-01: {ENV_RELEASE_VAR}='{override}' is invalid and cannot alter protected "
            f"{REGISTRY_FILENAME} target_release='{registry.target_release}' "
            f"(target_tier='{registry.target_tier}')"
        ]
    if RELEASE_ORDER[override] < RELEASE_ORDER[registry.target_release]:
        return [
            f"REL-01: {ENV_RELEASE_VAR}='{override}' cannot lower protected "
            f"{REGISTRY_FILENAME} target_release='{registry.target_release}' "
            f"(target_tier='{registry.target_tier}'); update protected scope via POL-01 instead"
        ]
    if override != registry.target_release:
        return [
            f"REL-01: {ENV_RELEASE_VAR}='{override}' does not match protected "
            f"{REGISTRY_FILENAME} target_release='{registry.target_release}' "
            f"(target_tier='{registry.target_tier}'); environment overrides cannot alter protected scope"
        ]
    return []


def _format_missing_module_portions(
    mod_id: str,
    obligations_by_module: dict[str, list[str]],
) -> str:
    portions = obligations_by_module.get(mod_id, [])
    if portions:
        return "; ".join(portions)
    return MODULE_ROLE_PORTIONS.get(mod_id, f"R1 deliverable module '{mod_id}'")


def check_r1_release_completeness(
    root: Path,
    registry: ModuleRegistry,
    *,
    staged: bool = False,
) -> list[str]:
    """Verify final release mode rejects any missing required R1 module or bundled site (REL-01)."""
    raw = _read_repo_bytes(root, CONTRACT_REL, staged=staged)
    if raw is None:
        return [f"REL-01: release validation requires delivery contract '{CONTRACT_REL}'"]
    try:
        doc: Any = yaml.safe_load(raw.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        return [f"REL-01: {CONTRACT_REL} failed to parse ({exc})"]
    if not isinstance(doc, dict):
        return [f"REL-01: {CONTRACT_REL} must be a YAML mapping"]

    policy = doc.get("release_selection_policy")
    r1_policy = policy.get("r1_release") if isinstance(policy, dict) else None
    if not isinstance(r1_policy, dict):
        return [f"REL-01: {CONTRACT_REL} missing release_selection_policy.r1_release"]

    raw_req_mods = r1_policy.get("requires_complete_r1_modules")
    if not isinstance(raw_req_mods, list) or not raw_req_mods:
        return [f"REL-01: {CONTRACT_REL} missing requires_complete_r1_modules list"]

    obligations_by_module: dict[str, list[str]] = {}
    for section_key in ("r1_core_obligations", "r1_group_i_obligations"):
        for item in doc.get(section_key) or ():
            if not isinstance(item, dict):
                continue
            owner = item.get("owner_module")
            req_id = item.get("req_id")
            portion = item.get("portion")
            if isinstance(owner, str) and isinstance(req_id, str) and isinstance(portion, str):
                obligations_by_module.setdefault(owner, []).append(f"{req_id} ({portion})")

    target_rank = RELEASE_ORDER[registry.target_release]
    in_scope_by_id = {mod.id: mod for mod in registry.modules if RELEASE_ORDER[mod.release] <= target_rank}

    errors: list[str] = []
    for raw_mod in raw_req_mods:
        mod_id = str(raw_mod).strip()
        if not mod_id:
            continue
        if mod_id not in in_scope_by_id:
            portion_desc = _format_missing_module_portions(mod_id, obligations_by_module)
            errors.append(
                f"REL-01: final R1 release validation failed: missing required R1 module '{mod_id}' "
                f"(missing R1 portion: {portion_desc}); incomplete R1 cannot pass even when no work is selected"
            )

    raw_req_sites = r1_policy.get("requires_bundled_sites") or ()
    declared_sites = {
        site.id for mod in in_scope_by_id.values() for site in mod.sites if RELEASE_ORDER[site.release] <= target_rank
    }
    for raw_site in raw_req_sites:
        site_id = str(raw_site).strip()
        if site_id and site_id not in declared_sites:
            errors.append(
                f"REL-01: final R1 release validation failed: missing required R1 bundled site '{site_id}' "
                "(missing R1 portion: REQ-SITE-CHOICE (bundled plugins))"
            )
    return errors


def check_release_scope(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
    mode: ReleaseValidationMode = ReleaseValidationMode.FOUNDATION,
    payload: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> tuple[list[str], dict[str, Any]]:
    """Verify REL-01 release/tier scope on the module registry and repository files."""
    raw_bytes, load_errs = _load_raw_registry(root, staged=staged, registry_path=registry_path)
    if load_errs or raw_bytes is None:
        return load_errs, {
            "target_release": "",
            "target_tier": "",
            "modules": 0,
            "files_scanned": 0,
            "mode": mode.value,
        }

    header_errs = _check_raw_header_scope(raw_bytes)
    registry, parse_errs = parse_module_registry(raw_bytes, check_deps=False)
    if header_errs or registry is None:
        combined = header_errs if header_errs else parse_errs
        return combined, {"target_release": "", "target_tier": "", "modules": 0, "files_scanned": 0, "mode": mode.value}

    errors: list[str] = []
    errors.extend(validate_env_release_scope(registry, env=env))
    errors.extend(_check_module_identities(registry))
    errors.extend(_check_module_dependencies(registry))
    errors.extend(_check_sites_scope(registry))
    errors.extend(_check_production_manifest_and_catalog(root, staged=staged))
    errors.extend(_check_module_requirements_scope(root, registry, staged=staged))
    if mode is ReleaseValidationMode.RELEASE:
        errors.extend(check_r1_release_completeness(root, registry, staged=staged))
    if payload is not None:
        errors.extend(audit_release_candidate_for_fixture_leaks(payload))
    tree_errs, files_scanned = _check_repo_tree_scope(root, registry, staged=staged)
    errors.extend(tree_errs)
    return errors, {
        "target_release": registry.target_release,
        "target_tier": registry.target_tier,
        "modules": len(registry.modules),
        "files_scanned": files_scanned,
        "mode": mode.value,
    }
