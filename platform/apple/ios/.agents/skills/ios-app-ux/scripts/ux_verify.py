#!/usr/bin/env python3
"""Executable UX verification helper for ios-app-ux (Task P10)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Literal

REPO_ROOT = Path(__file__).resolve().parents[7]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.repo.ux_verify import CheckStatus, UXAuditPolicy, run_ux_audit, run_ux_doctor

# Skill-owned UX enforcement switches (protected under SKL-02).
ENFORCE_UX_DECISIONS: bool = True
UNBUILT_NEED_STATUS: CheckStatus = "not_present"

VALID_ROUTES: dict[str, Literal["simulator", "device"]] = {
    "simulator": "simulator",
    "device": "device",
}


def _parse_routes(raw: str) -> tuple[Literal["simulator", "device"], ...]:
    tokens = [tok.strip().lower() for tok in raw.split(",") if tok.strip()]
    if not tokens or tokens == ["static"]:
        return ()
    if tokens == ["all"]:
        return ("simulator", "device")
    parsed: list[Literal["simulator", "device"]] = []
    for tok in tokens:
        if tok not in VALID_ROUTES:
            raise ValueError(f"Unsupported iOS UX route '{tok}'; expected static, simulator, device, or all")
        parsed.append(VALID_ROUTES[tok])
    return tuple(dict.fromkeys(parsed))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run ios-app-ux verification and emit one iOS UX report.")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help="Target unpolar repository root")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory for ios-app-ux-report.json, ios-app-ux-report.md, and screen captures",
    )
    parser.add_argument(
        "--routes",
        default="static",
        help="Comma-separated runtime capture routes: static (default), simulator, device, or all",
    )
    parser.add_argument("--doctor", action="store_true", help="Run read-only iOS UX readiness checks")
    args = parser.parse_args(argv)

    root = args.repo_root.resolve()
    if args.doctor:
        code, info = run_ux_doctor(root, "ios")
        print(json.dumps(info, indent=2, sort_keys=True))
        return code

    routes = _parse_routes(args.routes)
    output_dir = (args.output_dir or (root / "build/ux-verification/ios")).resolve()
    policy = UXAuditPolicy(
        app="ios",
        skill_name="ios-app-ux",
        enforce_ux_decisions=ENFORCE_UX_DECISIONS,
        unbuilt_need_status=UNBUILT_NEED_STATUS,
    )
    code, report = run_ux_audit(root, policy, output_dir=output_dir, routes=routes)
    print(
        json.dumps(
            {
                "app": report["app"],
                "overall_status": report["overall_status"],
                "summary": report["summary"],
                "report_json": str(output_dir / "ios-app-ux-report.json"),
                "report_md": str(output_dir / "ios-app-ux-report.md"),
            },
            indent=2,
            sort_keys=True,
        )
    )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
