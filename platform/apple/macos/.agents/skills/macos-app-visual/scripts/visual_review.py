#!/usr/bin/env python3
"""Executable visual review helper for macos-app-visual (Task P12)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Literal

REPO_ROOT = Path(__file__).resolve().parents[7]

VALID_ROUTES: dict[str, Literal["macos"]] = {
    "macos": "macos",
}


def _parse_routes(raw: str) -> tuple[Literal["macos"], ...]:
    tokens = [tok.strip().lower() for tok in raw.split(",") if tok.strip()]
    if not tokens or tokens == ["static"]:
        return ()
    if tokens == ["all"]:
        return ("macos",)
    parsed: list[Literal["macos"]] = []
    for tok in tokens:
        if tok not in VALID_ROUTES:
            raise ValueError(f"Unsupported macOS visual route '{tok}'; expected static, macos, or all")
        parsed.append(VALID_ROUTES[tok])
    return tuple(dict.fromkeys(parsed))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run macos-app-visual review and emit one macOS visual report.")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help="Target unpolar repository root")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory for macos-app-visual-report.json, macos-app-visual-report.md, captures, and squint copies",
    )
    parser.add_argument(
        "--routes",
        default="static",
        help="Comma-separated runtime capture routes: static (default), macos, or all",
    )
    parser.add_argument(
        "--captures-dir",
        type=Path,
        default=None,
        help="Optional directory of pre-captured PNG screenshots and metrics JSON to review directly",
    )
    parser.add_argument("--doctor", action="store_true", help="Run read-only macOS visual review readiness checks")
    args = parser.parse_args(argv)

    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from tools.repo.visual_review_runtime import VisualAuditPolicy, run_visual_doctor, run_visual_review

    root = args.repo_root.resolve()
    if args.doctor:
        code, info = run_visual_doctor(root, "macos")
        print(json.dumps(info, indent=2, sort_keys=True))
        return code

    routes = _parse_routes(args.routes)
    output_dir = (args.output_dir or (root / "build/visual-verification/macos")).resolve()
    captures_dir = args.captures_dir.resolve() if args.captures_dir else None
    policy = VisualAuditPolicy(app="macos", skill_name="macos-app-visual")
    code, report = run_visual_review(
        root,
        policy,
        output_dir=output_dir,
        routes=routes,
        captures_dir=captures_dir,
    )
    print(
        json.dumps(
            {
                "app": report["app"],
                "overall_status": report["overall_status"],
                "visual_check": report["visual_check"]["status"],
                "summary": report["summary"],
                "report_json": str(output_dir / "macos-app-visual-report.json"),
                "report_md": str(output_dir / "macos-app-visual-report.md"),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
