"""Release and tier scope enforcement (REL-01; ADR-0036, ADR-0055, ADR-0058, ADR-0062, ADR-0063, ADR-0068, ADR-0071)."""

from __future__ import annotations

import re
from dataclasses import dataclass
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

CONTRACT_REL = "docs/architecture/specs/r1-delivery-contract.yaml"
FORBIDDEN_LOCAL_SITES_PREFIX = "features/content-filtering/sites"
R1_ALLOWED_SITES = frozenset({"x", "instagram"})
R1_DEFERRED_FREE_R2_MODULES = frozenset({"feedback-collection", "training-export", "device-sync"})
FORBIDDEN_TRAINING_MODULES = frozenset({"training", "local-training", "unpolar-training"})
FORBIDDEN_PREMIUM_MODULES = frozenset(
    {"unpolar-premium", "premium", "premium-billing", "premium-training", "premium-upload"}
)
FORBIDDEN_EXTERNAL_MODULES = frozenset({"decision-runtime"})
FORBIDDEN_ALWAYS_MODULES = (
    FORBIDDEN_TRAINING_MODULES | FORBIDDEN_PREMIUM_MODULES | FORBIDDEN_EXTERNAL_MODULES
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
    r'(?P<line_comment>//[^\n]*)'
    r'|(?P<block_comment>/\*[\s\S]*?\*/)'
    r'|(?P<string>"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`)'
)


@dataclass(frozen=True)
class ContractRequirementSets:
    """Requirement ID partitions derived from docs/architecture/specs/r1-delivery-contract.yaml."""

    r1_allowed: frozenset[str]
    r2_free_only: frozenset[str]
    training_only: frozenset[str]


@dataclass(frozen=True)
class ScopePatternRule:
    """One lexical REL-01 rule applied to first-party code or manifest files."""

    label: str
    pattern: re.Pattern[str]
    exts: frozenset[str] | None = None


R1_SOURCE_RULES: tuple[ScopePatternRule, ...] = (
    ScopePatternRule(
        label="CloudKit/iCloud entitlement (ADR-0063)",
        pattern=re.compile(
            r"\bCloudKit\b|\bCKContainer\b|"
            r"com\.apple\.developer\.(?:icloud-[a-z0-9-]+|ubiquity-kvstore-identifier)"
        ),
    ),
    ScopePatternRule(
        label="NLTagger redaction API in R1 app code (ADR-0055)",
        pattern=re.compile(r"\bNLTagger\b"),
        exts=APPLE_CODE_EXTS,
    ),
    ScopePatternRule(
        label="optional_host_permissions in R1 (SITE-01, ADR-0064)",
        pattern=re.compile(r"\boptional_host_permissions\b"),
        exts=MANIFEST_EXTS,
    ),
    ScopePatternRule(
        label="<all_urls> broad host permission (SITE-01)",
        pattern=re.compile(r"<all_urls>"),
        exts=MANIFEST_EXTS,
    ),
)

FREE_TIER_SOURCE_RULES: tuple[ScopePatternRule, ...] = (
    ScopePatternRule(
        label="StoreKit in free build (ADR-0058, ADR-0071, FREE-01)",
        pattern=re.compile(r"\bStoreKit\b"),
    ),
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
        errors.append(
            f"REL-01: {REGISTRY_FILENAME}: invalid target_release '{release}' (expected R1, R2, or R3)"
        )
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
                "is forbidden in free builds (ADR-0058, ADR-0071)"
            )
        elif mod.id in FORBIDDEN_EXTERNAL_MODULES:
            errors.append(
                f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: external module '{mod.id}' "
                "lives outside unpolar (ADR-0037)"
            )
        if mod.id in R1_DEFERRED_FREE_R2_MODULES and mod.release == "R1":
            errors.append(
                f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: '{mod.id}' is deferred to Free R2 "
                "and cannot declare release 'R1' (ADR-0055, ADR-0063, ADR-0071)"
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
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: forbidden dependency '{dep}'"
                )
                continue
            if registry.target_release == "R1" and dep in R1_DEFERRED_FREE_R2_MODULES:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: R1 module cannot depend on "
                    f"'{dep}' (deferred to Free R2; ADR-0055, ADR-0063, ADR-0071)"
                )
                continue
            if dep == mod.id:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: module cannot depend on itself"
                )
                continue
            target_mod = module_by_id.get(dep)
            if target_mod is None:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: unknown dependency '{dep}'"
                )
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
            if RELEASE_ORDER[site.release] > target_rank:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: site '{site.id}' "
                    f"({site.release}) is not scheduled for {registry.target_release}"
                )
            elif registry.target_release == "R1" and site.id not in R1_ALLOWED_SITES:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: site '{site.id}' "
                    "is not bundled in R1 (ADR-0062)"
                )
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
            if isinstance(item, dict)
            and item.get("category") == "training"
            and isinstance(item.get("req_id"), str)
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
    return ContractRequirementSets(r1_allowed, r2_free_only, training_only), []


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
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: unknown requirement ID '{req}'"
                )
                continue
            if contract_sets is None:
                continue
            if req in contract_sets.training_only:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: requirement '{req}' belongs to "
                    "the training repository / R3+ Premium and is forbidden in unpolar"
                )
            elif registry.target_release == "R1" and req not in contract_sets.r1_allowed:
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: requirement '{req}' "
                    "is not scheduled for R1 (ADR-0055, ADR-0071)"
                )
            elif registry.target_release == "R2" and req not in (
                contract_sets.r1_allowed | contract_sets.r2_free_only
            ):
                errors.append(
                    f"REL-01: {REGISTRY_FILENAME}:modules.{mod.id}: requirement '{req}' "
                    "is not scheduled for Free R2 (ADR-0071)"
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
    if not staged and ((root / FORBIDDEN_LOCAL_SITES_PREFIX).exists() or (root / FORBIDDEN_LOCAL_SITES_PREFIX).is_symlink()):
        errors.append(
            f"REL-01: {FORBIDDEN_LOCAL_SITES_PREFIX}: local site plugin directory is forbidden in unpolar (ADR-0068)"
        )
    for rel in paths:
        if rel == FORBIDDEN_LOCAL_SITES_PREFIX or rel.startswith(f"{FORBIDDEN_LOCAL_SITES_PREFIX}/"):
            errors.append(
                f"REL-01: {rel}: local site plugin path is forbidden in unpolar (ADR-0068)"
            )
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

    rules = (*FREE_TIER_SOURCE_RULES, *(R1_SOURCE_RULES if registry.target_release == "R1" else ()))
    scan_targets = [rel for rel in paths if _is_scannable_source(rel)]
    blobs = read_staged_blobs_batch(root, scan_targets) if staged else {}
    scanned = 0
    for rel in scan_targets:
        raw = blobs.get(rel) if staged else (
            (root / rel).read_bytes() if (root / rel).is_file() and not (root / rel).is_symlink() else None
        )
        if raw is None:
            continue
        scanned += 1
        errors.extend(_scan_text_for_rules(rel, raw.decode("utf-8", errors="replace"), rules))
    return errors, scanned


def check_release_scope(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
) -> tuple[list[str], dict[str, Any]]:
    """Verify REL-01 release/tier scope on the module registry and repository files."""
    raw_bytes, load_errs = _load_raw_registry(root, staged=staged, registry_path=registry_path)
    if load_errs or raw_bytes is None:
        return load_errs, {"target_release": "", "target_tier": "", "modules": 0, "files_scanned": 0}

    header_errs = _check_raw_header_scope(raw_bytes)
    registry, parse_errs = parse_module_registry(raw_bytes, check_deps=False)
    if header_errs or registry is None:
        combined = header_errs if header_errs else parse_errs
        return combined, {"target_release": "", "target_tier": "", "modules": 0, "files_scanned": 0}

    errors: list[str] = []
    errors.extend(_check_module_identities(registry))
    errors.extend(_check_module_dependencies(registry))
    errors.extend(_check_sites_scope(registry))
    errors.extend(_check_module_requirements_scope(root, registry, staged=staged))
    tree_errs, files_scanned = _check_repo_tree_scope(root, registry, staged=staged)
    errors.extend(tree_errs)
    return errors, {
        "target_release": registry.target_release,
        "target_tier": registry.target_tier,
        "modules": len(registry.modules),
        "files_scanned": files_scanned,
    }
