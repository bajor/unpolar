"""Shared data models for STYLE-01 AST typography verification (Task P11)."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SizeUsage:
    """One observed typography size usage in Swift or CSS AST."""

    file: str
    line: int
    size_id: str


@dataclass(frozen=True)
class VisualViolation:
    """One STYLE-01 violation bound to an app, file, and line."""

    app: str
    file: str
    line: int
    message: str
    sizes_found: tuple[str, ...] = ()

    def format(self, app_sizes: tuple[str, ...] = ()) -> str:
        combined = tuple(sorted(set(app_sizes) | set(self.sizes_found)))
        sizes_label = ", ".join(combined) if combined else "none"
        return f"STYLE-01: [app={self.app}] {self.file}:{self.line}: {self.message} (sizes found: [{sizes_label}])"


@dataclass(frozen=True)
class AppVisualSummary:
    """Per-app STYLE-01 evaluation summary."""

    app: str
    swift_files: int
    css_files: int
    sizes_used: tuple[str, ...]


@dataclass(frozen=True)
class VisualCheckReport:
    """Complete STYLE-01 visual-check result across all apps."""

    apps: tuple[AppVisualSummary, ...]
    errors: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.errors


def configure_visual_check_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI arguments for `tools/repo visual-check` without loading AST dependencies."""
    parser.add_argument("--app", choices=("ios", "macos"), action="append", help="Restrict check to app(s)")


def run_visual_check_cli_lazy(root: Path, args: argparse.Namespace) -> int:
    """Lazily import STYLE-01 visual-check so unrelated tools/repo subcommands avoid loading tree-sitter at CLI startup."""
    from .visual_check import run_visual_check_cli

    return run_visual_check_cli(root, args)
