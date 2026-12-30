"""Site catalog and MV3 extension manifest generator and verifier (GEN-01, SITE-01, FILTER-02, Task 037)."""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from .git_ops import list_repo_files, read_staged_blobs_batch
from .ownership import REGISTRY_FILENAME, ModuleRegistry, SiteEntry, load_module_registry
from .pins import SITES_INSTALLED_REL, read_repo_text
from .psl import PublicSuffixList, load_bundled_psl
from .release_cut import RELEASE_ORDER
from .release_scope import FORBIDDEN_LOCAL_SITES_PREFIX, PROD_MANIFEST_REL, PROD_SITE_CATALOG_REL
from .source_lexers import lex_swift, lex_ts_js
from .web_extension import REQUIRED_MANIFEST_PERMISSIONS, REQUIRED_OPTIONAL_HOST_PERMISSIONS

SITE_ID_RE = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
ALLOWED_PLUGIN_KEYS = frozenset({"schema", "siteId", "name", "matches", "canonicalDomainAliases", "reads"})
REQUIRED_PLUGIN_KEYS = frozenset({"schema", "siteId", "name", "matches", "reads"})
FORBIDDEN_CATALOG_ACTIVATION_KEYS = frozenset(
    {"enabled", "active", "defaultOn", "defaultEnabled", "choice", "siteChoice", "status", "state"}
)
MAX_NAME_LENGTH = 60
MAX_READ_LENGTH = 64
REMOTE_SCRIPT_RE = re.compile(r"^(?:https?:|//|data:|blob:|javascript:)", re.IGNORECASE)
HANDWRITTEN_HOST_PATTERN_RE = re.compile(
    r"""(?:<all_urls>|https?://[a-z0-9*](?:[a-z0-9*-]{0,61}[a-z0-9*])?(?:\.[a-z0-9*](?:[a-z0-9*-]{0,61}[a-z0-9*])?)+/[^\s"'`]*\*[^\s"'`]*)""",
    re.IGNORECASE,
)
HARDCODED_SITE_HOST_LIST_RE = re.compile(
    r"""(?:\b(?:x\.com|twitter\.com|instagram\.com|youtube\.com)\b)""",
    re.IGNORECASE,
)
HARDCODED_SITE_ID_RE = re.compile(
    r"""(?:\bSiteId\(\s*["'](?:x|instagram)["']\s*\)|\bsiteId\s*[:=]\s*["'](?:x|instagram)["'])""",
)
GENERATED_MANIFEST_KEYS = frozenset({"host_permissions", "content_scripts"})
BASE_MANIFEST_KEY_ORDER: tuple[str, ...] = (
    "manifest_version",
    "default_locale",
    "name",
    "description",
    "version",
    "permissions",
    "optional_host_permissions",
    "background",
    "action",
    "icons",
)
ALLOWED_MANIFEST_KEYS = frozenset(BASE_MANIFEST_KEY_ORDER) | GENERATED_MANIFEST_KEYS
PRODUCTION_SCAN_PREFIXES: tuple[str, ...] = (
    "platform/web-extension/src/",
    "platform/apple/",
    "features/",
)
SCAN_CODE_EXTS: frozenset[str] = frozenset({".ts", ".tsx", ".mts", ".cts", ".js", ".swift"})
EXCLUDED_SCAN_DIR_SEGMENTS: frozenset[str] = frozenset({"tests", "test", "uitests", "fixtures", "legal"})
FIXTURE_PROBE_NAMES: frozenset[str] = frozenset(
    {
        "fixtureBridgeProbe.ts",
        "fixtureLifecycleBackground.ts",
        "fixtureLifecyclePopup.ts",
        "ProtectedStorageCanary.swift",
        "StoreQualificationCanary.swift",
    }
)


@dataclass(frozen=True)
class GeneratedSitesBundle:
    """Deterministic generated site catalog and MV3 extension manifest outputs."""

    catalog_doc: dict[str, Any]
    catalog_json: str
    manifest_doc: dict[str, Any]
    manifest_json: str
    site_ids: tuple[str, ...]


@dataclass(frozen=True)
class SitesGenResult:
    """Structured result for `tools/repo gen-sites`."""

    errors: tuple[str, ...]
    bundle: GeneratedSitesBundle | None
    summary: str

    @property
    def ok(self) -> bool:
        """Return True when zero GEN-01/SITE-01/FILTER-02 errors were found."""
        return not self.errors


def _strict_json_loads(raw_text: str, label: str) -> tuple[Any | None, list[str]]:
    duplicates: list[str] = []

    def _pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, value in pairs:
            if key in out:
                duplicates.append(key)
            out[key] = value
        return out

    try:
        parsed = json.loads(raw_text, object_pairs_hook=_pairs_hook)
    except json.JSONDecodeError as exc:
        return None, [f"SITE-01: {label}: invalid JSON ({exc})"]
    if duplicates:
        return None, [f"SITE-01: {label}: duplicate JSON key(s) {sorted(set(duplicates))}"]
    return parsed, []


def _is_valid_literal_host(host: str) -> bool:
    if not host or len(host) > 253 or "." not in host:
        return False
    if "*" in host or ":" in host or "@" in host or "/" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    labels = host.split(".")
    return len(labels) >= 2 and all(bool(HOST_LABEL_RE.match(label)) for label in labels)


def _parse_match_pattern(
    pattern: Any,
    idx: int,
    label: str,
    psl: PublicSuffixList,
) -> tuple[tuple[str, str] | None, list[str]]:
    """Validate one literal https match pattern and resolve its PSL RegistrableDomain."""
    if not isinstance(pattern, str) or not pattern:
        return None, [f"SITE-01: {label}: field 'matches[{idx}]' must be a non-empty string"]
    if not pattern.startswith("https://"):
        return None, [f"SITE-01: {label}: field 'matches[{idx}]' ('{pattern}') must use literal 'https://' scheme"]
    rest = pattern[len("https://") :]
    if "/" not in rest:
        return None, [f"SITE-01: {label}: field 'matches[{idx}]' ('{pattern}') must include a path starting with '/'"]
    host, path_tail = rest.split("/", 1)
    if not _is_valid_literal_host(host):
        return None, [
            f"SITE-01: {label}: field 'matches[{idx}]' ('{pattern}') has invalid literal lowercase host '{host}'"
        ]
    if any(ch.isspace() for ch in path_tail):
        return None, [f"SITE-01: {label}: field 'matches[{idx}]' ('{pattern}') path must not contain whitespace"]
    star_pos = path_tail.find("*")
    if star_pos != -1 and star_pos != len(path_tail) - 1:
        return None, [
            f"SITE-01: {label}: field 'matches[{idx}]' ('{pattern}') allows '*' only as the final path character"
        ]
    reg_domain = psl.registrable_domain(host)
    if reg_domain is None:
        return None, [
            f"SITE-01/FILTER-02: {label}: field 'matches[{idx}]' host '{host}' has no RegistrableDomain "
            "under the bundled Public Suffix List"
        ]
    return (host, reg_domain), []


def _validate_aliases(
    aliases: Any,
    matched_domains: set[str],
    label: str,
    psl: PublicSuffixList,
) -> tuple[dict[str, str], list[str]]:
    if not isinstance(aliases, dict):
        return {}, [f"SITE-01: {label}: field 'canonicalDomainAliases' must be a JSON object"]
    errors: list[str] = []
    parsed: dict[str, str] = {}
    keys = set(aliases.keys())
    for alias, canonical in sorted(aliases.items()):
        if not isinstance(alias, str) or not _is_valid_literal_host(alias) or psl.registrable_domain(alias) != alias:
            errors.append(
                f"SITE-01/FILTER-02: {label}: canonicalDomainAliases key '{alias}' must be a RegistrableDomain"
            )
            continue
        if (
            not isinstance(canonical, str)
            or not _is_valid_literal_host(canonical)
            or psl.registrable_domain(canonical) != canonical
        ):
            errors.append(
                f"SITE-01/FILTER-02: {label}: canonicalDomainAliases.{alias} target '{canonical}' "
                "must be a RegistrableDomain"
            )
            continue
        if alias == canonical:
            errors.append(f"SITE-01: {label}: canonicalDomainAliases.{alias} must map between distinct domains")
            continue
        if canonical in keys:
            errors.append(
                f"SITE-01: {label}: canonicalDomainAliases.{alias} must not chain through another alias '{canonical}'"
            )
            continue
        if alias not in matched_domains:
            errors.append(f"SITE-01: {label}: canonicalDomainAliases.{alias} is not covered by 'matches'")
            continue
        if canonical not in matched_domains:
            errors.append(
                f"SITE-01: {label}: canonicalDomainAliases.{alias} target '{canonical}' is not covered by 'matches'"
            )
            continue
        parsed[alias] = canonical
    return parsed, errors


def _validate_reads(reads: Any, label: str) -> tuple[list[str], list[str]]:
    if not isinstance(reads, list) or not reads:
        return [], [f"SITE-01: {label}: field 'reads' must be a non-empty array of strings"]
    errors: list[str] = []
    cleaned: list[str] = []
    seen: set[str] = set()
    for idx, entry in enumerate(reads):
        if not isinstance(entry, str) or not entry or entry != entry.strip() or len(entry) > MAX_READ_LENGTH:
            errors.append(
                f"SITE-01: {label}: field 'reads[{idx}]' must be a trimmed non-empty string (<= {MAX_READ_LENGTH} chars)"
            )
            continue
        if entry in seen:
            errors.append(f"SITE-01: {label}: field 'reads[{idx}]' duplicates '{entry}'")
            continue
        seen.add(entry)
        cleaned.append(entry)
    return cleaned, errors


def _parse_plugin_manifest(
    manifest_path: Path,
    *,
    expected_site_id: str,
    psl: PublicSuffixList,
    label: str,
) -> tuple[dict[str, Any] | None, list[str]]:
    if not manifest_path.is_file():
        return None, [f"SITE-01: {label}: missing plugin manifest for declared site '{expected_site_id}'"]
    data, json_errs = _strict_json_loads(manifest_path.read_text(encoding="utf-8"), label)
    if json_errs or not isinstance(data, dict):
        return None, json_errs or [f"SITE-01: {label}: root must be a JSON object"]

    errors: list[str] = []
    if "optional_host_permissions" in data:
        errors.append(f"SITE-01: {label}: field 'optional_host_permissions' is forbidden in R1")
    for key in sorted(set(data.keys()) - ALLOWED_PLUGIN_KEYS - {"optional_host_permissions"}):
        errors.append(f"SITE-01: {label}: unknown field '{key}'")
    for key in sorted(REQUIRED_PLUGIN_KEYS - set(data.keys())):
        errors.append(f"SITE-01: {label}: missing required field '{key}'")

    schema = data.get("schema")
    if not isinstance(schema, int) or isinstance(schema, bool) or schema != 1:
        errors.append(f"SITE-01: {label}: field 'schema' must be integer 1")

    site_id = data.get("siteId")
    if not isinstance(site_id, str) or not SITE_ID_RE.match(site_id):
        errors.append(f"SITE-01: {label}: field 'siteId' must match ^[a-z][a-z0-9-]{{0,31}}$")
    elif site_id != expected_site_id:
        errors.append(
            f"SITE-01: {label}: field 'siteId' ('{site_id}') does not match directory/registry id '{expected_site_id}'"
        )

    name = data.get("name")
    if not isinstance(name, str) or not name or name != name.strip() or len(name) > MAX_NAME_LENGTH:
        errors.append(f"SITE-01: {label}: field 'name' must be a trimmed non-empty string (<= {MAX_NAME_LENGTH} chars)")

    raw_matches = data.get("matches")
    parsed_patterns: list[tuple[str, str]] = []
    matched_domains: set[str] = set()
    if not isinstance(raw_matches, list) or not raw_matches:
        errors.append(f"SITE-01: {label}: field 'matches' must be a non-empty array")
    else:
        seen_patterns: set[str] = set()
        for idx, pat in enumerate(raw_matches):
            resolved, pat_errs = _parse_match_pattern(pat, idx, label, psl)
            errors.extend(pat_errs)
            if isinstance(pat, str):
                if pat in seen_patterns:
                    errors.append(f"SITE-01: {label}: field 'matches[{idx}]' duplicates '{pat}'")
                seen_patterns.add(pat)
                if resolved is not None:
                    _, reg_domain = resolved
                    parsed_patterns.append((pat, reg_domain))
                    matched_domains.add(reg_domain)

    aliases: dict[str, str] = {}
    if "canonicalDomainAliases" in data:
        aliases, alias_errs = _validate_aliases(data["canonicalDomainAliases"], matched_domains, label, psl)
        errors.extend(alias_errs)

    reads: list[str] = []
    if "reads" in data:
        reads, read_errs = _validate_reads(data["reads"], label)
        errors.extend(read_errs)

    if errors or not isinstance(site_id, str) or not isinstance(name, str):
        return None, errors

    catalog_entry: dict[str, Any] = {
        "siteId": site_id,
        "name": name,
        "matches": [
            {
                "pattern": pattern,
                "registrableDomain": reg_domain,
                "canonicalDomain": aliases.get(reg_domain, reg_domain),
            }
            for pattern, reg_domain in parsed_patterns
        ],
        "reads": reads,
    }
    return catalog_entry, []


def _patterns_overlap(first: str, second: str) -> bool:
    """Return True if two literal https://<host>/<path>[*] patterns can match the same URL."""
    h1, p1 = first[len("https://") :].split("/", 1)
    h2, p2 = second[len("https://") :].split("/", 1)
    if h1 != h2:
        return False
    w1, w2 = p1.endswith("*"), p2.endswith("*")
    b1 = p1[:-1] if w1 else p1
    b2 = p2[:-1] if w2 else p2
    if w1 and w2:
        return b1.startswith(b2) or b2.startswith(b1)
    if w1:
        return b2.startswith(b1)
    if w2:
        return b1.startswith(b2)
    return b1 == b2


def _active_registry_sites(registry: ModuleRegistry) -> tuple[SiteEntry, ...]:
    target_rank = RELEASE_ORDER[registry.target_release]
    out: list[SiteEntry] = []
    for mod in registry.modules:
        if mod.id != "content-filtering":
            continue
        for site in mod.sites:
            if RELEASE_ORDER[site.release] <= target_rank:
                out.append(site)
    return tuple(out)


def _all_registry_site_ids(registry: ModuleRegistry) -> frozenset[str]:
    return frozenset(site.id for mod in registry.modules for site in mod.sites)


def _check_plugin_directories(
    sites_pkg_dir: Path,
    all_declared_ids: frozenset[str],
) -> list[str]:
    """Fail on orphan plugin directories or duplicate plugin siteIds inside @unpolar/sites/plugins/."""
    plugins_dir = sites_pkg_dir / "plugins"
    if not plugins_dir.is_dir():
        return []

    errors: list[str] = []
    seen_site_ids: dict[str, str] = {}
    for entry in sorted(plugins_dir.iterdir()):
        if not entry.is_dir():
            continue
        manifest_path = entry / "plugin.json"
        if entry.name not in all_declared_ids:
            errors.append(
                f"SITE-01: plugins/{entry.name}: orphan plugin directory is not declared in '{REGISTRY_FILENAME}' content-filtering.sites"
            )
        if not manifest_path.is_file():
            errors.append(f"SITE-01: plugins/{entry.name}: missing required plugin.json manifest")
            continue
        parsed, errs = _strict_json_loads(
            manifest_path.read_text(encoding="utf-8"), f"plugins/{entry.name}/plugin.json"
        )
        if not errs and isinstance(parsed, dict) and isinstance(parsed.get("siteId"), str):
            sid = parsed["siteId"]
            if sid in seen_site_ids:
                errors.append(
                    f"SITE-01: plugins/{entry.name}/plugin.json: duplicate siteId '{sid}' "
                    f"(already declared in {seen_site_ids[sid]})"
                )
            else:
                seen_site_ids[sid] = f"plugins/{entry.name}/plugin.json"
    return errors


def _render_prettier_manifest_json(doc: dict[str, Any]) -> str:
    """Render manifest.json deterministically matching Prettier formatting."""
    lines: list[str] = ["{"]
    items = list(doc.items())
    for idx, (key, value) in enumerate(items):
        comma = "," if idx + 1 < len(items) else ""
        if key in ("permissions", "optional_host_permissions", "host_permissions") and isinstance(value, list):
            inline = json.dumps(value)
            if len(f'  "{key}": {inline}{comma}') <= 100:
                lines.append(f'  "{key}": {inline}{comma}')
                continue
        if key == "background" and isinstance(value, dict):
            scripts = json.dumps(value.get("scripts", []))
            persistent = json.dumps(value.get("persistent", False))
            lines.extend(
                [
                    f'  "{key}": {{',
                    f'    "scripts": {scripts},',
                    f'    "persistent": {persistent}',
                    f"  }}{comma}",
                ]
            )
            continue
        if key == "content_scripts" and isinstance(value, list):
            lines.append(f'  "{key}": [')
            for cs_idx, cs_entry in enumerate(value):
                cs_comma = "," if cs_idx + 1 < len(value) else ""
                lines.append("    {")
                cs_items = list(cs_entry.items())
                for f_idx, (f_key, f_val) in enumerate(cs_items):
                    f_comma = "," if f_idx + 1 < len(cs_items) else ""
                    inline_val = json.dumps(f_val)
                    if isinstance(f_val, list) and len(f'      "{f_key}": {inline_val}{f_comma}') <= 100:
                        lines.append(f'      "{f_key}": {inline_val}{f_comma}')
                    else:
                        dumped = json.dumps(f_val, indent=2).splitlines()
                        lines.append(f'      "{f_key}": {dumped[0]}')
                        for sub in dumped[1:-1]:
                            lines.append(f"      {sub}")
                        if len(dumped) > 1:
                            lines.append(f"      {dumped[-1]}{f_comma}")
                        else:
                            lines[-1] += f_comma
                lines.append(f"    }}{cs_comma}")
            lines.append(f"  ]{comma}")
            continue
        dumped = json.dumps(value, indent=2).splitlines()
        if len(dumped) == 1:
            lines.append(f'  "{key}": {dumped[0]}{comma}')
        else:
            lines.append(f'  "{key}": {dumped[0]}')
            for sub in dumped[1:-1]:
                lines.append(f"  {sub}")
            lines.append(f"  {dumped[-1]}{comma}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _validate_base_manifest_doc(base_manifest: dict[str, Any], label: str) -> list[str]:
    """Reject forbidden, unknown, or tampered base manifest fields before regenerating outputs (SITE-01)."""
    errors: list[str] = []
    if "optional_host_permissions" in base_manifest and list(
        base_manifest.get("optional_host_permissions") or []
    ) != list(REQUIRED_OPTIONAL_HOST_PERMISSIONS):
        errors.append(
            f"SITE-01/SITE-02: {label}: optional_host_permissions must equal "
            f"{list(REQUIRED_OPTIONAL_HOST_PERMISSIONS)} (ADR-0098)"
        )
    unknown_keys = sorted(key for key in base_manifest if key not in ALLOWED_MANIFEST_KEYS)
    if unknown_keys:
        errors.append(
            f"SITE-01: {label}: unsupported manifest key(s) {unknown_keys} outside allowed MV3 schema "
            "(never add host-bearing or unreviewed keys outside the generated site catalog)"
        )
    if "manifest_version" in base_manifest and base_manifest["manifest_version"] != 3:
        errors.append(f"SITE-01: {label}: manifest_version must be 3")
    if "permissions" in base_manifest and list(base_manifest.get("permissions") or []) != list(
        REQUIRED_MANIFEST_PERMISSIONS
    ):
        errors.append(f"SITE-01: {label}: permissions must equal {list(REQUIRED_MANIFEST_PERMISSIONS)}")
    if "background" in base_manifest and base_manifest["background"] != {
        "scripts": ["background.js"],
        "persistent": False,
    }:
        errors.append(f"SITE-01: {label}: background must be non-persistent MV3 scripts ['background.js']")
    return errors


def _build_manifest_doc(
    base_manifest: dict[str, Any],
    catalog_sites: list[dict[str, Any]],
) -> dict[str, Any]:
    """Assemble deterministic MV3 manifest from validated static base keys and derived catalog site scope."""
    ordered: dict[str, Any] = {}
    for key in BASE_MANIFEST_KEY_ORDER:
        if key in base_manifest:
            ordered[key] = base_manifest[key]

    ordered["manifest_version"] = 3
    ordered["permissions"] = list(REQUIRED_MANIFEST_PERMISSIONS)
    ordered["optional_host_permissions"] = list(REQUIRED_OPTIONAL_HOST_PERMISSIONS)
    ordered["background"] = {"scripts": ["background.js"], "persistent": False}

    if catalog_sites:
        all_hosts: list[str] = []
        seen_hosts: set[str] = set()
        content_scripts: list[dict[str, Any]] = []
        for site in catalog_sites:
            site_patterns = [entry["pattern"] for entry in site["matches"]]
            for pat in site_patterns:
                if pat not in seen_hosts:
                    seen_hosts.add(pat)
                    all_hosts.append(pat)
            content_scripts.append(
                {
                    "matches": site_patterns,
                    "js": [f"content-{site['siteId']}.js"],
                    "run_at": "document_idle",
                }
            )
        ordered["host_permissions"] = all_hosts
        ordered["content_scripts"] = content_scripts
    return ordered


def audit_manifest_against_catalog(
    manifest: dict[str, Any],
    catalog_doc: dict[str, Any],
    *,
    label: str = PROD_MANIFEST_REL,
) -> list[str]:
    """Audit MV3 manifest strictly against generated catalog scope (SITE-01, B5)."""
    errors: list[str] = []
    if manifest.get("manifest_version") != 3:
        errors.append(f"SITE-01: {label}: manifest_version must be 3")
    if list(manifest.get("permissions") or []) != list(REQUIRED_MANIFEST_PERMISSIONS):
        errors.append(f"SITE-01: {label}: permissions must equal {list(REQUIRED_MANIFEST_PERMISSIONS)}")
    if manifest.get("background") != {"scripts": ["background.js"], "persistent": False}:
        errors.append(f"SITE-01: {label}: background must be non-persistent MV3 scripts ['background.js']")
    if list(manifest.get("optional_host_permissions") or []) != list(REQUIRED_OPTIONAL_HOST_PERMISSIONS):
        errors.append(
            f"SITE-01/SITE-02: {label}: optional_host_permissions must equal "
            f"{list(REQUIRED_OPTIONAL_HOST_PERMISSIONS)} (ADR-0098)"
        )
    unknown_keys = sorted(key for key in manifest if key not in ALLOWED_MANIFEST_KEYS)
    if unknown_keys:
        errors.append(f"SITE-01: {label}: unsupported manifest key(s) {unknown_keys} outside allowed MV3 schema")

    allowed_hosts = {
        m["pattern"]
        for site in catalog_doc.get("sites") or ()
        if isinstance(site, dict)
        for m in site.get("matches") or ()
        if isinstance(m, dict) and isinstance(m.get("pattern"), str)
    }

    raw_hosts = manifest.get("host_permissions")
    if raw_hosts is not None:
        if not isinstance(raw_hosts, list):
            errors.append(f"SITE-01: {label}: host_permissions must be a list")
        else:
            for host in raw_hosts:
                host_str = str(host)
                if "<all_urls>" in host_str:
                    errors.append(f"SITE-01: {label}: forbidden '<all_urls>' in host_permissions")
                elif host_str not in allowed_hosts:
                    errors.append(f"SITE-01: {label}: undeclared host '{host_str}' outside site catalog")

    raw_scripts = manifest.get("content_scripts")
    if raw_scripts is not None:
        if not isinstance(raw_scripts, list):
            errors.append(f"SITE-01: {label}: content_scripts must be a list")
        else:
            for idx, entry in enumerate(raw_scripts):
                if not isinstance(entry, dict):
                    errors.append(f"SITE-01: {label}: content_scripts[{idx}] must be an object")
                    continue
                for pat in entry.get("matches") or ():
                    pat_str = str(pat)
                    if "<all_urls>" in pat_str or pat_str in ("*://*/*", "https://*/*", "http://*/*"):
                        errors.append(f"SITE-01: {label}: content_scripts[{idx}] matches every site ('{pat_str}')")
                    elif pat_str not in allowed_hosts:
                        errors.append(
                            f"SITE-01: {label}: content_scripts[{idx}] declares host '{pat_str}' outside site catalog"
                        )
                for js_entry in entry.get("js") or ():
                    js_str = str(js_entry).strip()
                    if (
                        not js_str
                        or REMOTE_SCRIPT_RE.match(js_str)
                        or js_str.startswith("/")
                        or ".." in js_str.split("/")
                    ):
                        errors.append(f"SITE-01: {label}: content_scripts[{idx}] loads non-bundle script '{js_str}'")
    return errors


def audit_catalog_document(
    catalog_doc: dict[str, Any],
    *,
    label: str = PROD_SITE_CATALOG_REL,
) -> list[str]:
    """Verify catalog carries scope only and zero activation-state/default fields (B4, SITE-01)."""
    errors: list[str] = []
    if catalog_doc.get("schema") != 1:
        errors.append(f"SITE-01: {label}: schema must be 1")
    sites = catalog_doc.get("sites")
    if not isinstance(sites, list):
        return [*errors, f"SITE-01: {label}: 'sites' must be a list"]
    for idx, site in enumerate(sites):
        if not isinstance(site, dict):
            errors.append(f"SITE-01: {label}: sites[{idx}] must be an object")
            continue
        bad_keys = sorted(set(site.keys()) & FORBIDDEN_CATALOG_ACTIVATION_KEYS)
        if bad_keys:
            errors.append(
                f"SITE-01: {label}: sites[{idx}] must declare scope only and carry no activation state/default ({bad_keys})"
            )
    return errors


def _strip_comments_for_scan(rel_path: str, text: str) -> str:
    suffix = Path(rel_path).suffix.lower()
    if suffix == ".swift":
        return lex_swift(text).code_with_strings
    if suffix in (".ts", ".tsx", ".mts", ".cts", ".js"):
        return lex_ts_js(text).code_with_strings
    return text


def _is_production_host_scan_target(rel_path: str) -> bool:
    if not any(rel_path.startswith(prefix) for prefix in PRODUCTION_SCAN_PREFIXES):
        return False
    posix = PurePosixPath(rel_path)
    if posix.suffix.lower() not in SCAN_CODE_EXTS:
        return False
    if posix.name in FIXTURE_PROBE_NAMES:
        return False
    return not any(part.lower() in EXCLUDED_SCAN_DIR_SEGMENTS for part in posix.parts[:-1])


def check_no_handwritten_site_hosts(root: Path, *, staged: bool = False) -> list[str]:
    """Scan extension and app production sources to ensure zero hand-written hosts or site lists (A1, SITE-01)."""
    candidates = [rel for rel in list_repo_files(root, staged=staged) if _is_production_host_scan_target(rel)]
    blobs = read_staged_blobs_batch(root, candidates) if staged else {}
    errors: list[str] = []
    for rel_path in candidates:
        if staged:
            raw = blobs.get(rel_path)
            if raw is None:
                continue
            text = raw.decode("utf-8", errors="replace")
        else:
            target = root / rel_path
            if not target.is_file() or target.is_symlink():
                continue
            text = target.read_text(encoding="utf-8", errors="replace")
        code = _strip_comments_for_scan(rel_path, text)
        for lineno, line in enumerate(code.splitlines(), start=1):
            host_hit = HANDWRITTEN_HOST_PATTERN_RE.search(line)
            if host_hit is not None:
                errors.append(
                    f"SITE-01: {rel_path}:{lineno}: hand-written site host/match pattern '{host_hit.group(0)}' "
                    f"forbidden outside generated '{PROD_SITE_CATALOG_REL}'"
                )
                continue
            domain_hit = HARDCODED_SITE_HOST_LIST_RE.search(line)
            if domain_hit is not None:
                errors.append(
                    f"SITE-01: {rel_path}:{lineno}: hand-written site host '{domain_hit.group(0)}' "
                    f"forbidden outside generated '{PROD_SITE_CATALOG_REL}'"
                )
                continue
            site_id_hit = HARDCODED_SITE_ID_RE.search(line)
            if site_id_hit is not None:
                errors.append(
                    f"SITE-01: {rel_path}:{lineno}: hand-written site identifier '{site_id_hit.group(0)}' "
                    f"forbidden outside generated '{PROD_SITE_CATALOG_REL}'"
                )
    return errors


def build_sites_bundle(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
    sites_package_dir: Path | None = None,
    base_manifest_path: Path | None = None,
) -> SitesGenResult:
    """Compute deterministic catalog.json and manifest.json from module registry + pinned @unpolar/sites."""
    if not staged and (
        (root / FORBIDDEN_LOCAL_SITES_PREFIX).exists() or (root / FORBIDDEN_LOCAL_SITES_PREFIX).is_symlink()
    ):
        return SitesGenResult(
            (f"SITE-01: {FORBIDDEN_LOCAL_SITES_PREFIX}: local site plugin directory is forbidden (ADR-0068)",),
            None,
            "",
        )

    registry, reg_errs = load_module_registry(root, staged=staged, registry_path=registry_path)
    if reg_errs or registry is None:
        return SitesGenResult(tuple(reg_errs), None, "")

    psl, psl_errs = load_bundled_psl(root, staged=staged)
    if psl_errs or psl is None:
        return SitesGenResult(tuple(psl_errs), None, "")

    declared_sites = _active_registry_sites(registry)
    pkg_dir = sites_package_dir if sites_package_dir is not None else (root / SITES_INSTALLED_REL)
    errors: list[str] = _check_plugin_directories(pkg_dir, _all_registry_site_ids(registry))

    catalog_sites: list[dict[str, Any]] = []
    seen_patterns: list[tuple[str, str]] = []
    for site in declared_sites:
        manifest_file = pkg_dir / "plugins" / site.id / "plugin.json"
        entry, entry_errs = _parse_plugin_manifest(
            manifest_file,
            expected_site_id=site.id,
            psl=psl,
            label=f"plugins/{site.id}/plugin.json",
        )
        errors.extend(entry_errs)
        if entry is None:
            continue
        for match_obj in entry["matches"]:
            pat = match_obj["pattern"]
            for other_site, other_pat in seen_patterns:
                if _patterns_overlap(pat, other_pat):
                    errors.append(
                        f"SITE-01: plugins/{site.id}/plugin.json: pattern '{pat}' overlaps "
                        f"site '{other_site}' pattern '{other_pat}'"
                    )
            seen_patterns.append((site.id, pat))
        catalog_sites.append(entry)

    base_label = _display_rel(root, PROD_MANIFEST_REL, base_manifest_path)
    base_raw = _read_target_text(root, PROD_MANIFEST_REL, base_manifest_path, staged=staged)
    if base_raw is None:
        errors.append(f"SITE-01: missing extension manifest '{base_label}'")
        return SitesGenResult(tuple(errors), None, "")

    base_doc, base_errs = _strict_json_loads(base_raw, base_label)
    if base_errs or not isinstance(base_doc, dict):
        errors.extend(base_errs or [f"SITE-01: {base_label}: root must be a JSON object"])
        return SitesGenResult(tuple(errors), None, "")
    errors.extend(_validate_base_manifest_doc(base_doc, base_label))

    if errors:
        return SitesGenResult(tuple(errors), None, "")

    catalog_doc: dict[str, Any] = {"schema": 1, "sites": catalog_sites}
    manifest_doc = _build_manifest_doc(base_doc, catalog_sites)

    catalog_json = json.dumps(catalog_doc, indent=2) + "\n"
    manifest_json = _render_prettier_manifest_json(manifest_doc)
    site_ids = tuple(entry["siteId"] for entry in catalog_sites)
    bundle = GeneratedSitesBundle(
        catalog_doc=catalog_doc,
        catalog_json=catalog_json,
        manifest_doc=manifest_doc,
        manifest_json=manifest_json,
        site_ids=site_ids,
    )
    return SitesGenResult((), bundle, f"GEN-01/SITE-01: sites OK (sites={list(site_ids)})")


def _display_rel(root: Path, default_rel: str, explicit: Path | None) -> str:
    if explicit is None:
        return default_rel
    return explicit.relative_to(root).as_posix() if explicit.is_relative_to(root) else explicit.as_posix()


def _read_target_text(root: Path, default_rel: str, explicit: Path | None, *, staged: bool) -> str | None:
    if explicit is not None:
        return explicit.read_text(encoding="utf-8", errors="replace") if explicit.is_file() else None
    return read_repo_text(root, default_rel, staged=staged)


def check_generated_sites(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
    sites_package_dir: Path | None = None,
    catalog_output: Path | None = None,
    manifest_output: Path | None = None,
    scan_sources: bool = True,
) -> SitesGenResult:
    """Verify committed catalog.json, manifest.json, and production sources against GEN-01/SITE-01."""
    built = build_sites_bundle(
        root,
        staged=staged,
        registry_path=registry_path,
        sites_package_dir=sites_package_dir,
        base_manifest_path=manifest_output,
    )
    if not built.ok or built.bundle is None:
        return built

    errors: list[str] = []
    cat_label = _display_rel(root, PROD_SITE_CATALOG_REL, catalog_output)
    man_label = _display_rel(root, PROD_MANIFEST_REL, manifest_output)

    actual_cat = _read_target_text(root, PROD_SITE_CATALOG_REL, catalog_output, staged=staged)
    if actual_cat is None:
        errors.append(f"GEN-01: missing generated site catalog '{cat_label}'; run 'make gen-sites'")
    else:
        cat_doc, cat_errs = _strict_json_loads(actual_cat, cat_label)
        errors.extend(cat_errs)
        if isinstance(cat_doc, dict):
            errors.extend(audit_catalog_document(cat_doc, label=cat_label))
        if actual_cat != built.bundle.catalog_json:
            errors.append(
                f"GEN-01: stale generated site catalog '{cat_label}' differs from 'tools/repo gen-sites'; run 'make gen-sites'"
            )

    actual_man = _read_target_text(root, PROD_MANIFEST_REL, manifest_output, staged=staged)
    if actual_man is None:
        errors.append(f"GEN-01: missing extension manifest '{man_label}'; run 'make gen-sites'")
    else:
        man_doc, man_errs = _strict_json_loads(actual_man, man_label)
        errors.extend(man_errs)
        if isinstance(man_doc, dict):
            errors.extend(audit_manifest_against_catalog(man_doc, built.bundle.catalog_doc, label=man_label))
        if actual_man != built.bundle.manifest_json:
            errors.append(
                f"GEN-01: stale generated manifest '{man_label}' differs from 'tools/repo gen-sites'; run 'make gen-sites'"
            )

    if scan_sources:
        errors.extend(check_no_handwritten_site_hosts(root, staged=staged))

    if errors:
        return SitesGenResult(tuple(errors), built.bundle, "")
    return SitesGenResult(
        (),
        built.bundle,
        f"GEN-01/SITE-01: sites OK (sites={len(built.bundle.site_ids)}, catalog={cat_label}, manifest={man_label})",
    )


def write_generated_sites(
    root: Path,
    *,
    registry_path: Path | None = None,
    sites_package_dir: Path | None = None,
    catalog_output: Path | None = None,
    manifest_output: Path | None = None,
) -> SitesGenResult:
    """Generate and write shared/contracts/sites/catalog.json and platform/web-extension/manifest.json."""
    built = build_sites_bundle(
        root,
        staged=False,
        registry_path=registry_path,
        sites_package_dir=sites_package_dir,
        base_manifest_path=manifest_output,
    )
    if not built.ok or built.bundle is None:
        return built

    cat_path = catalog_output or (root / PROD_SITE_CATALOG_REL)
    man_path = manifest_output or (root / PROD_MANIFEST_REL)
    cat_path.parent.mkdir(parents=True, exist_ok=True)
    man_path.parent.mkdir(parents=True, exist_ok=True)
    cat_path.write_text(built.bundle.catalog_json, encoding="utf-8")
    man_path.write_text(built.bundle.manifest_json, encoding="utf-8")
    return SitesGenResult(
        (),
        built.bundle,
        f"GEN-01/SITE-01: generated sites (sites={len(built.bundle.site_ids)}, catalog={cat_path.name}, manifest={man_path.name})",
    )


def configure_gen_sites_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo gen-sites`."""
    parser.add_argument("--check", action="store_true", help="Verify generated catalog and manifest without writing")
    parser.add_argument(
        "--staged", action="store_true", help="Read registry, catalog, manifest, and sources from git index"
    )
    parser.add_argument("--registry", type=Path, default=None, help="Override module registry path")
    parser.add_argument("--sites-package-dir", type=Path, default=None, help="Override installed @unpolar/sites dir")
    parser.add_argument("--catalog-out", type=Path, default=None, help="Override catalog.json output path")
    parser.add_argument("--manifest-out", type=Path, default=None, help="Override manifest.json output path")
    parser.add_argument(
        "--no-source-scan", action="store_true", help="Skip production source scan (fixture output checks)"
    )


def run_gen_sites_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo gen-sites` from CLI arguments."""

    def _opt(raw: Path | None) -> Path | None:
        if raw is None:
            return None
        return raw if raw.is_absolute() else (root / raw)

    if args.check:
        res = check_generated_sites(
            root,
            staged=args.staged,
            registry_path=_opt(args.registry),
            sites_package_dir=_opt(args.sites_package_dir),
            catalog_output=_opt(args.catalog_out),
            manifest_output=_opt(args.manifest_out),
            scan_sources=not args.no_source_scan,
        )
    else:
        res = write_generated_sites(
            root,
            registry_path=_opt(args.registry),
            sites_package_dir=_opt(args.sites_package_dir),
            catalog_output=_opt(args.catalog_out),
            manifest_output=_opt(args.manifest_out),
        )
    if not res.ok:
        for err in res.errors:
            print(err, file=sys.stderr)
        return 1
    print(res.summary)
    return 0
