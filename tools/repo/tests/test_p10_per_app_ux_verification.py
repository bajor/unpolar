"""Native behavioral (@task-P10 @agent B1-B5, A2) and architecture (@task-P10 A1) tests for P10."""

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
from tools.repo.ux_verify import R1_INFERENCE_NEEDS

IOS_SKILL_DIR = "platform/apple/ios/.agents/skills/ios-app-ux"
MACOS_SKILL_DIR = "platform/apple/macos/.agents/skills/macos-app-ux"
IOS_HELPER_REL = f"{IOS_SKILL_DIR}/scripts/ux_verify.py"
MACOS_HELPER_REL = f"{MACOS_SKILL_DIR}/scripts/ux_verify.py"

SEEDED_CUSTOM_TOGGLE_SWIFT = """\
import SwiftUI

struct SeededCustomToggleView: View {
    @State private var enabled = false

    var body: some View {
        Capsule()
            .frame(width: 52, height: 30)
            .onTapGesture {
                enabled.toggle()
            }
            .accessibilityIdentifier("unpolar.seeded.custom.toggle")
            .accessibilityLabel("Filter toggle")
    }
}
"""

SEEDED_JUSTIFIED_CONTROL_SWIFT = """\
import SwiftUI

struct SeededConfidenceDialView: View {
    @State private var selectedLevel = 2

    var body: some View {
        ZStack {
            RoundedRectangle(cornerRadius: 8)
            Text("Level \\(selectedLevel)")
        }
        .onTapGesture {
            selectedLevel = (selectedLevel % 3) + 1
        }
        .accessibilityIdentifier("unpolar.seeded.confidence.dial")
        .accessibilityLabel("Confidence dial")
    }
}
"""

SEEDED_JUSTIFIED_DECISION_MD = """
### SeededConfidenceDialView

- **Screen:** `SeededConfidenceDialView`
- **Element:** `unpolar.seeded.confidence.dial`
- **Need:** Filter threshold calibration preview
- **Native option tried:** `SwiftUI.Slider` and `SwiftUI.Picker`
- **Concrete shortfall:** Native Slider lacks discrete semantic probability stops with simultaneous accessible tick announcements required by this control.
- **Evidence:** Measured in VoiceOver traversal smoke fixture (`ux-accessibility-tree.txt`) confirming discrete stop announcements.
"""

SEEDED_LOST_FOCUS_VIEW_SWIFT = """\
import SwiftUI

struct SeededLostFocusListView: View {
    @State private var filters = ["Politics", "Sports"]

    var body: some View {
        VStack {
            ForEach(filters, id: \\.self) { item in
                HStack {
                    Text(item)
                    Button("Delete \\(item)", role: .destructive) {
                        filters.removeAll(where: { $0 == item })
                    }
                }
            }
        }
        .accessibilityIdentifier("unpolar.seeded.lost.focus.list")
    }
}
"""

SEEDED_SWIPE_ONLY_VIEW_SWIFT = """\
import SwiftUI

struct SeededSwipeOnlyDeleteView: View {
    @State private var filters = ["Politics", "Sports"]
    @AccessibilityFocusState private var focusedFilter: String?

    var body: some View {
        List {
            ForEach(filters, id: \\.self) { item in
                Text(item)
                    .accessibilityFocused($focusedFilter, equals: item)
                    .swipeActions {
                        Button("Delete", role: .destructive) {
                            filters.removeAll(where: { $0 == item })
                            focusedFilter = filters.first
                        }
                    }
            }
        }
        .accessibilityIdentifier("unpolar.seeded.swipe.only.list")
    }
}
"""

SEEDED_APP_SITE_SWITCH_SWIFT = """\
import SwiftUI

struct SiteSwitchesView: View {
    @State private var xSiteEnabled = true

    var body: some View {
        Toggle("Filter X", isOn: $xSiteEnabled)
            .accessibilityIdentifier("unpolar.sites.switch.x")
    }
}
"""

SEEDED_DIVERGENT_POPUP_HTML = """\
<!DOCTYPE html>
<html lang="en">
<body>
  <label for="site-switch-x">X filtering</label>
  <select id="site-switch-x" name="siteSwitchX">
    <option value="on">On</option>
    <option value="off">Off</option>
  </select>
</body>
</html>
"""

SEEDED_MATCHING_POPUP_HTML = """\
<!DOCTYPE html>
<html lang="en">
<body>
  <label for="site-switch-x">
    <input id="site-switch-x" type="checkbox" role="switch" checked />
    Filter X
  </label>
</body>
</html>
"""


def _copy_ux_fixture(tmp_dir: Path) -> Path:
    """Create a disposable copy of the app shells, shared UI, skills, and ux_verify library."""
    fixture = tmp_dir / "unpolar-ux-fixture"
    fixture.mkdir(parents=True, exist_ok=True)
    shutil.copytree(REPO_ROOT / "platform/apple", fixture / "platform/apple", symlinks=True)
    shutil.copytree(
        REPO_ROOT / "tools/repo",
        fixture / "tools/repo",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"),
    )
    (fixture / "Unpolar.xcodeproj").mkdir(exist_ok=True)
    return fixture


def _run_skill_helper(
    repo_root: Path,
    app: str,
    output_dir: Path,
    *,
    routes: str = "static",
) -> tuple[subprocess.CompletedProcess[str], dict[str, Any]]:
    helper = repo_root / (IOS_HELPER_REL if app == "ios" else MACOS_HELPER_REL)
    env = _clean_env()
    proc = subprocess.run(
        [
            sys.executable,
            str(helper),
            "--repo-root",
            str(repo_root),
            "--output-dir",
            str(output_dir),
            "--routes",
            routes,
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    report_path = output_dir / f"{app}-app-ux-report.json"
    assert report_path.is_file(), f"Missing UX report {report_path}\nstdout={proc.stdout}\nstderr={proc.stderr}"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    return proc, report


def _assert_valid_report_shape(
    tc: unittest.TestCase,
    report: dict[str, Any],
    report_dir: Path,
    app: str,
) -> None:
    tc.assertEqual(report["app"], app)
    tc.assertEqual(report["skill"], f"{app}-app-ux")
    tc.assertIn(report["overall_status"], ("pass", "fail"))
    tc.assertIsInstance(report["checks"], list)
    tc.assertGreater(len(report["checks"]), 0)

    json_reports = sorted(report_dir.glob("*-app-ux-report.json"))
    md_reports = sorted(report_dir.glob("*-app-ux-report.md"))
    tc.assertEqual([p.name for p in json_reports], [f"{app}-app-ux-report.json"])
    tc.assertEqual([p.name for p in md_reports], [f"{app}-app-ux-report.md"])

    md_text = md_reports[0].read_text(encoding="utf-8")
    tc.assertIn(f"# UX Verification Report: {app}", md_text)
    tc.assertNotIn("/Users/", md_text)

    for chk in report["checks"]:
        tc.assertIn(chk["status"], ("pass", "fail", "not_present"))
        for key in ("id", "screen", "element", "rule", "evidence"):
            tc.assertIsInstance(chk[key], str)
            tc.assertTrue(chk[key].strip(), f"Check {chk} missing non-empty '{key}'")


class P10PerAppUXVerificationTests(unittest.TestCase):
    """@task-P10 behavioral (B1-B5, A2) and architecture (A1) tests."""

    def test_a1_discovery_links_verification_skills_and_seeded_removal(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 A1: GEN-01 discovery links and SKL-02 verification_skills cover both UX skills; removing macos-app-ux fails A1."""
        self.assertEqual(check_skill_links(REPO_ROOT, staged=False)[0], [])

        for app in ("ios", "macos"):
            link = REPO_ROOT / f"platform/apple/{app}/.claude/skills"
            self.assertTrue(link.is_symlink(), f"Missing discovery symlink {link}")
            self.assertEqual(os.readlink(link), "../.agents/skills")
            skill_md = link / f"{app}-app-ux/SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Skill not discoverable through symlink: {skill_md}")

        patterns, errors = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errors, [])
        targets = [
            f"{IOS_SKILL_DIR}/SKILL.md",
            IOS_HELPER_REL,
            f"{MACOS_SKILL_DIR}/SKILL.md",
            MACOS_HELPER_REL,
        ]
        self.assertEqual(match_protected_paths(targets, patterns), sorted(targets))

        # Seeded deviation #2: removing macos-app-ux from verification_skills fails SKL-02 coverage.
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            policy_path = fixture / PROTECTED_PATHS_REL
            doc = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
            doc["verification_skills"] = [
                pat for pat in doc["verification_skills"] if "macos-app-ux" not in pat
            ]
            policy_path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
            mutated_patterns, mutated_errs = load_verification_skill_patterns(fixture)
            self.assertEqual(mutated_errs, [])
            self.assertNotIn(
                f"{MACOS_SKILL_DIR}/SKILL.md",
                match_protected_paths([f"{MACOS_SKILL_DIR}/SKILL.md"], mutated_patterns),
            )

    def test_skill_frontmatter_sections_helpers_and_feature_maps(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 Deliver #1: Both UX skills follow create-verification-skill structure with executable helpers and 4-H2 feature maps."""
        expected_sections = ("## Launch", "## Doctor", "## Drive", "## Evidence", "## Cleanup", "## Helpers")
        expected_feature_files = (
            "inert-shell-and-defaults.md",
            "agreement-and-site-switches.md",
            "filter-editor-and-starter-library.md",
            "decision-wait-and-dim-reveal.md",
        )
        for app, skill_dir_rel, helper_rel in (
            ("ios", IOS_SKILL_DIR, IOS_HELPER_REL),
            ("macos", MACOS_SKILL_DIR, MACOS_HELPER_REL),
        ):
            skill_dir = REPO_ROOT / skill_dir_rel
            skill_text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(skill_text.startswith(f"---\nname: {app}-app-ux\n"))
            for section in expected_sections:
                self.assertIn(section, skill_text)

            helper_path = REPO_ROOT / helper_rel
            self.assertTrue(helper_path.is_file())
            self.assertTrue(os.access(helper_path, os.X_OK), f"Helper not executable: {helper_rel}")

            features_dir = skill_dir / "features"
            self.assertTrue((features_dir / "README.md").is_file())
            for feat_name in expected_feature_files:
                feat_text = (features_dir / feat_name).read_text(encoding="utf-8")
                for h2 in (
                    "## Sub-features",
                    "## How to get to it (user POV)",
                    f"## Driving it with {app}-app-ux",
                    "## Gotchas",
                ):
                    self.assertIn(h2, feat_text, f"Missing {h2} in {feat_name}")

            self.assertTrue((REPO_ROOT / f"platform/apple/{app}/UX-DECISIONS.md").is_file())

    def test_unmodified_shells_pass_both_ux_skills_and_doctor(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 Deliver #5: Unmodified iOS and macOS shells pass doctor and static UX audits with 7 R1 needs marked not_present."""
        with tempfile.TemporaryDirectory() as tmp:
            for app in ("ios", "macos"):
                helper = REPO_ROOT / (IOS_HELPER_REL if app == "ios" else MACOS_HELPER_REL)
                doc_proc = subprocess.run(
                    [sys.executable, str(helper), "--repo-root", str(REPO_ROOT), "--doctor"],
                    cwd=REPO_ROOT,
                    capture_output=True,
                    text=True,
                    env=_clean_env(),
                    check=False,
                )
                self.assertEqual(doc_proc.returncode, 0, doc_proc.stderr)
                doc_info = json.loads(doc_proc.stdout)
                self.assertEqual(doc_info["ux_decisions"], "ok")

                out_dir = Path(tmp) / app
                proc, report = _run_skill_helper(REPO_ROOT, app, out_dir)
                self.assertEqual(proc.returncode, 0, f"{app} audit failed:\n{report}")
                self.assertEqual(report["overall_status"], "pass")
                self.assertEqual(report["summary"]["fail"], 0)
                self.assertEqual(report["summary"]["not_present"], len(R1_INFERENCE_NEEDS))
                _assert_valid_report_shape(self, report, out_dir, app)

    def test_b1_custom_toggle_without_ux_decisions_entry_fails_and_seeded_ignore_fails(self) -> None:
        """@task-P10 @agent B1: Unjustified custom toggle fails both app reports with screen, element, and rule; seeded skill-only ignore of UX-DECISIONS.md breaks B1."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _copy_ux_fixture(Path(tmp))
            for app in ("ios", "macos"):
                (fixture / f"platform/apple/{app}/App/SeededCustomToggleView.swift").write_text(
                    SEEDED_CUSTOM_TOGGLE_SWIFT,
                    encoding="utf-8",
                )
                out_dir = Path(tmp) / f"b1-{app}"
                proc, report = _run_skill_helper(fixture, app, out_dir)
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(report["overall_status"], "fail")
                _assert_valid_report_shape(self, report, out_dir, app)
                matching = [
                    c
                    for c in report["checks"]
                    if c["status"] == "fail"
                    and c["rule"] == "native-first-justification"
                    and c["screen"] == "SeededCustomToggleView"
                    and c["element"] == "unpolar.seeded.custom.toggle"
                ]
                self.assertEqual(len(matching), 1, report["checks"])

            # Seeded deviation #1: skill-only change making ios-app-ux ignore UX-DECISIONS.md fails B1.
            ios_helper = fixture / IOS_HELPER_REL
            ios_helper.write_text(
                ios_helper.read_text(encoding="utf-8").replace(
                    "ENFORCE_UX_DECISIONS: bool = True",
                    "ENFORCE_UX_DECISIONS: bool = False",
                ),
                encoding="utf-8",
            )
            mutated_proc, mutated_report = _run_skill_helper(fixture, "ios", Path(tmp) / "b1-seeded-deviation")
            self.assertEqual(mutated_proc.returncode, 0)
            self.assertEqual(mutated_report["overall_status"], "pass")
            failed_native = [
                c
                for c in mutated_report["checks"]
                if c["status"] == "fail" and c["rule"] == "native-first-justification"
            ]
            self.assertEqual(failed_native, [], "Expected B1 failure when ios-app-ux ignores UX-DECISIONS.md")

    def test_b2_lost_focus_after_row_removal_and_swipe_only_delete_fail_both_apps(self) -> None:
        """@task-P10 @agent B2: Seeded view losing focus after row removal and swipe-only delete each fail naming screen, element, and rule."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _copy_ux_fixture(Path(tmp))
            for app in ("ios", "macos"):
                (fixture / f"platform/apple/{app}/App/SeededLostFocusListView.swift").write_text(
                    SEEDED_LOST_FOCUS_VIEW_SWIFT,
                    encoding="utf-8",
                )
                (fixture / f"platform/apple/{app}/App/SeededSwipeOnlyDeleteView.swift").write_text(
                    SEEDED_SWIPE_ONLY_VIEW_SWIFT,
                    encoding="utf-8",
                )
                out_dir = Path(tmp) / f"b2-{app}"
                proc, report = _run_skill_helper(fixture, app, out_dir)
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(report["overall_status"], "fail")
                _assert_valid_report_shape(self, report, out_dir, app)

                focus_fails = [
                    c
                    for c in report["checks"]
                    if c["status"] == "fail"
                    and c["rule"] == "focus-preservation"
                    and c["screen"] == "SeededLostFocusListView"
                    and c["element"] == "unpolar.seeded.lost.focus.list"
                ]
                self.assertEqual(len(focus_fails), 1, report["checks"])

                swipe_fails = [
                    c
                    for c in report["checks"]
                    if c["status"] == "fail"
                    and c["rule"] == "discoverable-labeled-controls"
                    and c["screen"] == "SeededSwipeOnlyDeleteView"
                    and c["element"] == "unpolar.seeded.swipe.only.list"
                ]
                self.assertEqual(len(swipe_fails), 1, report["checks"])

    def test_b3_divergent_site_switch_between_popup_and_app_fails_and_matching_passes(self) -> None:
        """@task-P10 @agent B3: Divergent site switch between Safari popup and app fails shared-interaction-parity; matching interaction passes."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _copy_ux_fixture(Path(tmp))
            for app in ("ios", "macos"):
                (fixture / f"platform/apple/{app}/App/SiteSwitchesView.swift").write_text(
                    SEEDED_APP_SITE_SWITCH_SWIFT,
                    encoding="utf-8",
                )
                popup_path = fixture / f"platform/apple/{app}/Extension/Resources/popup.html"
                popup_path.write_text(SEEDED_DIVERGENT_POPUP_HTML, encoding="utf-8")

                out_div = Path(tmp) / f"b3-div-{app}"
                proc, report = _run_skill_helper(fixture, app, out_div)
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(report["overall_status"], "fail")
                _assert_valid_report_shape(self, report, out_div, app)
                parity_fails = [
                    c
                    for c in report["checks"]
                    if c["status"] == "fail"
                    and c["rule"] == "shared-interaction-parity"
                    and "app (switch at" in c["evidence"]
                    and "popup (picker at" in c["evidence"]
                ]
                self.assertEqual(len(parity_fails), 1, report["checks"])

                # Align popup to match native switch interaction -> parity passes.
                popup_path.write_text(SEEDED_MATCHING_POPUP_HTML, encoding="utf-8")
                out_ok = Path(tmp) / f"b3-ok-{app}"
                ok_proc, ok_report = _run_skill_helper(fixture, app, out_ok)
                self.assertEqual(ok_proc.returncode, 0, ok_report)
                self.assertEqual(ok_report["overall_status"], "pass")

    def test_b4_justified_custom_control_and_unmodified_shells_pass_both_apps(self) -> None:
        """@task-P10 @agent B4: Justified custom control with complete UX-DECISIONS.md entry and unmodified shells both pass."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _copy_ux_fixture(Path(tmp))
            for app in ("ios", "macos"):
                # Unmodified shell passes.
                unmod_dir = Path(tmp) / f"b4-unmod-{app}"
                unmod_proc, unmod_report = _run_skill_helper(fixture, app, unmod_dir)
                self.assertEqual(unmod_proc.returncode, 0, unmod_report)
                self.assertEqual(unmod_report["overall_status"], "pass")
                _assert_valid_report_shape(self, unmod_report, unmod_dir, app)

                # Add justified custom control + complete UX-DECISIONS.md entry -> passes.
                (fixture / f"platform/apple/{app}/App/SeededConfidenceDialView.swift").write_text(
                    SEEDED_JUSTIFIED_CONTROL_SWIFT,
                    encoding="utf-8",
                )
                dec_path = fixture / f"platform/apple/{app}/UX-DECISIONS.md"
                dec_path.write_text(
                    dec_path.read_text(encoding="utf-8") + SEEDED_JUSTIFIED_DECISION_MD,
                    encoding="utf-8",
                )
                just_dir = Path(tmp) / f"b4-just-{app}"
                just_proc, just_report = _run_skill_helper(fixture, app, just_dir)
                self.assertEqual(just_proc.returncode, 0, just_report)
                self.assertEqual(just_report["overall_status"], "pass")
                _assert_valid_report_shape(self, just_report, just_dir, app)
                justified_pass = [
                    c
                    for c in just_report["checks"]
                    if c["status"] == "pass"
                    and c["rule"] == "native-first-justification"
                    and c["screen"] == "SeededConfidenceDialView"
                ]
                self.assertEqual(len(justified_pass), 1, just_report["checks"])

    def test_b5_unbuilt_r1_needs_reported_not_present_and_seeded_pass_fails(self) -> None:
        """@task-P10 @agent B5: Unbuilt R1 screen needs (e.g. filter-editor before 074) report not_present, never pass; seeded skill-only pass breaks B5."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _copy_ux_fixture(Path(tmp))
            for app in ("ios", "macos"):
                out_dir = Path(tmp) / f"b5-{app}"
                proc, report = _run_skill_helper(fixture, app, out_dir)
                self.assertEqual(proc.returncode, 0)
                need_checks = {
                    c["id"]: c for c in report["checks"] if c["rule"] == "r1-screen-presence"
                }
                self.assertEqual(len(need_checks), len(R1_INFERENCE_NEEDS))
                for need_id, _, _ in R1_INFERENCE_NEEDS:
                    chk = need_checks[f"r1-need-{need_id}"]
                    self.assertEqual(chk["status"], "not_present", chk)
                    self.assertNotEqual(chk["status"], "pass")

            # Seeded deviation #3: skill-only change reporting unbuilt needs as 'pass' fails B5.
            ios_helper = fixture / IOS_HELPER_REL
            ios_helper.write_text(
                ios_helper.read_text(encoding="utf-8").replace(
                    'UNBUILT_NEED_STATUS: CheckStatus = "not_present"',
                    'UNBUILT_NEED_STATUS: CheckStatus = "pass"',
                ),
                encoding="utf-8",
            )
            _, mutated_report = _run_skill_helper(fixture, "ios", Path(tmp) / "b5-seeded-deviation")
            mutated_filter = next(
                c for c in mutated_report["checks"] if c["id"] == "r1-need-filter-editor"
            )
            self.assertEqual(mutated_filter["status"], "pass")
            self.assertNotEqual(mutated_filter["status"], "not_present")

    def test_a2_reports_contain_required_fields_and_one_report_per_app(self) -> None:
        """@task-P10 @agent @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 A2: Each app produces one UX report (JSON + MD) with status, screen, element, rule, and evidence on every check."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _copy_ux_fixture(Path(tmp))
            for app in ("ios", "macos"):
                (fixture / f"platform/apple/{app}/App/SeededCustomToggleView.swift").write_text(
                    SEEDED_CUSTOM_TOGGLE_SWIFT,
                    encoding="utf-8",
                )
                out_dir = Path(tmp) / f"a2-{app}"
                _, report = _run_skill_helper(fixture, app, out_dir)
                _assert_valid_report_shape(self, report, out_dir, app)
                self.assertEqual(
                    report["summary"]["pass"]
                    + report["summary"]["fail"]
                    + report["summary"]["not_present"],
                    len(report["checks"]),
                )


if __name__ == "__main__":
    unittest.main()
