"""Tooling Python AST import graph validation extracted from import_graph.py (DEP-01, FREE-01)."""

from __future__ import annotations

import ast
from collections.abc import Callable
from pathlib import PurePosixPath

from .source_lexers import parse_python_source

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


def _check_tooling_import_name(
    rel: str,
    lineno: int,
    full_name: str,
    top: str,
    *,
    is_free_01_banned: Callable[[str], bool],
) -> list[str]:
    if is_free_01_banned(full_name) or is_free_01_banned(top):
        return [f"FREE-01: {rel}:{lineno}: forbidden StoreKit/Premium import '{full_name}'"]
    if top in ("features", "shared", "perf") or full_name.startswith("platform."):
        return [f"DEP-01: {rel}:{lineno}: tools/repo must not import product package '{full_name}'"]
    if top in FORBIDDEN_TOOLING_YAML_MODULES:
        return [f"DEP-01: {rel}:{lineno}: unapproved YAML parser import '{full_name}' (sole parser is PyYAML)"]
    if top in FORBIDDEN_TOOLING_ML_MODULES:
        return [f"DEP-01: {rel}:{lineno}: forbidden R1 training/ML import '{full_name}'"]
    return []


def check_tooling_python_graph(
    blobs: dict[str, bytes],
    *,
    is_free_01_banned: Callable[[str], bool],
    find_cycles: Callable[[dict[str, list[str]], str], list[str]],
) -> tuple[list[str], int]:
    """Validate tools/repo/*.py AST imports: no unresolved imports, no banned pkgs, acyclic top-level."""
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
                    errors.extend(
                        _check_tooling_import_name(
                            rel,
                            node.lineno,
                            alias.name,
                            alias.name.split(".")[0],
                            is_free_01_banned=is_free_01_banned,
                        )
                    )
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
                    errors.extend(
                        _check_tooling_import_name(
                            rel,
                            node.lineno,
                            node.module,
                            node.module.split(".")[0],
                            is_free_01_banned=is_free_01_banned,
                        )
                    )
                    if node.module == "tools.repo":
                        for alias in node.names:
                            if alias.name != "*":
                                _reg(rel, stem, alias.name, f"tools.repo.{alias.name}", node.lineno, is_top)
                    elif node.module.startswith("tools.repo."):
                        parts = node.module.split(".")
                        if len(parts) >= 3:
                            _reg(rel, stem, parts[2], node.module, node.lineno, is_top)

    errors.extend(find_cycles(top_adj, "tools/repo"))
    return errors, len(tooling_files)
