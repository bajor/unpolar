"""Deterministic architecture diagram generator and DIAG-01 checker (Task P03b)."""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from xml.sax.saxutils import escape as xml_escape

import yaml

from .git_ops import list_repo_files, match_glob, normalize_rel_path
from .import_graph import (
    FEATURE_LAYERS,
    PACKAGE_SWIFT_REL,
    module_id_to_pascal,
    resolve_python_import_from,
)
from .ownership import (
    REGISTRY_FILENAME,
    ModuleRegistry,
    OwnerKind,
    classify_path,
    load_module_registry,
)
from .source_lexers import lex_swift, parse_python_source

DEFAULT_DIAGRAM_REL_PATH = "docs/diagrams/architecture.svg"
PNPM_WORKSPACE_REL = "pnpm-workspace.yaml"
PYPROJECT_REL = "pyproject.toml"
SKIP_WALK_PARTS: frozenset[str] = frozenset(
    {"node_modules", ".git", "dist", "build", ".build", ".venv", ".e2e", "__pycache__"}
)

LAYER_ORDER: tuple[str, ...] = ("platform", "feature", "shared", "perf", "tool", "docs", "external")

LAYER_META: dict[str, tuple[str, str, str, str, str]] = {
    "platform": ("Platform Shells", "#eff6ff", "#1d4ed8", "#ffffff", "#2563eb"),
    "feature": ("Feature Modules", "#f5f3ff", "#6d28d9", "#ffffff", "#7c3aed"),
    "shared": ("Shared Libraries (PURE-01)", "#ecfdf5", "#047857", "#ffffff", "#059669"),
    "perf": ("Performance & Benchmarks", "#fff7ed", "#c2410c", "#ffffff", "#ea580c"),
    "tool": ("Repository Tooling", "#f0f9ff", "#0369a1", "#ffffff", "#0284c7"),
    "docs": ("Documentation", "#f8fafc", "#475569", "#ffffff", "#64748b"),
    "external": ("External Dependencies", "#fffbeb", "#b45309", "#ffffff", "#d97706"),
}

SWIFT_TARGET_KINDS: frozenset[str] = frozenset(
    {"target", "executableTarget", "testTarget", "binaryTarget", "systemLibrary", "plugin", "macro"}
)
TS_RUNTIME_DEP_SECTIONS: tuple[str, ...] = ("dependencies", "peerDependencies", "optionalDependencies")
TS_ALL_DEP_SECTIONS: tuple[str, ...] = (*TS_RUNTIME_DEP_SECTIONS, "devDependencies")
PEP508_NAME_RE = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")

NODE_WIDTH = 224
NODE_HEIGHT = 72
NODE_GAP_X = 36
MAX_ROW_NODES = 4
ROW_GAP_Y = 24
GROUP_PAD_X = 28
GROUP_PAD_TOP = 38
GROUP_PAD_BOTTOM = 22
GROUP_GAP_Y = 56
CANVAS_PAD_X = 40
HEADER_HEIGHT = 72
FOOTER_HEIGHT = 56


@dataclass(frozen=True)
class SwiftTargetDecl:
    """One SwiftPM target parsed deterministically from Package.swift."""

    name: str
    path: str | None
    dependencies: tuple[str, ...]
    is_test: bool = False


@dataclass(frozen=True)
class DiagramNode:
    """One rendered module or external dependency node in the architecture diagram."""

    id: str
    layer: str
    languages: tuple[str, ...]
    manifests: tuple[str, ...]


@dataclass(frozen=True)
class DiagramEdge:
    """One directed dependency edge with its declaring manifest source(s)."""

    source: str
    target: str
    sources: tuple[str, ...]


@dataclass(frozen=True)
class ArchitectureDiagramGraph:
    """Deterministic union of registry, SwiftPM, TypeScript, and Python manifests."""

    target_release: str
    nodes: tuple[DiagramNode, ...]
    edges: tuple[DiagramEdge, ...]


@dataclass(frozen=True)
class _NodeBox:
    x: int
    y: int
    width: int
    height: int
    layer: str


def _build_swift_target_owner_map(registry: ModuleRegistry) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for mod in registry.modules:
        pascal = module_id_to_pascal(mod.id)
        mapping[pascal] = mod.id
        mapping[f"{pascal}Tests"] = mod.id
        if mod.kind == "feature":
            for layer in FEATURE_LAYERS:
                mapping[f"{pascal}{layer}"] = mod.id
                mapping[f"{pascal}{layer}Tests"] = mod.id
    return mapping


def _find_matching_delim(masked: str, open_idx: int, open_ch: str, close_ch: str) -> int:
    depth = 0
    for idx in range(open_idx, len(masked)):
        ch = masked[idx]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return idx
    raise ValueError(f"DIAG-01: unmatched '{open_ch}' in Package.swift")


def _split_top_level_spans(masked: str, raw: str) -> list[tuple[str, str]]:
    """Split masked/raw parallel slices by top-level commas."""
    items: list[tuple[str, str]] = []
    start = 0
    depth = 0
    for idx, ch in enumerate(masked):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth < 0:
                raise ValueError("DIAG-01: unbalanced closing delimiter in Package.swift")
        elif ch == "," and depth == 0:
            if raw[start:idx].strip():
                items.append((masked[start:idx], raw[start:idx]))
            start = idx + 1
    if depth != 0:
        raise ValueError("DIAG-01: unbalanced delimiters in Package.swift")
    if raw[start:].strip():
        items.append((masked[start:], raw[start:]))
    return items


def _trim_pair(masked: str, raw: str) -> tuple[str, str]:
    lead = len(raw) - len(raw.lstrip())
    trail = len(raw) - len(raw.rstrip())
    end = len(raw) - trail if trail else len(raw)
    return masked[lead:end], raw[lead:end]


def _decode_swift_string(raw_expr: str) -> str:
    stripped = raw_expr.strip()
    hashes = 0
    while hashes < len(stripped) and stripped[hashes] == "#":
        hashes += 1
    suffix = "#" * hashes
    for delim in ('"""', '"'):
        prefix = suffix + delim
        closing = delim + suffix
        if stripped.startswith(prefix) and stripped.endswith(closing) and len(stripped) >= len(prefix) + len(closing):
            inner = stripped[len(prefix) : len(stripped) - len(closing)]
            return inner if hashes > 0 else inner.replace('\\"', '"').replace("\\\\", "\\")
    raise ValueError(f"DIAG-01: expected Swift string literal, got {stripped!r}")


def _extract_named_arg(args: list[tuple[str, str]], label: str) -> tuple[str, str] | None:
    prefix_re = re.compile(rf"^\s*{re.escape(label)}\s*:")
    for masked_arg, raw_arg in args:
        match = prefix_re.match(masked_arg)
        if match is not None:
            return _trim_pair(masked_arg[match.end() :], raw_arg[match.end() :])
    return None


def _extract_bracket_items(masked_expr: str, raw_expr: str) -> list[tuple[str, str]]:
    masked_s, raw_s = _trim_pair(masked_expr, raw_expr)
    if not masked_s.startswith("["):
        raise ValueError(f"DIAG-01: expected '[' array literal in Package.swift, got {raw_s[:24]!r}")
    close_idx = _find_matching_delim(masked_s, 0, "[", "]")
    if masked_s[close_idx + 1 :].strip():
        raise ValueError("DIAG-01: unexpected trailing tokens after array literal in Package.swift")
    return _split_top_level_spans(masked_s[1:close_idx], raw_s[1:close_idx])


def _parse_swift_dependency(masked_item: str, raw_item: str) -> str:
    masked_s, raw_s = _trim_pair(masked_item, raw_item)
    if raw_s.startswith(('"', "#")):
        return _decode_swift_string(raw_s)
    call_match = re.match(r"^\.\s*(target|byName|product)\s*\(", masked_s)
    if call_match is not None:
        open_idx = masked_s.index("(", call_match.start())
        close_idx = _find_matching_delim(masked_s, open_idx, "(", ")")
        call_args = _split_top_level_spans(masked_s[open_idx + 1 : close_idx], raw_s[open_idx + 1 : close_idx])
        name_pair = _extract_named_arg(call_args, "name")
        if name_pair is None:
            raise ValueError(f"DIAG-01: SwiftPM dependency missing 'name:' argument: {raw_s!r}")
        return _decode_swift_string(name_pair[1])
    raise ValueError(f"DIAG-01: unsupported SwiftPM dependency syntax: {raw_s!r}")


def parse_swift_package_targets(manifest_text: str) -> tuple[SwiftTargetDecl, ...]:
    """Parse SwiftPM target declarations from Package.swift without invoking swift CLI."""
    lexed = lex_swift(manifest_text)
    if lexed.syntax_error is not None:
        raise ValueError(f"DIAG-01: malformed Package.swift ({lexed.syntax_error})")
    masked, raw = lexed.code, lexed.code_with_strings
    pkg_match = re.search(r"\bPackage\s*\(", masked)
    if pkg_match is None:
        raise ValueError("DIAG-01: Package(...) declaration not found in Package.swift")
    open_idx = pkg_match.end() - 1
    close_idx = _find_matching_delim(masked, open_idx, "(", ")")
    pkg_args = _split_top_level_spans(masked[open_idx + 1 : close_idx], raw[open_idx + 1 : close_idx])
    targets_pair = _extract_named_arg(pkg_args, "targets")
    if targets_pair is None:
        return ()

    decls: list[SwiftTargetDecl] = []
    for m_item, r_item in _extract_bracket_items(*targets_pair):
        m_s, r_s = _trim_pair(m_item, r_item)
        match = re.match(r"^\.\s*([A-Za-z_]\w*)\s*\(", m_s)
        if match is None or match.group(1) not in SWIFT_TARGET_KINDS:
            raise ValueError(f"DIAG-01: unsupported SwiftPM target entry: {r_s[:40]!r}")
        kind = match.group(1)
        t_open = m_s.index("(", match.start())
        t_close = _find_matching_delim(m_s, t_open, "(", ")")
        t_args = _split_top_level_spans(m_s[t_open + 1 : t_close], r_s[t_open + 1 : t_close])
        name_pair = _extract_named_arg(t_args, "name")
        if name_pair is None:
            raise ValueError(f"DIAG-01: SwiftPM '.{kind}' missing required 'name:' argument")
        name = _decode_swift_string(name_pair[1])
        if not name:
            raise ValueError(f"DIAG-01: empty SwiftPM target name in '.{kind}'")
        path_pair = _extract_named_arg(t_args, "path")
        t_path = normalize_rel_path(_decode_swift_string(path_pair[1])) if path_pair is not None else None
        deps_pair = _extract_named_arg(t_args, "dependencies")
        deps = (
            tuple(sorted({_parse_swift_dependency(dm, dr) for dm, dr in _extract_bracket_items(*deps_pair)}))
            if deps_pair is not None
            else ()
        )
        decls.append(SwiftTargetDecl(name=name, path=t_path, dependencies=deps, is_test=(kind == "testTarget")))
    return tuple(sorted(decls, key=lambda d: d.name))


def _resolve_swift_target_owner(
    target: SwiftTargetDecl,
    registry: ModuleRegistry,
    name_owners: dict[str, str],
) -> str | None:
    if target.path:
        cls, err = classify_path(target.path, registry)
        if err is None and cls is not None and cls.owner_kind is OwnerKind.MODULE and cls.module_id:
            return cls.module_id
    return name_owners.get(target.name)


def _collect_swiftpm_data(
    root: Path,
    registry: ModuleRegistry,
    edge_sources: dict[tuple[str, str], set[str]],
    module_manifests: dict[str, set[str]],
    external_nodes: set[str],
) -> None:
    pkg_path = root / PACKAGE_SWIFT_REL
    if not pkg_path.is_file():
        return
    if pkg_path.is_symlink():
        raise ValueError(f"DIAG-01: {PACKAGE_SWIFT_REL} must be a regular file, not a symlink")
    decls = parse_swift_package_targets(pkg_path.read_text(encoding="utf-8"))
    name_owners = _build_swift_target_owner_map(registry)
    target_owners: dict[str, str] = {}
    for decl in decls:
        owner = _resolve_swift_target_owner(decl, registry, name_owners)
        if owner is not None:
            target_owners[decl.name] = owner
            module_manifests[owner].add(f"swiftpm:{decl.name}")
    for decl in decls:
        src_owner = target_owners.get(decl.name)
        if src_owner is None:
            continue
        for dep in decl.dependencies:
            dst_owner = target_owners.get(dep) or name_owners.get(dep)
            if dst_owner is not None:
                if dst_owner != src_owner:
                    edge_sources.setdefault((src_owner, dst_owner), set()).add("swiftpm")
            elif not decl.is_test:
                external_nodes.add(dep)
                edge_sources.setdefault((src_owner, dep), set()).add("swiftpm")


def _parse_pnpm_workspace_patterns(ws_path: Path) -> tuple[list[str], list[str]]:
    raw = yaml.safe_load(ws_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("packages"), list):
        raise ValueError(f"DIAG-01: {PNPM_WORKSPACE_REL} must define a 'packages' list")
    includes: list[str] = []
    excludes: list[str] = []
    for item in raw["packages"]:
        if not isinstance(item, str) or not item.strip():
            continue
        pat = item.strip().strip("/")
        if pat.startswith("!"):
            excludes.append(pat[1:].strip().strip("/"))
        else:
            includes.append(pat)
    return includes, excludes


def _expand_ts_workspace_dirs(
    root: Path,
    includes: list[str],
    excludes: list[str],
    repo_files: set[str] | None,
) -> list[Path]:
    resolved_root = root.resolve()
    matched: dict[str, Path] = {}
    for pattern in includes:
        for candidate in sorted(resolved_root.glob(pattern)):
            if not candidate.is_dir() or candidate.is_symlink():
                continue
            resolved = candidate.resolve()
            if not resolved.is_relative_to(resolved_root):
                continue
            rel = resolved.relative_to(resolved_root)
            rel_posix = rel.as_posix()
            if any(part in SKIP_WALK_PARTS for part in rel.parts):
                continue
            if any(match_glob(rel_posix, excl) for excl in excludes):
                continue
            pkg_rel = f"{rel_posix}/package.json"
            if repo_files is not None and pkg_rel not in repo_files:
                continue
            pkg_json = resolved / "package.json"
            if pkg_json.is_file() and not pkg_json.is_symlink():
                matched[rel_posix] = resolved
    return [matched[key] for key in sorted(matched)]


def _read_json_dict(path: Path, label: str) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"DIAG-01: {label} root must be a JSON object")
    return data


def _collect_ts_manifests(
    root: Path,
    registry: ModuleRegistry,
    edge_sources: dict[tuple[str, str], set[str]],
    module_manifests: dict[str, set[str]],
    external_nodes: set[str],
    repo_files: set[str] | None,
) -> None:
    ws_path = root / PNPM_WORKSPACE_REL
    if not ws_path.is_file():
        return
    if ws_path.is_symlink():
        raise ValueError(f"DIAG-01: {PNPM_WORKSPACE_REL} must be a regular file, not a symlink")
    includes, excludes = _parse_pnpm_workspace_patterns(ws_path)
    pkg_dirs = _expand_ts_workspace_dirs(root, includes, excludes, repo_files)
    resolved_root = root.resolve()

    pkg_records: list[tuple[str, str, dict[str, object]]] = []
    pkg_name_to_owner: dict[str, str] = {}
    for pkg_dir in pkg_dirs:
        rel_dir = pkg_dir.relative_to(resolved_root).as_posix()
        pkg_data = _read_json_dict(pkg_dir / "package.json", f"{rel_dir}/package.json")
        raw_name = pkg_data.get("name")
        pkg_name = raw_name.strip() if isinstance(raw_name, str) and raw_name.strip() else rel_dir
        cls, err = classify_path(f"{rel_dir}/package.json", registry)
        if err is not None or cls is None or cls.owner_kind is not OwnerKind.MODULE or not cls.module_id:
            continue
        pkg_name_to_owner[pkg_name] = cls.module_id
        module_manifests[cls.module_id].add(f"ts:{pkg_name}")
        pkg_records.append((pkg_name, cls.module_id, pkg_data))

    for _pkg_name, src_owner, pkg_data in pkg_records:
        for section in TS_ALL_DEP_SECTIONS:
            deps_map = pkg_data.get(section)
            if not isinstance(deps_map, dict):
                continue
            for dep_name, dep_spec in deps_map.items():
                if not isinstance(dep_name, str) or not dep_name.strip():
                    continue
                dst_owner = pkg_name_to_owner.get(dep_name)
                if dst_owner is not None:
                    if dst_owner != src_owner:
                        edge_sources.setdefault((src_owner, dst_owner), set()).add("typescript")
                elif section in TS_RUNTIME_DEP_SECTIONS or (
                    isinstance(dep_spec, str) and dep_spec.startswith("workspace:")
                ):
                    external_nodes.add(dep_name)
                    edge_sources.setdefault((src_owner, dep_name), set()).add("typescript")


def _extract_python_import_targets(rel_path: str, text: str) -> list[str]:
    parsed = parse_python_source(rel_path, text)
    if parsed.syntax_error is not None or parsed.tree is None:
        raise ValueError(f"DIAG-01: {rel_path}: malformed Python source ({parsed.syntax_error})")
    targets: list[str] = []
    for node in ast.walk(parsed.tree):
        if isinstance(node, ast.Import):
            targets.extend(alias.name.replace(".", "/") for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            resolved, err = resolve_python_import_from(rel_path, node)
            if err is None:
                targets.extend(as_path for _raw, as_path in resolved)
    return targets


def _parse_pyproject_deps(pyproject_path: Path) -> tuple[str | None, tuple[str, ...]]:
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    project = data.get("project")
    if not isinstance(project, dict):
        return None, ()
    name = project.get("name")
    proj_name = name.strip() if isinstance(name, str) and name.strip() else None
    raw_deps = project.get("dependencies", [])
    deps: set[str] = set()
    if isinstance(raw_deps, list):
        for item in raw_deps:
            if isinstance(item, str):
                match = PEP508_NAME_RE.match(item)
                if match is not None:
                    deps.add(match.group(1).lower())
    return proj_name, tuple(sorted(deps))


def _collect_python_manifests(
    root: Path,
    registry: ModuleRegistry,
    edge_sources: dict[tuple[str, str], set[str]],
    module_manifests: dict[str, set[str]],
    external_nodes: set[str],
    repo_files: set[str] | None,
) -> None:
    module_by_id = {mod.id: mod for mod in registry.modules}
    for mod in registry.modules:
        if "python" not in mod.languages:
            continue
        mod_dir = root / mod.path
        if not mod_dir.is_dir():
            continue
        mod_pyproject_rel = f"{mod.path}/{PYPROJECT_REL}"
        mod_pyproject = mod_dir / PYPROJECT_REL
        if (
            mod_pyproject.is_file()
            and not mod_pyproject.is_symlink()
            and (repo_files is None or mod_pyproject_rel in repo_files)
        ):
            proj_name, deps = _parse_pyproject_deps(mod_pyproject)
            module_manifests[mod.id].add(f"py:{proj_name or mod.id}")
            for dep in deps:
                dst = module_by_id.get(dep)
                if dst is not None and dst.id != mod.id:
                    edge_sources.setdefault((mod.id, dst.id), set()).add("python")
                elif dst is None:
                    external_nodes.add(dep)
                    edge_sources.setdefault((mod.id, dep), set()).add("python")
        for py_file in sorted(mod_dir.rglob("*.py")):
            if py_file.is_symlink():
                continue
            rel = py_file.relative_to(root).as_posix()
            if repo_files is not None and rel not in repo_files:
                continue
            if any(part in SKIP_WALK_PARTS for part in PurePosixPath(rel).parts):
                continue
            for as_path in _extract_python_import_targets(rel, py_file.read_text(encoding="utf-8")):
                cls, err = classify_path(as_path, registry)
                if (
                    err is None
                    and cls is not None
                    and cls.owner_kind is OwnerKind.MODULE
                    and cls.module_id
                    and cls.module_id != mod.id
                ):
                    edge_sources.setdefault((mod.id, cls.module_id), set()).add("python")


def extract_architecture_graph(
    root: Path,
    *,
    registry_path: Path | None = None,
) -> ArchitectureDiagramGraph:
    """Build a deterministic architecture graph from registry, SwiftPM, TS, and Python manifests."""
    registry, reg_errs = load_module_registry(root, staged=False, registry_path=registry_path, check_deps=False)
    if reg_errs or registry is None:
        raise ValueError("; ".join(reg_errs) or f"DIAG-01: failed to load {REGISTRY_FILENAME}")

    repo_files: set[str] | None = set(list_repo_files(root)) if (root / ".git").exists() else None
    edge_sources: dict[tuple[str, str], set[str]] = {}
    module_manifests: dict[str, set[str]] = {mod.id: set() for mod in registry.modules}
    external_nodes: set[str] = set()
    known_ids = {mod.id for mod in registry.modules}

    for mod in registry.modules:
        for dep in mod.depends_on:
            if dep == mod.id:
                continue
            if dep not in known_ids:
                external_nodes.add(dep)
            edge_sources.setdefault((mod.id, dep), set()).add(REGISTRY_FILENAME)

    _collect_swiftpm_data(root, registry, edge_sources, module_manifests, external_nodes)
    _collect_ts_manifests(root, registry, edge_sources, module_manifests, external_nodes, repo_files)
    _collect_python_manifests(root, registry, edge_sources, module_manifests, external_nodes, repo_files)

    layer_rank = {layer: idx for idx, layer in enumerate(LAYER_ORDER)}
    nodes: list[DiagramNode] = [
        DiagramNode(
            id=mod.id,
            layer=mod.kind if mod.kind in layer_rank else "docs",
            languages=tuple(sorted(mod.languages)),
            manifests=tuple(sorted(module_manifests[mod.id])),
        )
        for mod in registry.modules
    ]
    for ext in sorted(external_nodes):
        nodes.append(DiagramNode(id=ext, layer="external", languages=(), manifests=()))

    ordered_nodes = tuple(sorted(nodes, key=lambda n: (layer_rank[n.layer], n.id)))
    ordered_edges = tuple(
        DiagramEdge(source=src, target=dst, sources=tuple(sorted(srcs)))
        for (src, dst), srcs in sorted(edge_sources.items())
    )
    return ArchitectureDiagramGraph(
        target_release=registry.target_release,
        nodes=ordered_nodes,
        edges=ordered_edges,
    )


def _group_nodes(graph: ArchitectureDiagramGraph) -> list[tuple[str, list[DiagramNode]]]:
    buckets: dict[str, list[DiagramNode]] = {layer: [] for layer in LAYER_ORDER}
    for node in graph.nodes:
        buckets[node.layer].append(node)
    return [(layer, buckets[layer]) for layer in LAYER_ORDER if buckets[layer]]


def _compute_layout(
    buckets: list[tuple[str, list[DiagramNode]]],
) -> tuple[int, int, dict[str, tuple[int, int, int, int]], dict[str, _NodeBox]]:
    max_cols = max(min(len(items), MAX_ROW_NODES) for _, items in buckets)
    inner_width = max(
        640,
        max_cols * NODE_WIDTH + max(0, max_cols - 1) * NODE_GAP_X + 2 * GROUP_PAD_X,
    )
    canvas_width = inner_width + 2 * CANVAS_PAD_X
    group_rects: dict[str, tuple[int, int, int, int]] = {}
    node_boxes: dict[str, _NodeBox] = {}

    cur_y = HEADER_HEIGHT
    for layer, items in buckets:
        rows = [items[idx : idx + MAX_ROW_NODES] for idx in range(0, len(items), MAX_ROW_NODES)]
        group_height = GROUP_PAD_TOP + len(rows) * NODE_HEIGHT + max(0, len(rows) - 1) * ROW_GAP_Y + GROUP_PAD_BOTTOM
        group_rects[layer] = (CANVAS_PAD_X, cur_y, inner_width, group_height)
        for r_idx, row in enumerate(rows):
            row_width = len(row) * NODE_WIDTH + max(0, len(row) - 1) * NODE_GAP_X
            start_x = CANVAS_PAD_X + (inner_width - row_width) // 2
            node_y = cur_y + GROUP_PAD_TOP + r_idx * (NODE_HEIGHT + ROW_GAP_Y)
            for c_idx, node in enumerate(row):
                node_x = start_x + c_idx * (NODE_WIDTH + NODE_GAP_X)
                node_boxes[node.id] = _NodeBox(x=node_x, y=node_y, width=NODE_WIDTH, height=NODE_HEIGHT, layer=layer)
        cur_y += group_height + GROUP_GAP_Y

    canvas_height = cur_y - GROUP_GAP_Y + FOOTER_HEIGHT
    return canvas_width, canvas_height, group_rects, node_boxes


def _render_edge_path(
    src_box: _NodeBox,
    dst_box: _NodeBox,
    out_slot: int,
    out_total: int,
    in_slot: int,
    in_total: int,
) -> str:
    if src_box.y == dst_box.y:
        if abs(src_box.x - dst_box.x) > NODE_WIDTH + NODE_GAP_X:
            x1 = src_box.x + (src_box.width * (out_slot + 1)) // (out_total + 1)
            x2 = dst_box.x + (dst_box.width * (in_slot + 1)) // (in_total + 1)
            y_base = src_box.y + src_box.height
            y_arc = y_base + 18
            return f"M {x1} {y_base} C {x1} {y_arc}, {x2} {y_arc}, {x2} {y_base}"
        x1, x2 = (
            (src_box.x, dst_box.x + dst_box.width) if src_box.x > dst_box.x else (src_box.x + src_box.width, dst_box.x)
        )
        y = src_box.y + src_box.height // 2
        return f"M {x1} {y} L {x2} {y}"

    x1 = src_box.x + (src_box.width * (out_slot + 1)) // (out_total + 1)
    x2 = dst_box.x + (dst_box.width * (in_slot + 1)) // (in_total + 1)
    if src_box.y > dst_box.y:
        y1, y2 = src_box.y, dst_box.y + dst_box.height
    else:
        y1, y2 = src_box.y + src_box.height, dst_box.y
    mid_y = (y1 + y2) // 2
    return f"M {x1} {y1} C {x1} {mid_y}, {x2} {mid_y}, {x2} {y2}"


def _xml_attr(value: str) -> str:
    return xml_escape(value, {'"': "&quot;"})


def _render_node_svg(node: DiagramNode, box: _NodeBox, n_fill: str, n_stroke: str) -> list[str]:
    cx = box.x + box.width // 2
    langs_str = ",".join(node.languages)
    manifests_str = ",".join(node.manifests)
    lang_caption = ", ".join(node.languages) if node.languages else node.layer
    raw_caption = ", ".join(node.manifests) if node.manifests else "declared module"
    manifest_caption = raw_caption if len(raw_caption) <= 34 else raw_caption[:31] + "..."
    return [
        (
            f'    <g class="module" id="module-{_xml_attr(node.id)}" '
            f'data-module="{_xml_attr(node.id)}" data-layer="{_xml_attr(node.layer)}" '
            f'data-languages="{_xml_attr(langs_str)}" data-manifests="{_xml_attr(manifests_str)}">'
        ),
        (
            f'      <rect x="{box.x}" y="{box.y}" width="{box.width}" height="{box.height}" '
            f'rx="8" fill="{n_fill}" stroke="{n_stroke}" stroke-width="1.6" />'
        ),
        (
            f'      <text x="{cx}" y="{box.y + 24}" text-anchor="middle" font-size="13" '
            f'font-weight="600" fill="#0f172a">{xml_escape(node.id)}</text>'
        ),
        (
            f'      <text x="{cx}" y="{box.y + 42}" text-anchor="middle" font-size="10.5" '
            f'fill="#475569">{xml_escape(lang_caption)}</text>'
        ),
        (
            f'      <text x="{cx}" y="{box.y + 58}" text-anchor="middle" font-size="9.5" '
            f'fill="#64748b">{xml_escape(manifest_caption)}</text>'
        ),
        "    </g>",
    ]


def _render_group_svg(
    layer: str,
    nodes: list[DiagramNode],
    rect: tuple[int, int, int, int],
    boxes: dict[str, _NodeBox],
) -> list[str]:
    title, g_fill, g_stroke, n_fill, n_stroke = LAYER_META[layer]
    gx, gy, gw, gh = rect
    gate_attr = ' data-gate="PURE-01"' if layer == "shared" else ""
    lines = [
        f'  <g id="layer-{layer}" data-layer="{layer}"{gate_attr}>',
        (
            f'    <rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" rx="12" '
            f'fill="{g_fill}" stroke="{g_stroke}" stroke-width="1.8" />'
        ),
        (
            f'    <text x="{gx + 16}" y="{gy + 24}" font-size="13" font-weight="700" '
            f'fill="{g_stroke}">{xml_escape(title)}</text>'
        ),
    ]
    for node in nodes:
        lines.extend(_render_node_svg(node, boxes[node.id], n_fill, n_stroke))
    lines.append("  </g>")
    return lines


def _render_edges_svg(edges: tuple[DiagramEdge, ...], boxes: dict[str, _NodeBox]) -> list[str]:
    out_edges: dict[str, list[str]] = {}
    in_edges: dict[str, list[str]] = {}
    for edge in edges:
        out_edges.setdefault(edge.source, []).append(edge.target)
        in_edges.setdefault(edge.target, []).append(edge.source)

    lines = ['  <g id="edges" fill="none" stroke="#475569" stroke-width="1.6">']
    for edge in edges:
        d = _render_edge_path(
            boxes[edge.source],
            boxes[edge.target],
            out_slot=out_edges[edge.source].index(edge.target),
            out_total=len(out_edges[edge.source]),
            in_slot=in_edges[edge.target].index(edge.source),
            in_total=len(in_edges[edge.target]),
        )
        sources_attr = ",".join(edge.sources)
        lines.append(
            f'    <path class="edge" data-from="{_xml_attr(edge.source)}" '
            f'data-to="{_xml_attr(edge.target)}" data-sources="{_xml_attr(sources_attr)}" '
            f'd="{d}" marker-end="url(#arrow)" />'
        )
    lines.append("  </g>")
    return lines


def render_architecture_svg(graph: ArchitectureDiagramGraph) -> str:
    """Render ArchitectureDiagramGraph into deterministic standalone SVG XML (no timestamps)."""
    buckets = _group_nodes(graph)
    width, height, group_rects, boxes = _compute_layout(buckets)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" '
            'aria-label="unpolar architecture diagram">'
        ),
        "  <defs>",
        (
            '    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
            'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        ),
        '      <path d="M 0 1 L 10 5 L 0 9 z" fill="#475569" />',
        "    </marker>",
        "  </defs>",
        "  <style>",
        "    text { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }",
        "  </style>",
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff" />',
        (
            f'  <text x="{CANVAS_PAD_X}" y="34" font-size="18" font-weight="700" fill="#0f172a">'
            f"unpolar — Module &amp; Manifest Architecture ({xml_escape(graph.target_release)})</text>"
        ),
        (
            f'  <text x="{CANVAS_PAD_X}" y="54" font-size="12" fill="#475569">'
            f"Generated from {REGISTRY_FILENAME}, {PACKAGE_SWIFT_REL}, TypeScript, and Python manifests (DIAG-01; do not hand-edit)</text>"
        ),
    ]
    for layer, nodes in buckets:
        lines.extend(_render_group_svg(layer, nodes, group_rects[layer], boxes))
    lines.extend(_render_edges_svg(graph.edges, boxes))
    lines.append(
        f'  <text x="{CANVAS_PAD_X}" y="{height - 18}" font-size="11" fill="#64748b">'
        f"Legend: Arrow A -&gt; B means A depends on B (union of {REGISTRY_FILENAME}, SwiftPM, TypeScript, and Python manifests).</text>"
    )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def render_repo_architecture_svg(root: Path, *, registry_path: Path | None = None) -> str:
    """Extract manifests from root and return deterministic SVG text."""
    return render_architecture_svg(extract_architecture_graph(root, registry_path=registry_path))


def write_architecture_diagram(
    root: Path,
    *,
    output_rel: str = DEFAULT_DIAGRAM_REL_PATH,
    registry_path: Path | None = None,
) -> Path:
    """Write deterministic architecture SVG to root/output_rel (refusing symlinks)."""
    svg_text = render_repo_architecture_svg(root, registry_path=registry_path)
    out_path = Path(output_rel) if Path(output_rel).is_absolute() else (root / output_rel)
    if out_path.is_symlink():
        raise ValueError(f"DIAG-01: {output_rel} must be a regular file, not a symlink")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(svg_text.encode("utf-8"))
    return out_path


def _extract_svg_summary(
    svg_bytes: bytes,
) -> tuple[set[str], set[tuple[str, str]], dict[str, str]] | None:
    try:
        root_el = ET.fromstring(svg_bytes)
    except ET.ParseError:
        return None
    modules: set[str] = set()
    manifests: dict[str, str] = {}
    edges: set[tuple[str, str]] = set()
    for el in root_el.iter():
        mod_id = el.attrib.get("data-module")
        if mod_id is not None:
            modules.add(mod_id)
            manifests[mod_id] = el.attrib.get("data-manifests", "")
        src = el.attrib.get("data-from")
        dst = el.attrib.get("data-to")
        if src is not None and dst is not None:
            edges.add((src, dst))
    return modules, edges, manifests


def _describe_drift(committed: bytes, fresh: bytes) -> str:
    old_sum = _extract_svg_summary(committed)
    new_sum = _extract_svg_summary(fresh)
    if old_sum is None or new_sum is None:
        return "committed SVG differs from fresh render (invalid or hand-edited XML)"
    old_mods, old_edges, old_manifests = old_sum
    new_mods, new_edges, new_manifests = new_sum
    notes: list[str] = []
    if added := sorted(new_mods - old_mods):
        notes.append(f"added modules: {', '.join(added)}")
    if removed := sorted(old_mods - new_mods):
        notes.append(f"removed modules: {', '.join(removed)}")
    if added_e := sorted(new_edges - old_edges):
        notes.append("added edges: " + ", ".join(f"{a}->{b}" for a, b in added_e))
    if removed_e := sorted(old_edges - new_edges):
        notes.append("removed edges: " + ", ".join(f"{a}->{b}" for a, b in removed_e))
    changed_manifests = sorted(m for m in (old_mods & new_mods) if old_manifests.get(m) != new_manifests.get(m))
    if changed_manifests:
        notes.append(f"changed manifest bindings: {', '.join(changed_manifests)}")
    return "; ".join(notes) if notes else "SVG contents differ from fresh render (hand-edited or formatting drift)"


def check_architecture_diagram(
    root: Path,
    *,
    diagram_rel: str = DEFAULT_DIAGRAM_REL_PATH,
    registry_path: Path | None = None,
) -> list[str]:
    """Verify committed docs/diagrams/architecture.svg matches a fresh deterministic render (DIAG-01)."""
    try:
        fresh_bytes = render_repo_architecture_svg(root, registry_path=registry_path).encode("utf-8")
    except (OSError, ValueError) as exc:
        return [str(exc)]

    diagram_path = Path(diagram_rel) if Path(diagram_rel).is_absolute() else (root / diagram_rel)
    if diagram_path.is_symlink():
        return [f"DIAG-01: {diagram_rel} must be a regular file, not a symlink"]
    if not diagram_path.is_file():
        return [f"DIAG-01: {diagram_rel} is missing; run 'make gen-arch-diagram' to generate it"]

    committed_bytes = diagram_path.read_bytes()
    if committed_bytes != fresh_bytes:
        reason = _describe_drift(committed_bytes, fresh_bytes)
        return [
            f"DIAG-01: {diagram_rel} is out of date with build manifests ({reason}); "
            "run 'make gen-arch-diagram' and commit the regenerated file"
        ]
    return []


def configure_gen_arch_diagram_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo gen-arch-diagram`."""
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="Verify committed docs/diagrams/architecture.svg equals a fresh render without writing",
    )
    mode.add_argument(
        "--stdout",
        action="store_true",
        help="Print deterministic SVG to stdout without writing to disk",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_DIAGRAM_REL_PATH,
        help=f"Output SVG path relative to repo root (default: {DEFAULT_DIAGRAM_REL_PATH})",
    )
    parser.add_argument("--registry", type=Path, default=None, help="Override module registry path")


def run_gen_arch_diagram_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo gen-arch-diagram`."""
    if args.check:
        errors = check_architecture_diagram(root, diagram_rel=args.output, registry_path=args.registry)
        if errors:
            for err in errors:
                print(err, file=sys.stderr)
            return 1
        print(f"DIAG-01: OK ({args.output})")
        return 0
    try:
        if args.stdout:
            sys.stdout.write(render_repo_architecture_svg(root, registry_path=args.registry))
            return 0
        written = write_architecture_diagram(root, output_rel=args.output, registry_path=args.registry)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    display = written.relative_to(root).as_posix() if written.is_relative_to(root) else str(written)
    print(f"DIAG-01: wrote {display}")
    return 0
