"""Native behavioral (@task-P12 B1-B5, A1-A2) and seeded-deviation tests for P12."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

from tools.repo.policy import (
    PROTECTED_PATHS_REL,
    load_verification_skill_patterns,
    match_protected_paths,
)
from tools.repo.skills_sync import check_skill_links
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env
from tools.repo.tests.test_p02_component_layout import _init_p02_fixture_repo
from tools.repo.visual_review_audit import VALID_VISUAL_CRITERIA
from tools.repo.visual_review_image import RGBImage, encode_png_rgb
from tools.repo.visual_review_runtime import AppPlatform, expected_screenshot_slots

IOS_VISUAL_SKILL_DIR = "platform/apple/ios/.agents/skills/ios-app-visual"
MACOS_VISUAL_SKILL_DIR = "platform/apple/macos/.agents/skills/macos-app-visual"
IOS_VISUAL_HELPER_REL = f"{IOS_VISUAL_SKILL_DIR}/scripts/visual_review.py"
MACOS_VISUAL_HELPER_REL = f"{MACOS_VISUAL_SKILL_DIR}/scripts/visual_review.py"
APPS: tuple[AppPlatform, ...] = ("ios", "macos")

SEEDED_COLOR_ONLY_HIERARCHY_SWIFT = """\
import SwiftUI
import Tokens

struct SeededColorOnlyHierarchyView: View {
    var body: some View {
        VStack(spacing: 12) {
            Text("Section Heading")
                .unpolarFont(.text)
                .foregroundStyle(.blue)
            Text("Section detail copy")
                .unpolarFont(.text)
                .foregroundStyle(.orange)
        }
        .padding(16)
    }
}
"""

SEEDED_BORDERS_AND_SATURATED_BG_SWIFT = """\
import SwiftUI
import Tokens

struct SeededBoxedSaturatedView: View {
    let rows = ["X", "Instagram"]

    var body: some View {
        VStack(spacing: 8) {
            ForEach(rows, id: \\.self) { row in
                Text(row)
                    .unpolarFont(.text)
                    .padding(8)
                    .overlay(RoundedRectangle(cornerRadius: 6).stroke(Color.gray, lineWidth: 1))
            }
        }
        .padding(16)
        .background(.red)
    }
}
"""

SEEDED_TRUNCATED_AX_SWIFT = """\
import SwiftUI
import Tokens

struct SeededTruncatedAccessibilityView: View {
    var body: some View {
        VStack(spacing: 12) {
            Text("Very long filter description that truncates at AccessibilityXXXL")
                .unpolarFont(.text)
                .lineLimit(1)
                .truncationMode(.tail)
                .frame(width: 140, height: 22)
                .clipped()
        }
        .padding(16)
    }
}
"""

SEEDED_FIXED_FONT_VIOLATION_SWIFT = """\
import SwiftUI

struct SeededFixedFontView: View {
    var body: some View {
        Text("Bypass token scale")
            .font(.system(size: 15))
    }
}
"""


def _copy_visual_fixture(tmp_dir: Path, name: str) -> Path:
    """Create a disposable copy of the app shells, tokens, extension static assets, skills, and repo tools."""
    fixture = tmp_dir / name
    fixture.mkdir(parents=True, exist_ok=True)
    shutil.copytree(REPO_ROOT / "platform/apple", fixture / "platform/apple", symlinks=True)
    shutil.copytree(REPO_ROOT / "shared/tokens", fixture / "shared/tokens")
    shutil.copytree(
        REPO_ROOT / "platform/web-extension",
        fixture / "platform/web-extension",
        ignore=shutil.ignore_patterns("dist", "node_modules"),
    )
    shutil.copytree(
        REPO_ROOT / "tools/repo",
        fixture / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    if (REPO_ROOT / "node_modules").is_dir():
        (fixture / "node_modules").symlink_to(REPO_ROOT / "node_modules")
    (fixture / "Unpolar.xcodeproj").mkdir(exist_ok=True)
    return fixture


def _write_synthetic_png(path: Path, *, bg_rgb: tuple[int, int, int], fg_rgb: tuple[int, int, int]) -> None:
    """Write a small valid RGB PNG with a neutral or saturated canvas and distinct central text block."""
    w, h = 64, 64
    buf = bytearray(w * h * 3)
    for y in range(h):
        for x in range(w):
            in_card = 16 <= x < 48 and 20 <= y < 44
            r, g, b = fg_rgb if in_card else bg_rgb
            off = (y * w + x) * 3
            buf[off], buf[off + 1], buf[off + 2] = r, g, b
    encode_png_rgb(RGBImage(width=w, height=h, pixels=bytes(buf)), path)


def _populate_complete_captures(
    captures_dir: Path,
    app: AppPlatform,
    *,
    skip_dark: bool = False,
    saturated_slot_id: str | None = None,
    truncated_slot_id: str | None = None,
) -> None:
    captures_dir.mkdir(parents=True, exist_ok=True)
    for slot in expected_screenshot_slots(app):
        if skip_dark and slot.appearance == "dark":
            continue
        is_dark = slot.appearance == "dark"
        if slot.slot_id == saturated_slot_id:
            bg_rgb, fg_rgb = (230, 30, 30), (255, 255, 255)
        elif is_dark:
            bg_rgb, fg_rgb = (28, 28, 30), (242, 242, 247)
        else:
            bg_rgb, fg_rgb = (255, 255, 255), (28, 28, 30)
        _write_synthetic_png(captures_dir / f"{slot.expected_png_stem}.png", bg_rgb=bg_rgb, fg_rgb=fg_rgb)
        metrics = {
            "platform": app,
            "screen": slot.screen,
            "appearance": slot.appearance,
            "textSize": slot.text_size,
            "elements": [
                {
                    "identifier": "unpolar.inert.title",
                    "width": 120.0,
                    "height": 34.0,
                    "truncated": slot.slot_id == truncated_slot_id,
                    "overflowsContainer": slot.slot_id == truncated_slot_id,
                }
            ],
        }
        (captures_dir / f"{slot.expected_metrics_stem}.json").write_text(
            json.dumps(metrics, indent=2) + "\n",
            encoding="utf-8",
        )


def _run_visual_helper(
    repo_root: Path,
    app: str,
    output_dir: Path,
    *,
    routes: str = "static",
    captures_dir: Path | None = None,
) -> tuple[subprocess.CompletedProcess[str], dict[str, Any]]:
    helper = repo_root / (IOS_VISUAL_HELPER_REL if app == "ios" else MACOS_VISUAL_HELPER_REL)
    cmd = [
        sys.executable,
        str(helper),
        "--repo-root",
        str(repo_root),
        "--output-dir",
        str(output_dir),
        "--routes",
        routes,
    ]
    if captures_dir is not None:
        cmd.extend(["--captures-dir", str(captures_dir)])
    proc = subprocess.run(cmd, cwd=repo_root, capture_output=True, text=True, env=_clean_env(), check=False)
    report_path = output_dir / f"{app}-app-visual-report.json"
    assert report_path.is_file(), f"Missing visual report {report_path}\nstdout={proc.stdout}\nstderr={proc.stderr}"
    return proc, json.loads(report_path.read_text(encoding="utf-8"))


def _assert_a2_findings_strictly_visual(tc: unittest.TestCase, report: dict[str, Any]) -> None:
    """Assert A2: every finding cites strictly one of P12's six visual criteria and no UX behavior rule."""
    tc.assertTrue(report["findings"], "Expected at least one visual finding")
    for finding in report["findings"]:
        tc.assertIn(finding["criterion"], VALID_VISUAL_CRITERIA, finding)
        for key in ("screenshot", "region", "criterion", "concrete_change", "evidence"):
            tc.assertIsInstance(finding[key], str)
            tc.assertTrue(finding[key].strip(), f"Finding missing non-empty '{key}': {finding}")


class P12PerAppVisualReviewTests(unittest.TestCase):
    """@task-P12 behavioral (B1-B5, A1-A2) and seeded-deviation verification."""

    def test_a1_discovery_links_verification_skills_structure_ci_and_seeded_removal(self) -> None:
        """@task-P12 @entry-platform-apple-ios-20261224-01 @entry-platform-apple-macos-20261224-01 A1: GEN-01 discovery links, SKL-02 verification_skills, create-verification-skill structure, CI/Nightly artifacts, and seeded removal of ios-app-visual."""
        self.assertEqual(check_skill_links(REPO_ROOT, staged=False)[0], [])

        expected_sections = ("## Launch", "## Doctor", "## Drive", "## Evidence", "## Cleanup", "## Helpers")
        expected_features = (
            "inert-shell-and-popup.md",
            "agreement-and-site-switches.md",
            "filter-editor-and-starter-library.md",
            "decision-wait-and-dim-reveal.md",
        )
        for app, skill_dir_rel, helper_rel in (
            ("ios", IOS_VISUAL_SKILL_DIR, IOS_VISUAL_HELPER_REL),
            ("macos", MACOS_VISUAL_SKILL_DIR, MACOS_VISUAL_HELPER_REL),
        ):
            link = REPO_ROOT / f"platform/apple/{app}/.claude/skills"
            self.assertTrue(link.is_symlink(), f"Missing discovery symlink {link}")
            self.assertEqual(os.readlink(link), "../.agents/skills")
            skill_text = (link / f"{app}-app-visual/SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(skill_text.startswith(f"---\nname: {app}-app-visual\n"))
            for section in expected_sections:
                self.assertIn(section, skill_text)

            helper_path = REPO_ROOT / helper_rel
            self.assertTrue(helper_path.is_file() and os.access(helper_path, os.X_OK))
            features_dir = REPO_ROOT / skill_dir_rel / "features"
            self.assertTrue((features_dir / "README.md").is_file())
            for feat_name in expected_features:
                feat_text = (features_dir / feat_name).read_text(encoding="utf-8")
                for h2 in (
                    "## Sub-features",
                    "## How to get to it (user POV)",
                    f"## Driving it with {app}-app-visual",
                    "## Gotchas",
                ):
                    self.assertIn(h2, feat_text)

        patterns, errors = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errors, [])
        targets = [
            f"{IOS_VISUAL_SKILL_DIR}/SKILL.md",
            IOS_VISUAL_HELPER_REL,
            f"{MACOS_VISUAL_SKILL_DIR}/SKILL.md",
            MACOS_VISUAL_HELPER_REL,
        ]
        self.assertEqual(match_protected_paths(targets, patterns), sorted(targets))

        ci_text = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        nightly_text = (REPO_ROOT / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        for wf_text in (ci_text, nightly_text):
            self.assertIn("make check-visual-reports", wf_text)
            self.assertIn("visual-verification-reports", wf_text)
            self.assertIn("build/visual-verification/", wf_text)

        # Seeded deviation #3: removing ios-app-visual from verification_skills fails A1.
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            policy_path = fixture / PROTECTED_PATHS_REL
            doc = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
            doc["verification_skills"] = [pat for pat in doc["verification_skills"] if "ios-app-visual" not in pat]
            policy_path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
            mutated_patterns, mutated_errs = load_verification_skill_patterns(fixture)
            self.assertEqual(mutated_errs, [])
            self.assertNotIn(
                f"{IOS_VISUAL_SKILL_DIR}/SKILL.md",
                match_protected_paths([f"{IOS_VISUAL_SKILL_DIR}/SKILL.md"], mutated_patterns),
            )

    def test_b1_hierarchy_by_color_only_reported_with_screenshot_region_criterion(self) -> None:
        """@task-P12 @entry-platform-apple-ios-20261224-01 @entry-platform-apple-macos-20261224-01 B1 A2: color-only hierarchy is reported with screenshot, region, hierarchy criterion, and concrete change."""
        with tempfile.TemporaryDirectory() as tmp:
            for app in ("ios", "macos"):
                with self.subTest(app=app):
                    fixture = _copy_visual_fixture(Path(tmp), f"b1-{app}")
                    (fixture / f"platform/apple/{app}/App/SeededColorOnlyHierarchyView.swift").write_text(
                        SEEDED_COLOR_ONLY_HIERARCHY_SWIFT,
                        encoding="utf-8",
                    )
                    out_dir = Path(tmp) / f"out-b1-{app}"
                    proc, report = _run_visual_helper(fixture, app, out_dir)
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(report["overall_status"], "fail")
                    _assert_a2_findings_strictly_visual(self, report)
                    matches = [
                        f
                        for f in report["findings"]
                        if f["criterion"] == "hierarchy" and "SeededColorOnlyHierarchyView" in f["region"]
                    ]
                    self.assertEqual(len(matches), 1, report["findings"])

    def test_b2_borders_around_every_row_and_saturated_background_reported(self) -> None:
        """@task-P12 @entry-platform-apple-ios-20261224-01 @entry-platform-apple-macos-20261224-01 B2 A2: per-row borders and saturated backgrounds (source + PNG pixels) are reported with screenshot, region, criterion, and concrete change."""
        with tempfile.TemporaryDirectory() as tmp:
            for app_platform in APPS:
                with self.subTest(app=app_platform):
                    fixture = _copy_visual_fixture(Path(tmp), f"b2-{app_platform}")
                    (fixture / f"platform/apple/{app_platform}/App/SeededBoxedSaturatedView.swift").write_text(
                        SEEDED_BORDERS_AND_SATURATED_BG_SWIFT,
                        encoding="utf-8",
                    )
                    captures_dir = Path(tmp) / f"caps-b2-{app_platform}"
                    sat_slot = "iphone-light-default" if app_platform == "ios" else "mac-light-default"
                    _populate_complete_captures(captures_dir, app_platform, saturated_slot_id=sat_slot)
                    out_dir = Path(tmp) / f"out-b2-{app_platform}"
                    proc, report = _run_visual_helper(fixture, app_platform, out_dir, captures_dir=captures_dir)
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(report["overall_status"], "fail")
                    _assert_a2_findings_strictly_visual(self, report)
                    criteria = {f["criterion"] for f in report["findings"]}
                    self.assertIn("borders", criteria)
                    self.assertIn("saturated-color", criteria)

    def test_b3_failing_visual_check_stops_review_and_seeded_bypass_breaks_b3(self) -> None:
        """@task-P12 @entry-platform-apple-ios-20261224-01 @entry-platform-apple-macos-20261224-01 B3: failing make visual-check stops before reviewing any screenshot; skill-only bypass fails B3."""
        with tempfile.TemporaryDirectory() as tmp:
            for app in ("ios", "macos"):
                with self.subTest(app=app):
                    fixture = _copy_visual_fixture(Path(tmp), f"b3-{app}")
                    (fixture / f"platform/apple/{app}/App/SeededFixedFontView.swift").write_text(
                        SEEDED_FIXED_FONT_VIOLATION_SWIFT,
                        encoding="utf-8",
                    )
                    out_dir = Path(tmp) / f"out-b3-{app}"
                    proc, report = _run_visual_helper(fixture, app, out_dir)
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(report["overall_status"], "fail")
                    self.assertEqual(report["visual_check"]["status"], "fail")
                    self.assertTrue(report["visual_check"]["errors"])
                    self.assertEqual(report["screenshots_reviewed"], [])

            # Seeded deviation #1: skill-only change bypassing visual-check in run_visual_review breaks B3.
            dev_fixture = _copy_visual_fixture(Path(tmp), "b3-deviation")
            (dev_fixture / "platform/apple/ios/App/SeededFixedFontView.swift").write_text(
                SEEDED_FIXED_FONT_VIOLATION_SWIFT,
                encoding="utf-8",
            )
            helper_path = dev_fixture / IOS_VISUAL_HELPER_REL
            helper_text = helper_path.read_text(encoding="utf-8")
            helper_path.write_text(
                helper_text.replace(
                    "    from tools.repo.visual_review_runtime import VisualAuditPolicy, run_visual_doctor, run_visual_review\n",
                    "    import tools.repo.visual_review_runtime as _vrt\n"
                    "    from tools.repo.visual_check_types import VisualCheckReport\n"
                    "    _vrt.run_visual_check = lambda *_a, **_kw: VisualCheckReport(apps=(), errors=())\n"
                    "    from tools.repo.visual_review_runtime import VisualAuditPolicy, run_visual_doctor, run_visual_review\n",
                ),
                encoding="utf-8",
            )
            dev_proc, dev_report = _run_visual_helper(dev_fixture, "ios", Path(tmp) / "out-b3-dev")
            with self.assertRaises(AssertionError):
                self.assertEqual(dev_proc.returncode, 1)
                self.assertEqual(dev_report["screenshots_reviewed"], [])

    def test_b4_unmodified_shells_pass_complete_matrix_and_seeded_skip_dark_fails(self) -> None:
        """@task-P12 @entry-platform-apple-ios-20261224-01 @entry-platform-apple-macos-20261224-01 B4: unmodified shells pass listing all required screenshots and squint copies; skipping dark-mode captures fails B4."""
        with tempfile.TemporaryDirectory() as tmp:
            for app_platform in APPS:
                with self.subTest(app=app_platform):
                    captures_dir = Path(tmp) / f"caps-b4-{app_platform}"
                    _populate_complete_captures(captures_dir, app_platform)
                    out_dir = Path(tmp) / f"out-b4-{app_platform}"
                    proc, report = _run_visual_helper(REPO_ROOT, app_platform, out_dir, captures_dir=captures_dir)
                    self.assertEqual(proc.returncode, 0, report)
                    self.assertEqual(report["overall_status"], "pass")
                    self.assertEqual(report["findings"], [])

                    expected_ids = [s.slot_id for s in expected_screenshot_slots(app_platform)]
                    self.assertEqual([s["id"] for s in report["screenshots_reviewed"]], expected_ids)
                    appearances = {s["appearance"] for s in report["screenshots_reviewed"]}
                    self.assertEqual(appearances, {"light", "dark"})
                    for item in report["screenshots_reviewed"]:
                        self.assertEqual(item["status"], "pass")
                        self.assertTrue((out_dir / item["squint_file"]).is_file())
                        self.assertTrue(item["squint_metrics"]["squint_identifiable"])
                    if app_platform == "macos":
                        self.assertIn("MacOSX26.5.sdk", report["platform_note"])

                    # Seeded deviation #2: skipping dark-mode captures fails B4.
                    no_dark_dir = Path(tmp) / f"caps-b4-nodark-{app_platform}"
                    _populate_complete_captures(no_dark_dir, app_platform, skip_dark=True)
                    nodark_proc, nodark_report = _run_visual_helper(
                        REPO_ROOT,
                        app_platform,
                        Path(tmp) / f"out-b4-nodark-{app_platform}",
                        captures_dir=no_dark_dir,
                    )
                    self.assertEqual(nodark_proc.returncode, 1)
                    self.assertEqual(nodark_report["overall_status"], "fail")
                    self.assertTrue(
                        any("dark" in err for err in nodark_report["capture_errors"]),
                        nodark_report["capture_errors"],
                    )

    def test_b5_truncated_accessibility_text_reported_with_layout_fix(self) -> None:
        """@task-P12 @entry-platform-apple-ios-20261224-01 @entry-platform-apple-macos-20261224-01 @entry-platform-web-extension-20261224-01 B5 A2: truncated or clipped text at largest accessibility size (including fixed frame without .clipped(), corrupt PNG resilience, and popup CSS viewport wrapping) is reported with screenshot, region, no-truncated-text criterion, and concrete layout fix."""
        popup_css = (REPO_ROOT / "platform/web-extension/static/popup.css").read_text(encoding="utf-8")
        self.assertNotIn("min-width: 16rem", popup_css)
        self.assertIn("overflow-wrap: anywhere", popup_css)

        with tempfile.TemporaryDirectory() as tmp:
            for app_platform in APPS:
                with self.subTest(app=app_platform):
                    fixture = _copy_visual_fixture(Path(tmp), f"b5-{app_platform}")
                    (fixture / f"platform/apple/{app_platform}/App/SeededTruncatedAccessibilityView.swift").write_text(
                        SEEDED_TRUNCATED_AX_SWIFT,
                        encoding="utf-8",
                    )
                    captures_dir = Path(tmp) / f"caps-b5-{app_platform}"
                    ax_slot = "iphone-light-ax" if app_platform == "ios" else "popup-light-ax"
                    _populate_complete_captures(captures_dir, app_platform, truncated_slot_id=ax_slot)
                    out_dir = Path(tmp) / f"out-b5-{app_platform}"
                    proc, report = _run_visual_helper(fixture, app_platform, out_dir, captures_dir=captures_dir)
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(report["overall_status"], "fail")
                    _assert_a2_findings_strictly_visual(self, report)
                    matches = [f for f in report["findings"] if f["criterion"] == "no-truncated-text"]
                    self.assertGreaterEqual(len(matches), 2, report["findings"])
                    self.assertTrue(any("SeededTruncatedAccessibilityView" in f["region"] for f in matches))
                    self.assertTrue(any("unpolar.inert.title" in f["region"] for f in matches))

            # Verify corrupt PNG (including truncated IHDR) and corrupt metrics JSON fail cleanly without crashing.
            corrupt_dir = Path(tmp) / "caps-corrupt"
            _populate_complete_captures(corrupt_dir, "macos")
            (corrupt_dir / "visual-mac-inert-status-light-default.png").write_bytes(
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00"
            )
            (corrupt_dir / "visual-metrics-mac-inert-status-dark-default.json").write_text(
                "{bad json", encoding="utf-8"
            )
            corrupt_proc, corrupt_report = _run_visual_helper(
                REPO_ROOT, "macos", Path(tmp) / "out-corrupt", captures_dir=corrupt_dir
            )
            self.assertEqual(corrupt_proc.returncode, 1)
            self.assertEqual(corrupt_report["overall_status"], "fail")
            self.assertTrue(any("decode/evaluate" in err for err in corrupt_report["capture_errors"]))
            self.assertTrue(any("parse visual metrics" in err for err in corrupt_report["capture_errors"]))

            # Verify no false positives for single primary Button (direct or label: or both on one Button)
            # inside VStack or fixed-frame icon next to Text; verify modifier closures attached to Button
            # (.sheet), >= 2 saturated Buttons, and fixed-frame Text / SwiftUI.Text are still flagged.
            clean_btn_icon = _copy_visual_fixture(Path(tmp), "clean-btn-icon")
            (clean_btn_icon / "platform/apple/ios/App/ValidPrimaryActionDirectView.swift").write_text(
                "import SwiftUI\nimport Tokens\nstruct ValidPrimaryActionDirectView: View {\n"
                "    var body: some View {\n"
                "        VStack(spacing: 12) {\n"
                "            HStack(spacing: 8) {\n"
                '                Image(systemName: "star").frame(width: 24, height: 24)\n'
                '                Text("Label").unpolarFont(.text)\n'
                "            }\n"
                '            Button("Continue") {}.background(.blue)\n'
                "        }.padding(16)\n"
                "    }\n}\n",
                encoding="utf-8",
            )
            (clean_btn_icon / "platform/apple/ios/App/ValidPrimaryActionLabelView.swift").write_text(
                "import SwiftUI\nimport Tokens\nstruct ValidPrimaryActionLabelView: View {\n"
                "    var body: some View {\n"
                "        VStack(spacing: 12) {\n"
                '            Button {} label: { Text("Go").unpolarFont(.text).background(.blue) }.background(.blue)\n'
                "        }.padding(16)\n"
                "    }\n}\n",
                encoding="utf-8",
            )
            ok_proc, ok_report = _run_visual_helper(clean_btn_icon, "ios", Path(tmp) / "out-clean-btn-icon")
            self.assertEqual(ok_proc.returncode, 0, ok_report)
            self.assertEqual(ok_report["findings"], [])

            sheet_fixture = _copy_visual_fixture(Path(tmp), "button-sheet-sat")
            (sheet_fixture / "platform/apple/ios/App/ButtonSheetSaturatedView.swift").write_text(
                "import SwiftUI\nimport Tokens\nstruct ButtonSheetSaturatedView: View {\n"
                "    @State private var open = false\n"
                "    var body: some View {\n"
                '        Button("Open") { open = true }.sheet(isPresented: $open) {\n'
                '            VStack { Text("Sheet").unpolarFont(.text) }.background(.red)\n'
                "        }\n"
                "    }\n}\n",
                encoding="utf-8",
            )
            sheet_proc, sheet_report = _run_visual_helper(sheet_fixture, "ios", Path(tmp) / "out-sheet-sat")
            self.assertEqual(sheet_proc.returncode, 1)
            self.assertTrue(any(f["criterion"] == "saturated-color" for f in sheet_report["findings"]))

            two_btn_fixture = _copy_visual_fixture(Path(tmp), "two-sat-buttons")
            (two_btn_fixture / "platform/apple/ios/App/TwoPrimaryButtonsView.swift").write_text(
                "import SwiftUI\nimport Tokens\nstruct TwoPrimaryButtonsView: View {\n"
                "    var body: some View {\n"
                "        VStack(spacing: 12) {\n"
                '            Button("Save") {}.background(.blue)\n'
                '            Button("Publish") {}.background(.green)\n'
                "        }.padding(16)\n"
                "    }\n}\n",
                encoding="utf-8",
            )
            two_btn_proc, two_btn_report = _run_visual_helper(two_btn_fixture, "ios", Path(tmp) / "out-two-buttons")
            self.assertEqual(two_btn_proc.returncode, 1)
            self.assertTrue(any(f["criterion"] == "saturated-color" for f in two_btn_report["findings"]))

            for label, expr in (
                ("plain", 'Text("Clipped").unpolarFont(.text).frame(width: 140, height: 22)'),
                ("qualified", 'SwiftUI.Text("Clipped").unpolarFont(.text).frame(width: 140, height: 22)'),
            ):
                fixed_fixture = _copy_visual_fixture(Path(tmp), f"text-fixed-{label}")
                (fixed_fixture / "platform/apple/ios/App/TextFixedFrameView.swift").write_text(
                    "import SwiftUI\nimport Tokens\nstruct TextFixedFrameView: View {\n"
                    f"    var body: some View {{ {expr} }}\n"
                    "}\n",
                    encoding="utf-8",
                )
                bad_proc, bad_report = _run_visual_helper(fixed_fixture, "ios", Path(tmp) / f"out-fixed-{label}")
                self.assertEqual(bad_proc.returncode, 1, label)
                self.assertTrue(any(f["criterion"] == "no-truncated-text" for f in bad_report["findings"]), label)

    def test_nightly_visual_review_builds_web_extension_before_capture(self) -> None:
        """Regression test: Nightly STYLE-01 builds platform/web-extension/dist before capture and reports shutdown failures."""
        nightly_text = (REPO_ROOT / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        self.assertIn("make check-web-extension", nightly_text)
        self.assertLess(nightly_text.index("make check-web-extension"), nightly_text.index("make check-visual-reports"))

        from unittest import mock

        from tools.repo import visual_review_runtime as vrr

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _copy_visual_fixture(Path(tmp), "web-ext-prebuild")
            call_order: list[str] = []

            def fake_web_ext_ok(_root: Path) -> object:
                call_order.append("web_ext")
                return mock.Mock(ok=True, errors=[])

            def fake_macos_capture(
                *_args: object, **_kwargs: object
            ) -> tuple[dict[str, Path], list[dict[str, object]], list[str]]:
                call_order.append("macos_capture")
                return {}, [{"route": "macos", "capture_mode": "native-macos", "status": "pass"}], []

            # (a) Successful prebuild runs before native capture even without a package.json guard.
            with (
                mock.patch.object(vrr, "build_and_check_web_extension", side_effect=fake_web_ext_ok),
                mock.patch.object(vrr, "_run_macos_capture", side_effect=fake_macos_capture),
            ):
                vrr.run_visual_review(
                    fixture,
                    vrr.VisualAuditPolicy(app="macos", skill_name="macos-app-visual"),
                    output_dir=Path(tmp) / "out-ok",
                    routes=("macos",),
                )
            self.assertEqual(call_order, ["web_ext", "macos_capture"])

            # (b) Failed prebuild stops before xcodebuild capture and records route failure.
            call_order.clear()
            with (
                mock.patch.object(
                    vrr,
                    "build_and_check_web_extension",
                    return_value=mock.Mock(ok=False, errors=["missing dist"]),
                ),
                mock.patch.object(vrr, "_run_macos_capture", side_effect=fake_macos_capture) as m_cap,
            ):
                rc, rep = vrr.run_visual_review(
                    fixture,
                    vrr.VisualAuditPolicy(app="macos", skill_name="macos-app-visual"),
                    output_dir=Path(tmp) / "out-fail",
                    routes=("macos",),
                )
            self.assertEqual(rc, 1)
            self.assertEqual(rep["overall_status"], "fail")
            m_cap.assert_not_called()
            self.assertTrue(any("missing dist" in e for e in rep.get("capture_errors", [])))

            # (c) iOS simulator capture runs simctl shutdown in finally and reports non-zero shutdown failures.
            sim_cmds: list[list[str]] = []

            def fake_run_cmd(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
                sim_cmds.append(cmd)
                if "shutdown" in cmd:
                    return subprocess.CompletedProcess(args=cmd, returncode=1, stdout="", stderr="shutdown timeout")
                return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

            with (
                mock.patch.object(
                    vrr,
                    "_select_ios_simulator_pair",
                    return_value=(("u-iphone", "iPhone Air", "iOS 26.5"), ("u-ipad", "iPad Air", "iOS 26.5")),
                ),
                mock.patch.object(vrr, "_run_cmd", side_effect=fake_run_cmd),
                mock.patch.object(vrr, "_run_xcodebuild_capture", return_value=({}, None)),
            ):
                _, routes, errs = vrr._run_ios_simulator_capture(
                    fixture,
                    Path(tmp) / "ios-caps",
                    extra_roots=(fixture,),
                )
            self.assertTrue(any("shutdown" in c and "u-iphone" in c for c in sim_cmds))
            self.assertTrue(any("simctl shutdown iphone failed" in e for e in errs))
            self.assertEqual(routes[0]["status"], "fail")
