"""Authoritative import-graph (DEP-01) and free-tier dependency boundary (FREE-01) gate (Task 010)."""

from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from .git_ops import list_index_modes, list_repo_files, normalize_rel_path, read_staged_blobs_batch
from .ownership import (
    REGISTRY_FILENAME,
    ModuleEntry,
    ModuleRegistry,
    OwnerKind,
    classify_path,
    load_module_registry,
)
from .source_lexers import (
    is_vendored_or_generated,
    lex_swift,
    lex_ts_js,
    load_gitattributes,
    parse_python_source,
)

PROJECT_YML_REL = "project.yml"
PACKAGE_SWIFT_REL = "Package.swift"
SYMLINK_MODE = "120000"

FEATURE_LAYERS = ("Domain", "Application", "Adapters", "UI", "Composition")
FEATURE_LAYER_SET = frozenset(FEATURE_LAYERS)
ALLOWED_DECISIONKIT_DOMAIN = frozenset({"DecisionContract", "ModelAdmission"})
ALLOWED_DECISIONKIT_SHELL = frozenset({"DecisionKit", "BasalRuntime", "ModelPreparation"})
ALL_DECISIONKIT_MODULES = ALLOWED_DECISIONKIT_DOMAIN | ALLOWED_DECISIONKIT_SHELL

APPROVED_APPLE_SYSTEM_MODULES = frozenset(
    {
        "Accelerate",
        "AppKit",
        "CDispatch",
        "Combine",
        "CoreFoundation",
        "CoreGraphics",
        "CoreServices",
        "CryptoKit",
        "Darwin",
        "Dispatch",
        "Foundation",
        "Metal",
        "MetalKit",
        "MetricKit",
        "OSLog",
        "QuartzCore",
        "SafariServices",
        "Security",
        "Swift",
        "SwiftUI",
        "Testing",
        "UIKit",
        "UniformTypeIdentifiers",
        "XCTest",
        "os",
    }
)
APPROVED_SWIFT_TEST_EXTERNAL_MODULES = frozenset({"Network", "PropertyBased", "WebKit"})
APPROVED_TS_EXTERNAL_PACKAGES = frozenset({"@unpolar/sites", "@unpolar/sites-contract", "vitest", "fast-check"})
APPROVED_TS_TEST_NODE_BUILTINS = frozenset({"node:fs", "node:path", "node:url"})
FORBIDDEN_SWIFT_PACKAGE_SINGLE_TOKENS = frozenset({"training", "export", "cloudkit", "premium"})
FORBIDDEN_SWIFT_PACKAGE_PAIR_TOKENS = (("cloud", "kit"), ("device", "sync"), ("feedback", "collection"))
FORBIDDEN_TOOLING_YAML_MODULES = frozenset({"ruamel", "strictyaml", "oyaml", "yamlcore", "pyaml"})
FORBIDDEN_TOOLING_ML_MODULES = frozenset(
    {
        "accelerate",
        "bitsandbytes",
        "coremltools",
        "datasets",
        "deepspeed",
        "gguf",
        "jax",
        "keras",
        "llama_cpp",
        "mlx",
        "mlx_lm",
        "numpy",
        "onnx",
        "onnxruntime",
        "peft",
        "scikit_learn",
        "scipy",
        "sentencepiece",
        "sklearn",
        "tensorflow",
        "torch",
        "transformers",
        "trl",
    }
)

FREE_01_IMPORT_RE = re.compile(
    r"(?:^StoreKit2?$|unpolar[-_.]?premium|^@unpolar/premium(?:$|/)|"
    r"^Premium(?:API|Billing|Client|Entitlement|Provider|Service|Training|Upload)?\w*$|"
    r"^premium[-_](?:api|billing|client|entitlement|provider|service|training|upload)\b)",
    re.IGNORECASE,
)

SWIFT_IMPORT_RE = re.compile(
    r"(?:^|[;{}])[ \t]*(?:@[A-Za-z_]\w*(?:\([^)]*\))?\s+)*"
    r"(?:(?:public|package|internal|fileprivate|private)\s+)?import\s+"
    r"(?:(?:typealias|struct|class|enum|protocol|let|var|func|actor)\s+)?(`?[A-Za-z_]\w*`?)",
    re.MULTILINE,
)
TS_SIDE_EFFECT_IMPORT_RE = re.compile(
    r"""(?:^|[;{}\n])[ \t]*import\s*["']([^"'\n]+)["']""",
    re.MULTILINE,
)
TS_FROM_IMPORT_RE = re.compile(
    r"""(?:^|[;{}\n])[ \t]*(?:import|export)(?:\s+type\b)?"""
    r"""(?:\s*\*(?:\s+as\s+[A-Za-z_$][\w$]*)?|"""
    r"""\s+[A-Za-z_$][\w$]*(?:\s*,\s*(?:\{[^}]*\}|\*\s+as\s+[A-Za-z_$][\w$]*))?|"""
    r"""\s*\{[^}]*\})\s*from\s*["']([^"'\n]+)["']""",
    re.MULTILINE,
)
TS_DYNAMIC_IMPORT_RE = re.compile(r"""(?<!\.)\b(?:import|require)\s*\(\s*([^)]+?)\s*\)""")
STRING_LITERAL_RE = re.compile(r"""^["']([^"'\n]+)["']$""")


@dataclass(frozen=True)
class GraphCheckReport:
    """Deterministic result of running DEP-01 and FREE-01 checks via tools/repo check-graph."""

    errors: tuple[str, ...]
    modules_checked: int
    files_scanned: int
    tooling_files_scanned: int

    @property
    def ok(self) -> bool:
        """Return True when zero DEP-01/FREE-01 errors were found."""
        return not self.errors


@dataclass(frozen=True)
class SourceRef:
    """Resolved module and optional feature layer for a source file or import target."""

    module_id: str
    layer: str | None


def module_id_to_pascal(module_id: str) -> str:
    return "".join(part.capitalize() for part in module_id.split("-") if part)


def _is_free_01_banned(name: str) -> bool:
    cleaned = name.strip().strip("`").strip("\"'")
    if not cleaned:
        return False
    if FREE_01_IMPORT_RE.search(cleaned):
        return True
    first = cleaned.split("/", 1)[0].split(".", 1)[0]
    if FREE_01_IMPORT_RE.search(first):
        return True
    return cleaned.startswith("@unpolar/") and "premium" in cleaned.lower()


def _detect_layer_from_path(rel_path: str, mod: ModuleEntry) -> str | None:
    if mod.kind != "feature":
        return None
    norm = normalize_rel_path(rel_path)
    prefix = f"{mod.path}/"
    if not norm.startswith(prefix):
        return None
    parts = PurePosixPath(norm[len(prefix) :]).parts
    for idx, part in enumerate(parts):
        candidate = PurePosixPath(part).stem if idx == len(parts) - 1 and PurePosixPath(part).suffix else part
        if candidate in FEATURE_LAYER_SET:
            return candidate
        if candidate == "Tests" or candidate == "test":
            return "Tests"
    return None


def _is_test_path(rel_path: str) -> bool:
    parts = [p.lower() for p in PurePosixPath(rel_path).parts]
    if any(seg in ("tests", "test", "uitests", "__tests__") for seg in parts):
        return True
    name = parts[-1] if parts else ""
    return name.endswith(("tests.swift", ".test.ts", ".spec.ts", ".test.tsx", ".spec.tsx")) or (
        name.startswith("test_") and name.endswith(".py")
    )


def _check_declared_edge_kind_policy(src: ModuleEntry, dst: ModuleEntry) -> str | None:
    edge = f"{src.id} -> {dst.id}"
    if dst.kind == "perf":
        return f"DEP-01: {REGISTRY_FILENAME}: forbidden edge '{edge}' (nothing may depend on perf)"
    if src.kind == "docs":
        if src.id == "website" and dst.id == "tokens":
            return None
        return f"DEP-01: {REGISTRY_FILENAME}: forbidden edge '{edge}' (kind 'docs' cannot declare code deps)"
    if dst.kind == "docs":
        return f"DEP-01: {REGISTRY_FILENAME}: forbidden edge '{edge}' (code modules cannot depend on docs)"
    if dst.kind == "platform":
        if dst.id == "platform-apple" and src.id in ("platform-apple-ios", "platform-apple-macos"):
            return None
        return (
            f"DEP-01: {REGISTRY_FILENAME}: forbidden edge '{edge}' "
            "(only platform-apple-ios/macos may depend on platform-apple)"
        )
    if src.kind == "shared" and dst.kind != "shared":
        return f"DEP-01: {REGISTRY_FILENAME}: forbidden edge '{edge}' (shared/* may depend only on shared/*)"
    if src.id in ("platform-apple-ios", "platform-apple-macos") and dst.id != "platform-apple":
        return f"DEP-01: {REGISTRY_FILENAME}: forbidden edge '{edge}' ({src.id} may depend only on platform-apple)"
    return None


def _find_cycles_in_graph(adj: dict[str, list[str]], label: str) -> list[str]:
    state: dict[str, int] = {}
    errors: list[str] = []
    seen_cycles: set[tuple[str, ...]] = set()

    def _visit(node: str, stack: list[str]) -> None:
        state[node] = 1
        stack.append(node)
        for nxt in sorted(set(adj.get(node, []))):
            if nxt not in adj:
                continue
            st = state.get(nxt, 0)
            if st == 1:
                cycle_nodes = stack[stack.index(nxt) :]
                canon = tuple(cycle_nodes)
                if canon not in seen_cycles:
                    seen_cycles.add(canon)
                    cycle_str = " -> ".join([*cycle_nodes, nxt])
                    errors.append(f"DEP-01: {label}: dependency cycle detected ({cycle_str})")
            elif st == 0:
                _visit(nxt, stack)
        stack.pop()
        state[node] = 2

    for node in sorted(adj):
        if state.get(node, 0) == 0:
            _visit(node, [])
    return errors


def _validate_layer_edge(
    src_mod: ModuleEntry,
    src_layer: str | None,
    dst_mod: ModuleEntry,
    dst_layer: str | None,
    *,
    rel_path: str,
    lineno: int,
    raw_import: str,
    is_test: bool,
) -> str | None:
    edge_desc = f"{src_mod.id}.{src_layer or '*'} -> {dst_mod.id}.{dst_layer or '*'} ({raw_import})"

    if src_mod.id == dst_mod.id:
        if is_test or src_layer in (None, "Composition", "Tests") or dst_layer is None:
            return None
        if src_layer == "Domain" and dst_layer != "Domain":
            return f"DEP-01: {rel_path}:{lineno}: forbidden same-feature edge {edge_desc} (Domain cannot import {dst_layer})"
        if src_layer == "Application" and dst_layer not in ("Domain", "Application"):
            return f"DEP-01: {rel_path}:{lineno}: forbidden same-feature edge {edge_desc} (Application may import Domain only)"
        if src_layer in ("Adapters", "UI") and dst_layer not in ("Domain", "Application", src_layer):
            return (
                f"DEP-01: {rel_path}:{lineno}: forbidden same-feature edge {edge_desc} "
                f"({src_layer} cannot import {dst_layer})"
            )
        return None

    if dst_mod.id not in src_mod.depends_on:
        return (
            f"DEP-01: {rel_path}:{lineno}: undeclared cross-module edge {edge_desc} "
            f"(not listed in {src_mod.id}.depends_on)"
        )

    kind_err = _check_declared_edge_kind_policy(src_mod, dst_mod)
    if kind_err is not None:
        return f"DEP-01: {rel_path}:{lineno}: forbidden edge {edge_desc}"

    if src_mod.kind == "feature" and dst_mod.kind == "feature":
        if src_layer == "Composition":
            return (
                f"DEP-01: {rel_path}:{lineno}: forbidden edge {edge_desc} "
                "(Composition may import only its own feature's layers)"
            )
        if dst_layer != "Domain":
            return (
                f"DEP-01: {rel_path}:{lineno}: forbidden cross-feature layer edge {edge_desc} "
                "(features may import only a declared dependency's Domain layer)"
            )
        return None

    if src_mod.kind in ("platform", "perf") and dst_mod.kind == "feature" and dst_layer != "Composition":
        return (
            f"DEP-01: {rel_path}:{lineno}: forbidden edge {edge_desc} "
            f"({src_mod.kind} may import a feature only through its Composition layer)"
        )
    return None


def _build_swift_target_map(registry: ModuleRegistry) -> dict[str, SourceRef]:
    mapping: dict[str, SourceRef] = {}
    for mod in registry.modules:
        pascal = module_id_to_pascal(mod.id)
        if mod.kind == "feature":
            for layer in FEATURE_LAYERS:
                mapping[f"{pascal}{layer}"] = SourceRef(mod.id, layer)
            mapping[pascal] = SourceRef(mod.id, None)
        else:
            mapping[pascal] = SourceRef(mod.id, None)
    return mapping


def _load_project_yml_info(
    blobs: dict[str, bytes],
    registry: ModuleRegistry,
) -> tuple[dict[str, str], list[str]]:
    """Parse project.yml target module names -> owning module_id and check FREE-01 bans."""
    raw = blobs.get(PROJECT_YML_REL)
    if raw is None:
        return {}, []
    try:
        doc = yaml.safe_load(raw.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        return {}, [f"DEP-01: {PROJECT_YML_REL}: failed to parse ({exc})"]
    if not isinstance(doc, dict):
        return {}, [f"DEP-01: {PROJECT_YML_REL}: root must be a YAML mapping"]

    target_owners: dict[str, str] = {}
    errors: list[str] = []
    packages = doc.get("packages", {})
    if isinstance(packages, dict):
        for pkg_name, pkg_cfg in packages.items():
            pkg_url = str(pkg_cfg.get("url", "")) if isinstance(pkg_cfg, dict) else ""
            if _is_free_01_banned(str(pkg_name)) or _is_free_01_banned(pkg_url):
                errors.append(f"FREE-01: {PROJECT_YML_REL}: forbidden StoreKit/Premium package '{pkg_name}'")

    targets = doc.get("targets", {})
    if not isinstance(targets, dict):
        return target_owners, errors
    for target_name, cfg in targets.items():
        if not isinstance(cfg, dict):
            continue
        owner_mod = _infer_target_owner_module(cfg, registry)
        if owner_mod is not None:
            target_owners[str(target_name)] = owner_mod
            settings = cfg.get("settings", {})
            base_settings = settings.get("base", {}) if isinstance(settings, dict) else {}
            prod_mod = base_settings.get("PRODUCT_MODULE_NAME") if isinstance(base_settings, dict) else None
            if isinstance(prod_mod, str) and prod_mod.strip():
                target_owners[prod_mod.strip()] = owner_mod
        for dep in cfg.get("dependencies", []) or []:
            if not isinstance(dep, dict):
                continue
            for key in ("sdk", "framework", "package", "product", "target"):
                val = dep.get(key)
                if isinstance(val, str) and _is_free_01_banned(val.removesuffix(".framework")):
                    errors.append(f"FREE-01: {PROJECT_YML_REL}: target '{target_name}' depends on forbidden '{val}'")
    return target_owners, errors


def _infer_target_owner_module(cfg: dict[str, Any], registry: ModuleRegistry) -> str | None:
    sources = cfg.get("sources", [])
    if not isinstance(sources, list):
        return None
    for entry in sources:
        raw_path = entry.get("path") if isinstance(entry, dict) else entry
        if not isinstance(raw_path, str) or not raw_path.strip():
            continue
        cls, err = classify_path(raw_path.strip(), registry)
        if err is None and cls is not None and cls.owner_kind is OwnerKind.MODULE and cls.module_id:
            return cls.module_id
    return None


def _check_decisionkit_import(
    src_mod: ModuleEntry,
    src_layer: str | None,
    imported: str,
    rel_path: str,
    lineno: int,
) -> str | None:
    if src_mod.id != "model-management":
        return f"DEP-01: {rel_path}:{lineno}: only 'model-management' may import '{imported}' (found in '{src_mod.id}')"
    if src_layer not in ("Adapters", "Composition", "Tests", None) and imported not in ALLOWED_DECISIONKIT_DOMAIN:
        return (
            f"DEP-01: {rel_path}:{lineno}: model-management.{src_layer} may import only "
            f"{sorted(ALLOWED_DECISIONKIT_DOMAIN)}, not '{imported}'"
        )
    return None


def _check_swift_file_imports(
    rel_path: str,
    text: str,
    src_mod: ModuleEntry,
    module_by_id: dict[str, ModuleEntry],
    swift_targets: dict[str, SourceRef],
    project_targets: dict[str, str],
    observed_mod_adj: dict[str, list[str]],
) -> list[str]:
    lexed = lex_swift(text)
    if lexed.syntax_error is not None:
        return [f"DEP-01: {rel_path}: malformed Swift source ({lexed.syntax_error})"]

    errors: list[str] = []
    src_layer = _detect_layer_from_path(rel_path, src_mod)
    is_test = _is_test_path(rel_path)

    for match in SWIFT_IMPORT_RE.finditer(lexed.code):
        imported = match.group(1).strip("`")
        lineno = lexed.code.count("\n", 0, match.start(1)) + 1
        if _is_free_01_banned(imported):
            errors.append(f"FREE-01: {rel_path}:{lineno}: forbidden StoreKit/Premium import '{imported}'")
            continue
        if imported in APPROVED_APPLE_SYSTEM_MODULES:
            continue
        if imported in APPROVED_SWIFT_TEST_EXTERNAL_MODULES:
            if not is_test:
                errors.append(
                    f"DEP-01: {rel_path}:{lineno}: test-only Swift module '{imported}' "
                    "cannot be imported by production code"
                )
            continue
        if imported in ALL_DECISIONKIT_MODULES:
            dk_err = _check_decisionkit_import(src_mod, src_layer, imported, rel_path, lineno)
            if dk_err is not None:
                errors.append(dk_err)
            continue
        target_ref = swift_targets.get(imported)
        if target_ref is None and imported in project_targets:
            target_ref = SourceRef(project_targets[imported], None)
        if target_ref is None:
            errors.append(
                f"DEP-01: {rel_path}:{lineno}: unresolved Swift import '{imported}' "
                "(not an approved Apple SDK or registered module target)"
            )
            continue
        dst_mod = module_by_id[target_ref.module_id]
        if dst_mod.id != src_mod.id:
            observed_mod_adj[src_mod.id].append(dst_mod.id)
        edge_err = _validate_layer_edge(
            src_mod,
            src_layer,
            dst_mod,
            target_ref.layer,
            rel_path=rel_path,
            lineno=lineno,
            raw_import=imported,
            is_test=is_test,
        )
        if edge_err is not None:
            errors.append(edge_err)
    return errors


def _resolve_ts_specifier(
    rel_path: str,
    specifier: str,
    registry: ModuleRegistry,
    module_by_id: dict[str, ModuleEntry],
    *,
    is_test: bool,
) -> tuple[SourceRef | None, str | None]:
    if specifier in APPROVED_TS_EXTERNAL_PACKAGES or any(
        specifier.startswith(f"{pkg}/") for pkg in APPROVED_TS_EXTERNAL_PACKAGES
    ):
        return None, None
    if is_test and specifier in APPROVED_TS_TEST_NODE_BUILTINS:
        return None, None
    if specifier.startswith("@unpolar/"):
        tail = specifier.removeprefix("@unpolar/")
        parts = [p for p in tail.split("/") if p]
        if not parts:
            return None, f"unresolved '@unpolar/' import '{specifier}'"
        mod = module_by_id.get(parts[0])
        if mod is None:
            return None, f"unresolved module import '{specifier}'"
        layer = parts[1] if len(parts) > 1 and parts[1] in FEATURE_LAYER_SET else None
        return SourceRef(mod.id, layer), None
    if specifier.startswith((".", "/")):
        base_dir = PurePosixPath(rel_path).parent
        joined = PurePosixPath(specifier.lstrip("/")) if specifier.startswith("/") else base_dir / specifier
        norm_parts: list[str] = []
        for part in joined.parts:
            if part in ("", "."):
                continue
            if part == "..":
                if not norm_parts:
                    return None, f"import '{specifier}' escapes repository root"
                norm_parts.pop()
            else:
                norm_parts.append(part)
        resolved = "/".join(norm_parts)
        cls, err = classify_path(resolved, registry)
        if err is not None or cls is None or cls.owner_kind is not OwnerKind.MODULE or cls.module_id is None:
            return None, f"unresolved relative import '{specifier}' (resolved to '{resolved}')"
        target_mod = module_by_id[cls.module_id]
        layer = _detect_layer_from_path(resolved, target_mod)
        return SourceRef(target_mod.id, layer), None
    if specifier.startswith(("features/", "platform/", "shared/")):
        cls, err = classify_path(specifier, registry)
        if err is not None or cls is None or cls.owner_kind is not OwnerKind.MODULE or cls.module_id is None:
            return None, f"unresolved repo import '{specifier}'"
        target_mod = module_by_id[cls.module_id]
        return SourceRef(target_mod.id, _detect_layer_from_path(specifier, target_mod)), None
    return None, f"unresolved external TypeScript import '{specifier}'"


def _check_ts_file_imports(
    rel_path: str,
    text: str,
    src_mod: ModuleEntry,
    registry: ModuleRegistry,
    module_by_id: dict[str, ModuleEntry],
    observed_mod_adj: dict[str, list[str]],
) -> list[str]:
    lexed = lex_ts_js(text)
    if lexed.syntax_error is not None:
        return [f"DEP-01: {rel_path}: malformed TypeScript/JavaScript source ({lexed.syntax_error})"]

    errors: list[str] = []
    src_layer = _detect_layer_from_path(rel_path, src_mod)
    is_test = _is_test_path(rel_path)

    specifiers: list[tuple[int, str]] = []
    for pattern in (TS_SIDE_EFFECT_IMPORT_RE, TS_FROM_IMPORT_RE):
        for match in pattern.finditer(lexed.code):
            lineno = lexed.code.count("\n", 0, match.start(1)) + 1
            spec = lexed.code_with_strings[match.start(1) : match.end(1)]
            specifiers.append((lineno, spec))
    for match in TS_DYNAMIC_IMPORT_RE.finditer(lexed.code):
        lineno = lexed.code.count("\n", 0, match.start(1)) + 1
        arg = lexed.code_with_strings[match.start(1) : match.end(1)].strip()
        lit = STRING_LITERAL_RE.match(arg)
        if lit is None:
            errors.append(f"DEP-01: {rel_path}:{lineno}: unresolved dynamic import/require ({arg}) fails closed")
            continue
        specifiers.append((lineno, lit.group(1)))

    for lineno, spec in specifiers:
        if _is_free_01_banned(spec):
            errors.append(f"FREE-01: {rel_path}:{lineno}: forbidden StoreKit/Premium import '{spec}'")
            continue
        target_ref, res_err = _resolve_ts_specifier(rel_path, spec, registry, module_by_id, is_test=is_test)
        if res_err is not None:
            errors.append(f"DEP-01: {rel_path}:{lineno}: {res_err}")
            continue
        if target_ref is None:
            continue
        dst_mod = module_by_id[target_ref.module_id]
        if dst_mod.id != src_mod.id:
            observed_mod_adj[src_mod.id].append(dst_mod.id)
        edge_err = _validate_layer_edge(
            src_mod,
            src_layer,
            dst_mod,
            target_ref.layer,
            rel_path=rel_path,
            lineno=lineno,
            raw_import=spec,
            is_test=is_test,
        )
        if edge_err is not None:
            errors.append(edge_err)
    return errors


def resolve_python_import_from(rel_path: str, node: ast.ImportFrom) -> tuple[list[tuple[str, str]], str | None]:
    if node.level > 0:
        parent_parts = list(PurePosixPath(rel_path).parent.parts)
        up = node.level - 1
        if up > len(parent_parts):
            return [], f"DEP-01: {rel_path}:{node.lineno}: relative Python import escapes repository root"
        base_parts = parent_parts[: len(parent_parts) - up] if up else parent_parts
        if node.module:
            base_parts.extend(node.module.split("."))
        base_path = "/".join(base_parts)
        raw_base = ("." * node.level) + (node.module or "")
    else:
        base_path = (node.module or "").replace(".", "/")
        raw_base = node.module or ""

    targets: list[tuple[str, str]] = []
    concrete_aliases = [alias.name for alias in node.names if alias.name != "*"]
    if concrete_aliases:
        for name in concrete_aliases:
            target_path = f"{base_path}/{name}" if base_path else name
            raw = f"{raw_base}.{name}" if node.module else f"{raw_base}{name}"
            targets.append((raw, target_path))
    elif base_path:
        targets.append((raw_base, base_path))
    return targets, None


def _check_python_module_imports(
    rel_path: str,
    text: str,
    src_mod: ModuleEntry,
    registry: ModuleRegistry,
    module_by_id: dict[str, ModuleEntry],
    observed_mod_adj: dict[str, list[str]],
) -> list[str]:
    parsed = parse_python_source(rel_path, text)
    if parsed.syntax_error is not None or parsed.tree is None:
        return [f"DEP-01: {rel_path}: malformed Python source ({parsed.syntax_error})"]

    errors: list[str] = []
    src_layer = _detect_layer_from_path(rel_path, src_mod)
    is_test = _is_test_path(rel_path)

    for node in ast.walk(parsed.tree):
        targets: list[tuple[int, str, str]] = []
        if isinstance(node, ast.Import):
            for alias in node.names:
                targets.append((node.lineno, alias.name, alias.name.replace(".", "/")))
        elif isinstance(node, ast.ImportFrom):
            resolved, err = resolve_python_import_from(rel_path, node)
            if err is not None:
                errors.append(err)
                continue
            for raw, as_path in resolved:
                targets.append((node.lineno, raw, as_path))
        elif isinstance(node, ast.Call) and (
            (isinstance(node.func, ast.Name) and node.func.id == "__import__")
            or (isinstance(node.func, ast.Attribute) and node.func.attr == "import_module")
        ):
            if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                mod_name = node.args[0].value
                targets.append((node.lineno, mod_name, mod_name.replace(".", "/")))
            else:
                errors.append(f"DEP-01: {rel_path}:{node.lineno}: unresolved dynamic Python import fails closed")

        for lineno, raw_name, as_path in targets:
            if _is_free_01_banned(raw_name):
                errors.append(f"FREE-01: {rel_path}:{lineno}: forbidden StoreKit/Premium import '{raw_name}'")
                continue
            cls, err = classify_path(as_path, registry)
            if err is None and cls is not None and cls.owner_kind is OwnerKind.MODULE and cls.module_id:
                dst_mod = module_by_id[cls.module_id]
                dst_layer = _detect_layer_from_path(as_path, dst_mod)
                if dst_mod.id != src_mod.id:
                    observed_mod_adj[src_mod.id].append(dst_mod.id)
                edge_err = _validate_layer_edge(
                    src_mod,
                    src_layer,
                    dst_mod,
                    dst_layer,
                    rel_path=rel_path,
                    lineno=lineno,
                    raw_import=raw_name,
                    is_test=is_test,
                )
                if edge_err is not None:
                    errors.append(edge_err)
    return errors


def _check_tooling_python_graph(blobs: dict[str, bytes]) -> tuple[list[str], int]:
    """Validate tools/repo/*.py AST imports: no unresolved relative/tooling imports, no banned pkgs, acyclic top-level."""
    tooling_files = sorted(
        rel
        for rel in blobs
        if rel.startswith("tools/repo/") and rel.endswith(".py") and not rel.startswith("tools/repo/tests/")
    )
    known_stems = {PurePosixPath(rel).stem for rel in tooling_files}
    top_adj: dict[str, list[str]] = {stem: [] for stem in known_stems}
    errors: list[str] = []

    def _reg(rel: str, stem: str, target: str, raw_ref: str, lineno: int, is_top: bool) -> None:
        if target not in known_stems:
            errors.append(f"DEP-01: {rel}:{lineno}: unresolved tooling import '{raw_ref}'")
        elif is_top and target != stem:
            top_adj[stem].append(target)

    for rel in tooling_files:
        stem = PurePosixPath(rel).stem
        parsed = parse_python_source(rel, blobs[rel].decode("utf-8", errors="replace"))
        if parsed.syntax_error is not None or parsed.tree is None:
            errors.append(f"DEP-01: {rel}: malformed Python source ({parsed.syntax_error})")
            continue
        top_nodes = set(parsed.tree.body)

        for node in ast.walk(parsed.tree):
            is_top = node in top_nodes
            if isinstance(node, ast.Import):
                for alias in node.names:
                    errors.extend(_check_tooling_import_name(rel, node.lineno, alias.name, alias.name.split(".")[0]))
                    if alias.name.startswith("tools.repo."):
                        parts = alias.name.split(".")
                        if len(parts) >= 3:
                            _reg(rel, stem, parts[2], alias.name, node.lineno, is_top)
            elif isinstance(node, ast.ImportFrom):
                if node.level > 1:
                    errors.append(
                        f"DEP-01: {rel}:{node.lineno}: relative import escapes tools/repo package "
                        f"('{'.' * node.level}{node.module or ''}')"
                    )
                elif node.level == 1:
                    target_stem = (node.module or "").split(".")[0]
                    if target_stem:
                        _reg(rel, stem, target_stem, f".{target_stem}", node.lineno, is_top)
                    else:
                        for alias in node.names:
                            if alias.name != "*":
                                _reg(rel, stem, alias.name, f".{alias.name}", node.lineno, is_top)
                elif node.module:
                    errors.extend(_check_tooling_import_name(rel, node.lineno, node.module, node.module.split(".")[0]))
                    if node.module == "tools.repo":
                        for alias in node.names:
                            if alias.name != "*":
                                _reg(rel, stem, alias.name, f"tools.repo.{alias.name}", node.lineno, is_top)
                    elif node.module.startswith("tools.repo."):
                        parts = node.module.split(".")
                        if len(parts) >= 3:
                            _reg(rel, stem, parts[2], node.module, node.lineno, is_top)

    errors.extend(_find_cycles_in_graph(top_adj, "tools/repo"))
    return errors, len(tooling_files)


def _check_tooling_import_name(rel: str, lineno: int, full_name: str, top: str) -> list[str]:
    if _is_free_01_banned(full_name) or _is_free_01_banned(top):
        return [f"FREE-01: {rel}:{lineno}: forbidden StoreKit/Premium import '{full_name}'"]
    if top in ("features", "shared", "perf") or full_name.startswith("platform."):
        return [f"DEP-01: {rel}:{lineno}: tools/repo must not import product package '{full_name}'"]
    if top in FORBIDDEN_TOOLING_YAML_MODULES:
        return [f"DEP-01: {rel}:{lineno}: unapproved YAML parser import '{full_name}' (sole parser is PyYAML)"]
    if top in FORBIDDEN_TOOLING_ML_MODULES:
        return [f"DEP-01: {rel}:{lineno}: forbidden R1 training/ML import '{full_name}'"]
    return []


def _has_forbidden_swift_target_scope(name: str, rel_path: str) -> str | None:
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", f"{name} {rel_path}") if p]
    tokens = [
        tok.lower()
        for part in parts
        for tok in (re.findall(r"[A-Z]+(?=[A-Z][a-z]|\d|\b)|[A-Z]?[a-z]+|\d+", part) or [part])
    ]
    single = next((t for t in sorted(FORBIDDEN_SWIFT_PACKAGE_SINGLE_TOKENS) if t in set(tokens)), None)
    if single is not None:
        return single
    pairs = set(zip(tokens, tokens[1:], strict=False))
    return next((f"{a}-{b}" for a, b in FORBIDDEN_SWIFT_PACKAGE_PAIR_TOKENS if (a, b) in pairs), None)


def _resolve_manifest_target_ref(
    target: dict[str, Any],
    registry: ModuleRegistry,
    swift_targets: dict[str, SourceRef],
) -> tuple[SourceRef | None, str | None]:
    t_name = str(target.get("name", "")).strip()
    t_path = normalize_rel_path(str(target.get("path", "")).strip())
    is_test = str(target.get("type", "")) == "test"
    bad_scope = _has_forbidden_swift_target_scope(t_name, t_path)
    if bad_scope is not None:
        return None, (
            f"REL-01: {PACKAGE_SWIFT_REL}: target '{t_name}' (path '{t_path}') "
            f"violates R1 scope (forbidden '{bad_scope}' target)"
        )
    if not t_path:
        return None, f"DEP-01: {PACKAGE_SWIFT_REL}: target '{t_name}' has no path"
    cls, cls_err = classify_path(t_path, registry)
    if cls_err is not None or cls is None or cls.owner_kind is not OwnerKind.MODULE or not cls.module_id:
        return None, (
            f"DEP-01: {PACKAGE_SWIFT_REL}: target '{t_name}' at '{t_path}' "
            f"does not belong to any module in {REGISTRY_FILENAME}"
        )
    mapped = swift_targets.get(t_name)
    if mapped is not None and mapped.module_id == cls.module_id:
        return mapped, None
    layer = "Tests" if is_test else _detect_layer_from_path(t_path, {m.id: m for m in registry.modules}[cls.module_id])
    return SourceRef(cls.module_id, layer), None


def _check_swift_package_manifest(
    root: Path,
    blobs: dict[str, bytes],
    registry: ModuleRegistry,
    swift_targets: dict[str, SourceRef],
    module_by_id: dict[str, ModuleEntry],
    *,
    staged: bool,
) -> list[str]:
    raw = blobs.get(PACKAGE_SWIFT_REL)
    if raw is None:
        return []
    text = raw.decode("utf-8", errors="replace")
    lexed = lex_swift(text)
    if lexed.syntax_error is not None:
        return [f"DEP-01: {PACKAGE_SWIFT_REL}: malformed Swift manifest ({lexed.syntax_error})"]

    errors: list[str] = []
    for lineno, line in enumerate(lexed.code_with_strings.splitlines(), start=1):
        for token in re.findall(r'"([^"]+)"', line):
            if _is_free_01_banned(token):
                errors.append(f"FREE-01: {PACKAGE_SWIFT_REL}:{lineno}: forbidden StoreKit/Premium dependency '{token}'")

    if staged or sys.platform != "darwin" or shutil.which("swift") is None or not (root / PACKAGE_SWIFT_REL).is_file():
        return errors

    proc = subprocess.run(
        ["swift", "package", "describe", "--type", "json"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        return [*errors, f"DEP-01: {PACKAGE_SWIFT_REL}: swift package describe failed ({detail})"]
    try:
        manifest = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return [*errors, f"DEP-01: {PACKAGE_SWIFT_REL}: invalid swift package describe JSON ({exc})"]

    manifest_refs: dict[str, SourceRef] = {}
    targets = manifest.get("targets", []) or []
    for target in targets:
        t_name = str(target.get("name", ""))
        resolved_ref, target_err = _resolve_manifest_target_ref(target, registry, swift_targets)
        if target_err is not None:
            errors.append(target_err)
        elif resolved_ref is not None:
            manifest_refs[t_name] = resolved_ref

    target_adj: dict[str, list[str]] = defaultdict(list)
    for target in targets:
        t_name = str(target.get("name", ""))
        src_ref = manifest_refs.get(t_name) or swift_targets.get(t_name)
        is_test = str(target.get("type", "")) == "test"
        for dep_name in (
            *(target.get("target_dependencies", []) or []),
            *(target.get("product_dependencies", []) or []),
        ):
            dep_str = str(dep_name)
            if _is_free_01_banned(dep_str):
                errors.append(f"FREE-01: {PACKAGE_SWIFT_REL}: target '{t_name}' depends on forbidden '{dep_str}'")
                continue
            if dep_str in APPROVED_SWIFT_TEST_EXTERNAL_MODULES:
                if not is_test:
                    errors.append(
                        f"DEP-01: {PACKAGE_SWIFT_REL}: production target '{t_name}' "
                        f"cannot depend on test-only product '{dep_str}'"
                    )
                continue
            target_adj[t_name].append(dep_str)
            dst_ref = manifest_refs.get(dep_str) or swift_targets.get(dep_str)
            if src_ref is not None and dst_ref is not None:
                edge_err = _validate_layer_edge(
                    module_by_id[src_ref.module_id],
                    src_ref.layer,
                    module_by_id[dst_ref.module_id],
                    dst_ref.layer,
                    rel_path=PACKAGE_SWIFT_REL,
                    lineno=1,
                    raw_import=f"{t_name} -> {dep_str}",
                    is_test=is_test,
                )
                if edge_err is not None:
                    errors.append(edge_err)
    errors.extend(_find_cycles_in_graph(dict(target_adj), PACKAGE_SWIFT_REL))
    return errors


def _read_graph_blobs(root: Path, *, staged: bool) -> dict[str, bytes]:
    all_paths = list_repo_files(root, staged=staged)
    if staged:
        modes = list_index_modes(root)
        regular = [rel for rel in all_paths if modes.get(rel) != SYMLINK_MODE]
        return read_staged_blobs_batch(root, regular)
    blobs: dict[str, bytes] = {}
    for rel in all_paths:
        target = root / rel
        if target.is_file() and not target.is_symlink():
            blobs[rel] = target.read_bytes()
    return blobs


def check_import_graph(
    root: Path,
    *,
    staged: bool = False,
    registry_path: Path | None = None,
) -> GraphCheckReport:
    """Enforce DEP-01 (declared edges, layers, cycles, tooling imports) and FREE-01 (no StoreKit/Premium)."""
    registry, reg_errs = load_module_registry(root, staged=staged, registry_path=registry_path, check_deps=False)
    if reg_errs or registry is None:
        return GraphCheckReport(tuple(reg_errs), 0, 0, 0)

    module_by_id = {mod.id: mod for mod in registry.modules}
    errors: list[str] = []

    declared_adj: dict[str, list[str]] = {mod.id: [] for mod in registry.modules}
    for mod in registry.modules:
        for dep in mod.depends_on:
            if _is_free_01_banned(dep):
                errors.append(f"FREE-01: {REGISTRY_FILENAME}:modules.{mod.id}: forbidden dependency '{dep}'")
                continue
            if dep == mod.id:
                errors.append(f"DEP-01: {REGISTRY_FILENAME}:modules.{mod.id}: self-dependency '{dep}'")
                continue
            dst_mod = module_by_id.get(dep)
            if dst_mod is None:
                errors.append(f"DEP-01: {REGISTRY_FILENAME}:modules.{mod.id}: unknown dependency '{dep}'")
                continue
            declared_adj[mod.id].append(dep)
            kind_err = _check_declared_edge_kind_policy(mod, dst_mod)
            if kind_err is not None:
                errors.append(kind_err)
    errors.extend(_find_cycles_in_graph(declared_adj, REGISTRY_FILENAME))

    attr_rules = load_gitattributes(root, staged=staged)
    blobs = _read_graph_blobs(root, staged=staged)
    swift_targets = _build_swift_target_map(registry)
    project_targets, proj_errs = _load_project_yml_info(blobs, registry)
    errors.extend(proj_errs)
    errors.extend(_check_swift_package_manifest(root, blobs, registry, swift_targets, module_by_id, staged=staged))

    tooling_errs, tooling_count = _check_tooling_python_graph(blobs)
    errors.extend(tooling_errs)

    observed_mod_adj: dict[str, list[str]] = {mod.id: [] for mod in registry.modules}
    files_scanned = 0
    for rel_path, raw in sorted(blobs.items()):
        if is_vendored_or_generated(rel_path, attr_rules) or b"\x00" in raw:
            continue
        if rel_path.startswith(("tools/repo/", ".agents/", ".claude/", ".codex/", "docs/")):
            continue
        suffix = PurePosixPath(rel_path).suffix.lower()
        if suffix not in (".swift", ".ts", ".tsx", ".mts", ".cts", ".js", ".mjs", ".cjs", ".py"):
            continue
        cls, cls_err = classify_path(rel_path, registry)
        if cls_err is not None or cls is None or cls.owner_kind is not OwnerKind.MODULE or not cls.module_id:
            continue
        src_mod = module_by_id[cls.module_id]
        text = raw.decode("utf-8", errors="replace")
        files_scanned += 1
        if suffix == ".swift":
            errors.extend(
                _check_swift_file_imports(
                    rel_path,
                    text,
                    src_mod,
                    module_by_id,
                    swift_targets,
                    project_targets,
                    observed_mod_adj,
                )
            )
        elif suffix == ".py":
            errors.extend(
                _check_python_module_imports(rel_path, text, src_mod, registry, module_by_id, observed_mod_adj)
            )
        else:
            errors.extend(_check_ts_file_imports(rel_path, text, src_mod, registry, module_by_id, observed_mod_adj))

    errors.extend(_find_cycles_in_graph(observed_mod_adj, "source import graph"))
    return GraphCheckReport(
        errors=tuple(errors),
        modules_checked=len(registry.modules),
        files_scanned=files_scanned,
        tooling_files_scanned=tooling_count,
    )


def configure_check_graph_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-graph`."""
    parser.add_argument("--staged", action="store_true", help="Inspect staged git index files")
    parser.add_argument("--registry", type=Path, default=None, help="Override module registry path")


def run_check_graph_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-graph` and print summary or DEP-01/FREE-01 errors."""
    report = check_import_graph(root, staged=args.staged, registry_path=args.registry)
    if not report.ok:
        for err in report.errors:
            print(err, file=sys.stderr)
        return 1
    print(
        f"DEP-01/FREE-01: OK (modules={report.modules_checked}, "
        f"source_files={report.files_scanned}, tooling_files={report.tooling_files_scanned})"
    )
    return 0
