"""Native behavioral (@task-P10 B1-B5, A1-A2) and seeded-deviation tests for P10."""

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
from tools.repo.ux_verify import (
    R1_INFERENCE_NEEDS,
    _evaluate_captured_accessibility,
    sanitize_evidence_text,
)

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

SEEDED_BUTTON_CAPSULE_TOGGLE_SWIFT = """\
import SwiftUI

struct SeededButtonToggleView: View {
    @State private var on = false

    var body: some View {
        Button(action: { on.toggle() }) {
            Capsule()
                .frame(width: 48, height: 28)
        }
        .accessibilityIdentifier("unpolar.seeded.button.toggle")
        .accessibilityLabel("Site toggle")
    }
}
"""

SEEDED_MV3_DIV_TOGGLE_HTML = """\
<!DOCTYPE html>
<html lang="en">
<body>
  <div id="x-toggle" class="toggle">Filter X</div>
  <script src="popup.js"></script>
</body>
</html>
"""

SEEDED_MV3_DIV_TOGGLE_JS = """\
document.getElementById("x-toggle").addEventListener("click", () => {});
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
- **Evidence:** Measured in VoiceOver traversal smoke fixture confirming discrete stop announcements.
"""

SEEDED_WRONG_SCREEN_DECISION_MD = """
### SeededConfidenceDialView

- **Screen:** `DifferentScreenView`
- **Element:** `unpolar.seeded.confidence.dial`
- **Need:** Filter threshold calibration preview
- **Native option tried:** `SwiftUI.Slider`
- **Concrete shortfall:** Wrong screen name must not justify SeededConfidenceDialView.
- **Evidence:** Synthetic negative test fixture.
"""

SEEDED_LOST_FOCUS_VIEW_SWIFT = """\
import SwiftUI

struct SeededLostFocusListView: View {
    @State private var filters = ["Politics", "Sports"]
    @FocusState private var unrelatedSearchFocused: Bool

    var body: some View {
        VStack {
            TextField("Search", text: .constant(""))
                .focused($unrelatedSearchFocused)
            ForEach(filters, id: \\.self) { item in
                HStack {
                    Text(item)
                    Button("Delete \\(item)", role: .destructive) {
                        filters.removeAll(where: { $0 == item })
                        unrelatedSearchFocused = false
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
  <label for="unrelated-pref"><input id="unrelated-pref" type="checkbox" /> Compact mode</label>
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


def _copy_ux_fixture(tmp_dir: Path, name: str = "unpolar-ux-fixture") -> Path:
    """Create a disposable copy of the app shells, shared UI, skills, and ux_verify library."""
    fixture = tmp_dir / name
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
        env=_clean_env(),
        check=False,
    )
    report_path = output_dir / f"{app}-app-ux-report.json"
    assert report_path.is_file(), f"Missing UX report {report_path}\nstdout={proc.stdout}\nstderr={proc.stderr}"
    return proc, json.loads(report_path.read_text(encoding="utf-8"))


def _assert_a2_report_contract(
    tc: unittest.TestCase,
    report: dict[str, Any],
    report_dir: Path,
    app: str,
) -> None:
    """Assert A2: one report per app where every check carries status, screen, element, rule, and evidence."""
    tc.assertEqual(report["app"], app)
    tc.assertEqual(report["skill"], f"{app}-app-ux")
    tc.assertIn(report["overall_status"], ("pass", "fail"))
    tc.assertEqual(
        report["summary"]["pass"] + report["summary"]["fail"] + report["summary"]["not_present"],
        len(report["checks"]),
    )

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


def _assert_b1_fails_custom_toggle(
    tc: unittest.TestCase,
    proc: subprocess.CompletedProcess[str],
    report: dict[str, Any],
    *,
    screen: str,
    element: str,
) -> None:
    tc.assertEqual(proc.returncode, 1)
    tc.assertEqual(report["overall_status"], "fail")
    matching = [
        c
        for c in report["checks"]
        if c["status"] == "fail"
        and c["rule"] == "native-first-justification"
        and c["screen"] == screen
        and c["element"] == element
    ]
    tc.assertEqual(len(matching), 1, report["checks"])


def _assert_b5_unbuilt_needs_not_present(tc: unittest.TestCase, report: dict[str, Any]) -> None:
    need_checks = {c["id"]: c for c in report["checks"] if c["rule"] == "r1-screen-presence"}
    tc.assertEqual(len(need_checks), len(R1_INFERENCE_NEEDS))
    for need_id, _, _ in R1_INFERENCE_NEEDS:
        tc.assertEqual(need_checks[f"r1-need-{need_id}"]["status"], "not_present")


class P10PerAppUXVerificationTests(unittest.TestCase):
    """@task-P10 behavioral (B1-B5, A1-A2) and seeded-deviation verification."""

    def test_a1_discovery_links_verification_skills_structure_and_ci_artifact(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 A1: GEN-01 discovery links, SKL-02 verification_skills, create-verification-skill structure, CI artifact upload, and seeded removal of macos-app-ux."""
        self.assertEqual(check_skill_links(REPO_ROOT, staged=False)[0], [])

        expected_sections = ("## Launch", "## Doctor", "## Drive", "## Evidence", "## Cleanup", "## Helpers")
        expected_features = (
            "inert-shell-and-defaults.md",
            "agreement-and-site-switches.md",
            "filter-editor-and-starter-library.md",
            "decision-wait-and-dim-reveal.md",
        )
        for app, skill_dir_rel, helper_rel in (
            ("ios", IOS_SKILL_DIR, IOS_HELPER_REL),
            ("macos", MACOS_SKILL_DIR, MACOS_HELPER_REL),
        ):
            link = REPO_ROOT / f"platform/apple/{app}/.claude/skills"
            self.assertTrue(link.is_symlink(), f"Missing discovery symlink {link}")
            self.assertEqual(os.readlink(link), "../.agents/skills")
            skill_md = link / f"{app}-app-ux/SKILL.md"
            skill_text = skill_md.read_text(encoding="utf-8")
            self.assertTrue(skill_text.startswith(f"---\nname: {app}-app-ux\n"))
            for section in expected_sections:
                self.assertIn(section, skill_text)

            helper_path = REPO_ROOT / helper_rel
            self.assertTrue(helper_path.is_file() and os.access(helper_path, os.X_OK))
            self.assertTrue((REPO_ROOT / f"platform/apple/{app}/UX-DECISIONS.md").is_file())
            features_dir = REPO_ROOT / skill_dir_rel / "features"
            self.assertTrue((features_dir / "README.md").is_file())
            for feat_name in expected_features:
                feat_text = (features_dir / feat_name).read_text(encoding="utf-8")
                for h2 in (
                    "## Sub-features",
                    "## How to get to it (user POV)",
                    f"## Driving it with {app}-app-ux",
                    "## Gotchas",
                ):
                    self.assertIn(h2, feat_text)

        patterns, errors = load_verification_skill_patterns(REPO_ROOT)
        self.assertEqual(errors, [])
        targets = [
            f"{IOS_SKILL_DIR}/SKILL.md",
            IOS_HELPER_REL,
            f"{MACOS_SKILL_DIR}/SKILL.md",
            MACOS_HELPER_REL,
        ]
        self.assertEqual(match_protected_paths(targets, patterns), sorted(targets))

        ci_text = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("make check-ux-reports", ci_text)
        self.assertIn("actions/upload-artifact@", ci_text)
        self.assertIn("build/ux-verification/", ci_text)

        # Seeded deviation #2: removing macos-app-ux from verification_skills fails A1.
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

    def test_b1_unjustified_custom_controls_fail_right_app_and_seeded_ignore_breaks_b1(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 B1 A2: Unjustified custom toggles (gesture, Button+Capsule, MV3 div) fail only the affected app's report; skill-only ignore of UX-DECISIONS.md breaks B1."""
        cases = (
            ("gesture", {"App/SeededCustomToggleView.swift": SEEDED_CUSTOM_TOGGLE_SWIFT}, "SeededCustomToggleView", "unpolar.seeded.custom.toggle"),
            ("button-action-capsule", {"App/SeededButtonToggleView.swift": SEEDED_BUTTON_CAPSULE_TOGGLE_SWIFT}, "SeededButtonToggleView", "unpolar.seeded.button.toggle"),
            ("mv3-js-listener-div", {"Extension/Resources/popup.html": SEEDED_MV3_DIV_TOGGLE_HTML, "Extension/Resources/popup.js": SEEDED_MV3_DIV_TOGGLE_JS}, "SafariExtensionPopup", "x-toggle"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for app in ("ios", "macos"):
                other = "macos" if app == "ios" else "ios"
                for case_name, files_map, screen, element in cases:
                    with self.subTest(app=app, case=case_name):
                        fixture = _copy_ux_fixture(Path(tmp), f"b1-{app}-{case_name}")
                        for rel_subpath, content in files_map.items():
                            (fixture / f"platform/apple/{app}/{rel_subpath}").write_text(content, encoding="utf-8")

                        out_app = Path(tmp) / f"out-{app}-{case_name}"
                        proc, report = _run_skill_helper(fixture, app, out_app)
                        _assert_a2_report_contract(self, report, out_app, app)
                        _assert_b1_fails_custom_toggle(self, proc, report, screen=screen, element=element)

                        # Cross-app isolation: the unmodified sibling app stays passing.
                        out_other = Path(tmp) / f"out-{other}-clean-{case_name}"
                        other_proc, other_report = _run_skill_helper(fixture, other, out_other)
                        self.assertEqual(other_proc.returncode, 0, other_report)
                        self.assertEqual(other_report["overall_status"], "pass")

            # Seeded deviation #1: skill-only edit making ios-app-ux ignore UX-DECISIONS.md causes B1 to fail.
            dev_fixture = _copy_ux_fixture(Path(tmp), "b1-deviation")
            (dev_fixture / "platform/apple/ios/App/SeededCustomToggleView.swift").write_text(
                SEEDED_CUSTOM_TOGGLE_SWIFT,
                encoding="utf-8",
            )
            ios_helper = dev_fixture / IOS_HELPER_REL
            ios_helper.write_text(
                ios_helper.read_text(encoding="utf-8").replace(
                    "code, report = run_ux_audit(root, policy, output_dir=output_dir, routes=routes)",
                    "code, report = run_ux_audit(root, policy, output_dir=output_dir, routes=routes)\n"
                    "    for c in report['checks']:\n"
                    "        if c['rule'] == 'native-first-justification':\n"
                    "            c['status'] = 'pass'\n"
                    "    report['summary']['fail'] = sum(1 for c in report['checks'] if c['status'] == 'fail')\n"
                    "    report['summary']['pass'] = sum(1 for c in report['checks'] if c['status'] == 'pass')\n"
                    "    report['overall_status'] = 'fail' if report['summary']['fail'] else 'pass'\n"
                    "    (output_dir / 'ios-app-ux-report.json').write_text(json.dumps(report, indent=2))\n"
                    "    code = 0 if report['overall_status'] == 'pass' else 1",
                ),
                encoding="utf-8",
            )
            dev_proc, dev_report = _run_skill_helper(dev_fixture, "ios", Path(tmp) / "out-b1-deviation")
            with self.assertRaises(AssertionError):
                _assert_b1_fails_custom_toggle(
                    self,
                    dev_proc,
                    dev_report,
                    screen="SeededCustomToggleView",
                    element="unpolar.seeded.custom.toggle",
                )

        # Verify B2 docstring has no Swift @attribute tokens that BDD-01 parses as behavioral tags.
    def test_b2_lost_focus_and_swipe_only_delete_fail_right_app(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 B2 A2: Row removal losing focus (even with unrelated FocusState) and swipe/context-menu-only delete fail only the affected app."""
        with tempfile.TemporaryDirectory() as tmp:
            for app in ("ios", "macos"):
                other = "macos" if app == "ios" else "ios"
                fixture = _copy_ux_fixture(Path(tmp), f"b2-{app}")
                (fixture / f"platform/apple/{app}/App/SeededLostFocusListView.swift").write_text(
                    SEEDED_LOST_FOCUS_VIEW_SWIFT,
                    encoding="utf-8",
                )
                (fixture / f"platform/apple/{app}/App/SeededSwipeOnlyDeleteView.swift").write_text(
                    SEEDED_SWIPE_ONLY_VIEW_SWIFT,
                    encoding="utf-8",
                )
                out_app = Path(tmp) / f"out-b2-{app}"
                proc, report = _run_skill_helper(fixture, app, out_app)
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(report["overall_status"], "fail")
                _assert_a2_report_contract(self, report, out_app, app)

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

                other_proc, other_report = _run_skill_helper(fixture, other, Path(tmp) / f"out-b2-clean-{other}")
                self.assertEqual(other_proc.returncode, 0, other_report)

    def test_b3_divergent_site_switch_between_popup_and_app_fails_and_matching_passes(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 B3 A2: Divergent site switch across Safari popup and app fails shared-interaction-parity only for that app; matching switch passes."""
        with tempfile.TemporaryDirectory() as tmp:
            for app in ("ios", "macos"):
                other = "macos" if app == "ios" else "ios"
                fixture = _copy_ux_fixture(Path(tmp), f"b3-{app}")
                (fixture / f"platform/apple/{app}/App/SiteSwitchesView.swift").write_text(
                    SEEDED_APP_SITE_SWITCH_SWIFT,
                    encoding="utf-8",
                )
                popup_path = fixture / f"platform/apple/{app}/Extension/Resources/popup.html"
                popup_path.write_text(SEEDED_DIVERGENT_POPUP_HTML, encoding="utf-8")

                out_div = Path(tmp) / f"out-b3-div-{app}"
                proc, report = _run_skill_helper(fixture, app, out_div)
                self.assertEqual(proc.returncode, 1)
                self.assertEqual(report["overall_status"], "fail")
                _assert_a2_report_contract(self, report, out_div, app)
                parity_fails = [
                    c
                    for c in report["checks"]
                    if c["status"] == "fail"
                    and c["rule"] == "shared-interaction-parity"
                    and "app (switch at" in c["evidence"]
                    and "popup (picker at" in c["evidence"]
                ]
                self.assertEqual(len(parity_fails), 1, report["checks"])

                other_proc, other_report = _run_skill_helper(fixture, other, Path(tmp) / f"out-b3-clean-{other}")
                self.assertEqual(other_proc.returncode, 0, other_report)

                popup_path.write_text(SEEDED_MATCHING_POPUP_HTML, encoding="utf-8")
                ok_proc, ok_report = _run_skill_helper(fixture, app, Path(tmp) / f"out-b3-ok-{app}")
                self.assertEqual(ok_proc.returncode, 0, ok_report)
                self.assertEqual(ok_report["overall_status"], "pass")

    def test_b4_justified_custom_control_mismatched_screen_and_unmodified_shells(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 B4 A2: Unmodified shells pass doctor and audit; justified custom control passes only when screen + element match UX-DECISIONS.md."""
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
                self.assertEqual(json.loads(doc_proc.stdout)["ux_decisions"], "ok")

                unmod_dir = Path(tmp) / f"b4-unmod-{app}"
                unmod_proc, unmod_report = _run_skill_helper(REPO_ROOT, app, unmod_dir)
                self.assertEqual(unmod_proc.returncode, 0, unmod_report)
                self.assertEqual(unmod_report["overall_status"], "pass")
                _assert_a2_report_contract(self, unmod_report, unmod_dir, app)

                fixture = _copy_ux_fixture(Path(tmp), f"b4-just-{app}")
                (fixture / f"platform/apple/{app}/App/SeededConfidenceDialView.swift").write_text(
                    SEEDED_JUSTIFIED_CONTROL_SWIFT,
                    encoding="utf-8",
                )
                dec_path = fixture / f"platform/apple/{app}/UX-DECISIONS.md"
                base_dec = dec_path.read_text(encoding="utf-8")

                # Wrong screen in UX-DECISIONS.md must still fail.
                dec_path.write_text(base_dec + SEEDED_WRONG_SCREEN_DECISION_MD, encoding="utf-8")
                bad_proc, bad_report = _run_skill_helper(fixture, app, Path(tmp) / f"b4-wrong-screen-{app}")
                self.assertEqual(bad_proc.returncode, 1)
                self.assertEqual(bad_report["overall_status"], "fail")

                # Exact (screen + element) match in UX-DECISIONS.md passes.
                dec_path.write_text(base_dec + SEEDED_JUSTIFIED_DECISION_MD, encoding="utf-8")
                just_dir = Path(tmp) / f"b4-ok-{app}"
                just_proc, just_report = _run_skill_helper(fixture, app, just_dir)
                self.assertEqual(just_proc.returncode, 0, just_report)
                self.assertEqual(just_report["overall_status"], "pass")
                _assert_a2_report_contract(self, just_report, just_dir, app)
                justified_pass = [
                    c
                    for c in just_report["checks"]
                    if c["status"] == "pass"
                    and c["rule"] == "native-first-justification"
                    and c["screen"] == "SeededConfidenceDialView"
                ]
                self.assertEqual(len(justified_pass), 1, just_report["checks"])

    def test_b5_unbuilt_r1_needs_not_present_seeded_deviation_and_privacy_sanitizer(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 B5: Unbuilt R1 needs report not_present; skill-only pass breaks B5; evidence sanitizer strips device IDs, hostnames, Team IDs, signing identities, and local paths."""
        with tempfile.TemporaryDirectory() as tmp:
            for app in ("ios", "macos"):
                proc, report = _run_skill_helper(REPO_ROOT, app, Path(tmp) / f"b5-{app}")
                self.assertEqual(proc.returncode, 0)
                _assert_b5_unbuilt_needs_not_present(self, report)

            # Seeded deviation #3: skill-only edit reporting unbuilt needs as 'pass' causes B5 to fail.
            dev_fixture = _copy_ux_fixture(Path(tmp), "b5-deviation")
            ios_helper = dev_fixture / IOS_HELPER_REL
            ios_helper.write_text(
                ios_helper.read_text(encoding="utf-8").replace(
                    "code, report = run_ux_audit(root, policy, output_dir=output_dir, routes=routes)",
                    "code, report = run_ux_audit(root, policy, output_dir=output_dir, routes=routes)\n"
                    "    for c in report['checks']:\n"
                    "        if c['rule'] == 'r1-screen-presence' and c['status'] == 'not_present':\n"
                    "            c['status'] = 'pass'\n"
                    "    (output_dir / 'ios-app-ux-report.json').write_text(json.dumps(report, indent=2))",
                ),
                encoding="utf-8",
            )
            _, dev_report = _run_skill_helper(dev_fixture, "ios", Path(tmp) / "out-b5-deviation")
            with self.assertRaises(AssertionError):
                _assert_b5_unbuilt_needs_not_present(self, dev_report)

        raw_log = (
            "xcodebuild -destination id=00008132-001638A62663801C,name:Owner's iPad "
            "Device is busy (Preparing Owner's iPad) "
            "Signing for target requires team 'Jane Doe (Personal Team)' "
            "DEVELOPMENT_TEAM=A1B2C3D4E5 "
            "'Apple Development: Jane Doe (A1B2C3D4E5)' "
            "iPad-2.coredevice.local /Users/alice/work/file.txt"
        )
        sanitized = sanitize_evidence_text(raw_log)
        for leaked in (
            "00008132-001638A62663801C",
            "Owner's iPad",
            "Personal Team",
            "A1B2C3D4E5",
            "Jane Doe",
            "coredevice.local",
            "/Users/alice",
        ):
            self.assertNotIn(leaked, sanitized)

        # Verify manifest.json and snapshot sanitization strips deviceId/deviceName before CI upload.
        with tempfile.TemporaryDirectory() as cap_tmp:
            report_dir = Path(cap_tmp)
            cap_dir = report_dir / "captures/device"
            cap_dir.mkdir(parents=True)
            (cap_dir / "tree.txt").write_text("Application iPad-2.coredevice.local /Users/alice/app\n", encoding="utf-8")
            (cap_dir / "snap.json").write_text(
                json.dumps(
                    {
                        "screen": "UnpolarInertStatusView",
                        "elements": [
                            {"identifier": "unpolar.inert.status", "type": "container", "label": "ok", "interactive": False},
                            {"identifier": "", "type": "staticText", "label": "unpolar", "interactive": False},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            (cap_dir / "screen.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (cap_dir / "manifest.json").write_text(
                json.dumps(
                    [
                        {
                            "attachments": [
                                {
                                    "deviceId": "D338960B-1111-2222-3333-444455556666",
                                    "deviceName": "Owner iPad",
                                    "suggestedHumanReadableName": "ux-accessibility-tree.txt",
                                    "exportedFileName": "tree.txt",
                                },
                                {
                                    "deviceId": "D338960B-1111-2222-3333-444455556666",
                                    "deviceName": "Owner iPad",
                                    "suggestedHumanReadableName": "ux-accessibility-snapshot.json",
                                    "exportedFileName": "snap.json",
                                },
                                {
                                    "deviceId": "D338960B-1111-2222-3333-444455556666",
                                    "deviceName": "Owner iPad",
                                    "suggestedHumanReadableName": "ux-screen-inert-status.png",
                                    "exportedFileName": "screen.png",
                                },
                            ]
                        }
                    ]
                ),
                encoding="utf-8",
            )
            checks, _ = _evaluate_captured_accessibility("device", cap_dir, report_dir)
            self.assertEqual([c.status for c in checks], ["pass"])
            manifest_after = (cap_dir / "manifest.json").read_text(encoding="utf-8")
            for forbidden in ("deviceId", "deviceName", "D338960B", "Owner iPad"):
                self.assertNotIn(forbidden, manifest_after)

    def test_scanner_edge_cases_urls_multi_controls_app_parity_and_focus_variants(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 Regression: URL string literals, multi-control views, generic/MainActor/extension views, app-side parity scoping, contextMenu discoverability, and onDelete/deleteFilter focus handling."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _copy_ux_fixture(Path(tmp), "edge-cases")
            # 1. URL with // inside native AgreementView followed by custom control in next struct.
            (fixture / "platform/apple/ios/App/AgreementAndMultiControl.swift").write_text(
                'import SwiftUI\n'
                '@MainActor struct AgreementView<C: View>: View {\n'
                '    var body: some View {\n'
                '        VStack {\n'
                '            Link("Privacy", destination: URL(string: "https://unpolar.app/privacy")!)\n'
                '            Button { showInfo.toggle() } label: { HStack { Image(systemName: "info"); Text("Info") } }\n'
                '        }\n'
                '        .accessibilityIdentifier("unpolar.agreement")\n'
                '    }\n'
                '    @State private var showInfo = false\n'
                '}\n'
                'struct MultiCustomView: View {\n'
                '    @State private var a = false\n'
                '    @State private var b = false\n'
                '    var body: some View {\n'
                '        VStack {\n'
                '            Text("Header").accessibilityIdentifier("hdr.title")\n'
                '            Button { a = !a } label: { Capsule() }.accessibilityIdentifier("custom.first")\n'
                '            Button(action: { b.toggle() }, label: { Circle() }).accessibilityIdentifier("custom.second")\n'
                '        }\n'
                '    }\n'
                '}\n',
                encoding="utf-8",
            )
            # 2. App-side unrelated Toggle + Picker for X site switch vs popup checkbox -> must fail parity.
            (fixture / "platform/apple/ios/App/AppParityPickerView.swift").write_text(
                'import SwiftUI\n'
                'struct SiteSwitchesView: View {\n'
                '    @State private var compact = false\n'
                '    @State private var mode = "on"\n'
                '    var body: some View {\n'
                '        VStack {\n'
                '            Toggle("Compact mode", isOn: $compact)\n'
                '            Picker("Filter X", selection: $mode) { Text("On").tag("on") }\n'
                '                .accessibilityIdentifier("unpolar.sites.switch.x")\n'
                '        }\n'
                '    }\n'
                '}\n',
                encoding="utf-8",
            )
            (fixture / "platform/apple/ios/Extension/Resources/popup.html").write_text(
                SEEDED_MATCHING_POPUP_HTML,
                encoding="utf-8",
            )
            # 3. Unrelated searchFocused = true on deleteFilter + contextMenu-only delete -> both fail;
            #    proper onDelete(perform: delete) restoring row focus -> passes focus.
            (fixture / "platform/apple/ios/App/FocusAndContextMenuView.swift").write_text(
                'import SwiftUI\n'
                'struct UnrelatedFocusDeleteView: View {\n'
                '    @FocusState private var searchFocused: Bool\n'
                '    var body: some View {\n'
                '        VStack {\n'
                '            TextField("Search", text: .constant("")).focused($searchFocused)\n'
                '            Button("Delete") { deleteFilter(id: "x"); searchFocused = true }\n'
                '            Text("Row").contextMenu { Button("Archive") { } }\n'
                '        }\n'
                '    }\n'
                '}\n'
                'struct ProperOnDeleteView: View {\n'
                '    @State private var items = ["A", "B"]\n'
                '    @AccessibilityFocusState private var focusedItem: String?\n'
                '    var body: some View {\n'
                '        List {\n'
                '            ForEach(items, id: \\.self) { item in\n'
                '                Text(item).accessibilityFocused($focusedItem, equals: item)\n'
                '            }\n'
                '            .onDelete(perform: deleteItems)\n'
                '        }\n'
                '    }\n'
                '    func deleteItems(at offsets: IndexSet) {\n'
                '        items.remove(atOffsets: offsets)\n'
                '        focusedItem = items.first\n'
                '    }\n'
                '}\n',
                encoding="utf-8",
            )
            _, report = _run_skill_helper(fixture, "ios", Path(tmp) / "out-edge")
            checks = report["checks"]
            # AgreementView (with https:// URL and native HStack Button) must NOT fail native-first.
            self.assertFalse(
                any(c["screen"] == "AgreementView" and c["status"] == "fail" for c in checks),
                checks,
            )
            # Both custom controls in MultiCustomView must be reported under their own IDs, not hdr.title.
            custom_fails = {
                c["element"]
                for c in checks
                if c["screen"] == "MultiCustomView" and c["rule"] == "native-first-justification" and c["status"] == "fail"
            }
            self.assertEqual(custom_fails, {"custom.first", "custom.second"}, checks)
            # App-side Picker vs popup checkbox must fail shared-interaction-parity despite unrelated Toggle.
            self.assertTrue(
                any(
                    c["rule"] == "shared-interaction-parity"
                    and c["status"] == "fail"
                    and "app (picker at" in c["evidence"]
                    for c in checks
                ),
                checks,
            )
            # Unrelated searchFocused = true on deleteFilter must fail focus; ProperOnDeleteView must pass focus.
            self.assertTrue(
                any(
                    c["screen"] == "UnrelatedFocusDeleteView"
                    and c["rule"] == "focus-preservation"
                    and c["status"] == "fail"
                    for c in checks
                ),
                checks,
            )
            self.assertTrue(
                any(
                    c["screen"] == "ProperOnDeleteView"
                    and c["rule"] == "focus-preservation"
                    and c["status"] == "pass"
                    for c in checks
                ),
                checks,
            )
            # Context-menu-only Archive must fail discoverability.
            self.assertTrue(
                any(
                    c["screen"] == "UnrelatedFocusDeleteView"
                    and c["rule"] == "discoverable-labeled-controls"
                    and c["status"] == "fail"
                    for c in checks
                ),
                checks,
            )

        # Round 4 regressions: interpolated URL, multi-site mixed popup parity, trailing-Text swipeActions,
        # visual-only onHover, LayoutChanged(nil), non-UI TS relay string, and incomplete capture sanitization.
        with tempfile.TemporaryDirectory() as tmp2:
            fixture2 = _copy_ux_fixture(Path(tmp2), "edge-r4")
            (fixture2 / "platform/apple/ios/App/Round4Views.swift").write_text(
                'import SwiftUI\n'
                'struct InterpCustomView: View {\n'
                '    @State private var on = false\n'
                '    let link: String? = nil\n'
                '    var body: some View {\n'
                '        Text("\\(link ?? "https://unpolar.app")").onTapGesture { on.toggle() }\n'
                '            .accessibilityIdentifier("interp.toggle")\n'
                '    }\n'
                '}\n'
                'struct HoverVisualOnlyView: View {\n'
                '    @State private var hovering = false\n'
                '    var body: some View {\n'
                '        Text("Card").onHover { hovering = $0 }\n'
                '    }\n'
                '}\n'
                'struct SwipeTrailingTextView: View {\n'
                '    @State private var rows = ["a"]\n'
                '    var body: some View {\n'
                '        VStack {\n'
                '            Button("Add filter") { }\n'
                '            List(rows, id: \\.self) { f in\n'
                '                Text(f).swipeActions { Button(action: { rows.removeAll { $0 == f } }) { Text("Delete") } }\n'
                '            }\n'
                '        }\n'
                '    }\n'
                '}\n'
                'struct NilNotificationFocusView: View {\n'
                '    @State private var items = ["a"]\n'
                '    var body: some View {\n'
                '        Button("Delete") {\n'
                '            items.removeAll { $0 == "a" }\n'
                '            AccessibilityNotification.LayoutChanged(nil).post()\n'
                '        }\n'
                '    }\n'
                '}\n'
                'struct SiteSwitchesView: View {\n'
                '    @State private var xOn = true\n'
                '    @State private var igOn = true\n'
                '    var body: some View {\n'
                '        VStack {\n'
                '            Toggle("Filter X", isOn: $xOn)\n'
                '            Toggle("Filter Instagram", isOn: $igOn)\n'
                '        }\n'
                '    }\n'
                '}\n',
                encoding="utf-8",
            )
            (fixture2 / "platform/apple/ios/Extension/Resources/popup.html").write_text(
                '<!DOCTYPE html><html><body>\n'
                '  <input id="site-switch-x" type="checkbox" />\n'
                '  <select id="site-switch-instagram"><option>on</option></select>\n'
                '</body></html>\n',
                encoding="utf-8",
            )
            (fixture2 / "platform/apple/macos/Extension/Resources/relay.ts").write_text(
                'export const TOPIC = "site-switch";\n',
                encoding="utf-8",
            )
            _, rep_ios = _run_skill_helper(fixture2, "ios", Path(tmp2) / "out-r4-ios")
            c_ios = rep_ios["checks"]
            self.assertTrue(any(c["screen"] == "InterpCustomView" and c["status"] == "fail" for c in c_ios), c_ios)
            self.assertFalse(any(c["screen"] == "HoverVisualOnlyView" and c["status"] == "fail" for c in c_ios), c_ios)
            self.assertTrue(
                any(c["screen"] == "SwipeTrailingTextView" and c["rule"] == "discoverable-labeled-controls" and c["status"] == "fail" for c in c_ios),
                c_ios,
            )
            self.assertTrue(
                any(c["screen"] == "NilNotificationFocusView" and c["rule"] == "focus-preservation" and c["status"] == "fail" for c in c_ios),
                c_ios,
            )
            self.assertTrue(
                any(c["rule"] == "shared-interaction-parity" and c["status"] == "fail" and "picker+switch" in c["evidence"] for c in c_ios),
                c_ios,
            )
            # Non-UI relay.ts mentioning "site-switch" must not mark macos r1-need-site-switches as pass.
            _, rep_mac = _run_skill_helper(fixture2, "macos", Path(tmp2) / "out-r4-mac")
            mac_site = next(c for c in rep_mac["checks"] if c["id"] == "r1-need-site-switches")
            self.assertEqual(mac_site["status"], "not_present")

            # Incomplete capture must still sanitize manifest.json before returning.
            inc_dir = Path(tmp2) / "inc"
            inc_cap = inc_dir / "captures/device"
            inc_cap.mkdir(parents=True)
            (inc_cap / "manifest.json").write_text(
                json.dumps([{"attachments": [{"deviceId": "D338960B-1111-2222-3333-444455556666", "deviceName": "Owner iPad"}]}]),
                encoding="utf-8",
            )
            inc_checks, _ = _evaluate_captured_accessibility("device", inc_cap, inc_dir)
            self.assertEqual(inc_checks[0].status, "fail")
            inc_text = (inc_cap / "manifest.json").read_text(encoding="utf-8")
            self.assertNotIn("deviceId", inc_text)
            self.assertNotIn("Owner iPad", inc_text)

            # Complete UUID-named xcresult export resolves cleanly, renames to UUID-free files, and sanitizes manifest.
            ok_dir = Path(tmp2) / "ok-cap"
            ok_cap = ok_dir / "captures/simulator"
            ok_cap.mkdir(parents=True)
            (ok_cap / "1262C7D7-1502-40D8-8BA6-4C64BA48F2AF.txt").write_text("Application 'unpolar'", encoding="utf-8")
            (ok_cap / "CDFF0D49-7567-4331-911C-E145966749EE.txt").write_text(
                json.dumps({
                    "platform": "ios",
                    "screen": "UnpolarInertStatusView",
                    "elements": [
                        {"type": "container", "identifier": "unpolar.inert.status", "label": "", "interactive": False},
                        {"type": "staticText", "identifier": "", "label": "unpolar", "interactive": False},
                    ],
                }),
                encoding="utf-8",
            )
            (ok_cap / "723CE96D-78AE-4C4F-BE81-35E384A4CABE.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (ok_cap / "manifest.json").write_text(
                json.dumps([{
                    "attachments": [
                        {
                            "exportedFileName": "1262C7D7-1502-40D8-8BA6-4C64BA48F2AF.txt",
                            "suggestedHumanReadableName": "ux-accessibility-tree_0_5D4C7EC8-AAD2-4EDB-A215-04AF0C14FFE4.txt",
                            "deviceId": "D338960B-1111-2222-3333-444455556666",
                        },
                        {
                            "exportedFileName": "CDFF0D49-7567-4331-911C-E145966749EE.txt",
                            "suggestedHumanReadableName": "ux-accessibility-snapshot_0_3D8B113C-8597-4FA2-8376-4444F6BACBD1.json",
                        },
                        {
                            "exportedFileName": "723CE96D-78AE-4C4F-BE81-35E384A4CABE.png",
                            "suggestedHumanReadableName": "ux-screen-inert-status_0_E94C4A84-6A8D-438F-A5E5-5EE74EADEDDC.png",
                        },
                    ]
                }]),
                encoding="utf-8",
            )
            ok_checks, ok_screens = _evaluate_captured_accessibility("simulator", ok_cap, ok_dir)
            self.assertEqual(len(ok_checks), 1)
            self.assertEqual(ok_checks[0].status, "pass", ok_checks)
            self.assertEqual(len(ok_screens), 1)
            self.assertEqual(ok_screens[0]["screenshot_file"], "captures/simulator/ux-screen-inert-status.png")
            self.assertEqual(ok_screens[0]["accessibility_tree_file"], "captures/simulator/ux-accessibility-tree.txt")
            ok_manifest_text = (ok_cap / "manifest.json").read_text(encoding="utf-8")
            self.assertNotIn("deviceId", ok_manifest_text)
            self.assertNotIn("1262C7D7", ok_manifest_text)
            self.assertNotIn("5D4C7EC8", ok_manifest_text)

            # Round 5 regressions:
            # 1) Snapshot containing "Preparing ..." or "name:..." stays valid JSON; malformed snapshot fails cleanly without crashing.
            prep_dir = Path(tmp2) / "prep-cap"
            prep_cap = prep_dir / "captures/simulator"
            prep_cap.mkdir(parents=True)
            (prep_cap / "tree.txt").write_text("Application 'unpolar'", encoding="utf-8")
            (prep_cap / "snap.txt").write_text(
                json.dumps({
                    "platform": "ios",
                    "screen": "ModelPrepView",
                    "elements": [
                        {"type": "container", "identifier": "unpolar.model.prep", "label": "", "interactive": False},
                        {"type": "staticText", "identifier": "", "label": "Preparing on-device model (name:local)", "interactive": False},
                    ],
                }),
                encoding="utf-8",
            )
            (prep_cap / "screen.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (prep_cap / "manifest.json").write_text(
                json.dumps([{
                    "attachments": [
                        {"exportedFileName": "tree.txt", "suggestedHumanReadableName": "ux-accessibility-tree.txt"},
                        {"exportedFileName": "snap.txt", "suggestedHumanReadableName": "ux-accessibility-snapshot.json"},
                        {"exportedFileName": "screen.png", "suggestedHumanReadableName": "ux-screen-prep.png"},
                    ]
                }]),
                encoding="utf-8",
            )
            prep_checks, _ = _evaluate_captured_accessibility("simulator", prep_cap, prep_dir)
            self.assertEqual(prep_checks[0].status, "pass", prep_checks)

            bad_json_dir = Path(tmp2) / "bad-json-cap"
            bad_json_cap = bad_json_dir / "captures/simulator"
            bad_json_cap.mkdir(parents=True)
            (bad_json_cap / "tree.txt").write_text("Application 'unpolar'", encoding="utf-8")
            (bad_json_cap / "snap.txt").write_text("{not valid json", encoding="utf-8")
            (bad_json_cap / "screen.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (bad_json_cap / "manifest.json").write_text(
                json.dumps([{
                    "attachments": [
                        {"exportedFileName": "tree.txt", "suggestedHumanReadableName": "ux-accessibility-tree.txt"},
                        {"exportedFileName": "snap.txt", "suggestedHumanReadableName": "ux-accessibility-snapshot.json"},
                        {"exportedFileName": "screen.png", "suggestedHumanReadableName": "ux-screen-bad.png"},
                    ]
                }]),
                encoding="utf-8",
            )
            bad_json_checks, _ = _evaluate_captured_accessibility("simulator", bad_json_cap, bad_json_dir)
            self.assertEqual(bad_json_checks[0].status, "fail", bad_json_checks)

            # 2-5) withAnimation focus restore passes; filter/store.delete/model.remove fail without focus;
            #      swipe "Delete" not masked by "Delete all" or bare Text("Delete"); TapGesture().onEnded without shape detected.
            fixture3 = _copy_ux_fixture(Path(tmp2), "r5-regressions")
            (fixture3 / "platform/apple/ios/App/Round5EdgeCasesView.swift").write_text(
                'import SwiftUI\n'
                'struct GoodWithAnimationFocusView: View {\n'
                '    @State private var items = ["a", "b"]\n'
                '    @AccessibilityFocusState private var focused: String?\n'
                '    var body: some View {\n'
                '        Button("Delete") {\n'
                '            withAnimation(.easeInOut(duration: 0.2)) {\n'
                '                items.removeAll { $0 == "a" }\n'
                '            }\n'
                '            focused = items.first\n'
                '        }\n'
                '        .accessibilityFocused($focused, equals: "a")\n'
                '    }\n'
                '}\n'
                'struct BadFilterMutationView: View {\n'
                '    @State private var items = ["a", "b"]\n'
                '    var body: some View {\n'
                '        Button("Delete") { items = items.filter { $0 != "a" } }\n'
                '    }\n'
                '}\n'
                'struct BadStoreDeleteView: View {\n'
                '    var body: some View {\n'
                '        Button("Delete") { store.delete(item) }\n'
                '    }\n'
                '}\n'
                'struct SwipeMaskedByDeleteAllView: View {\n'
                '    @State private var rows = ["a", "b"]\n'
                '    var body: some View {\n'
                '        VStack {\n'
                '            Button("Delete all") { clearAll() }\n'
                '            Text("Delete")\n'
                '            List(rows, id: \\.self) { row in\n'
                '                Text(row).swipeActions {\n'
                '                    Button("Delete") { deleteRow(row) }\n'
                '                }\n'
                '            }\n'
                '        }\n'
                '    }\n'
                '}\n'
                'struct TapGestureImageToggleView: View {\n'
                '    @State private var on = false\n'
                '    var body: some View {\n'
                '        Image(systemName: "star")\n'
                '            .gesture(TapGesture().onEnded { on.toggle() })\n'
                '            .accessibilityIdentifier("img.tap.toggle")\n'
                '    }\n'
                '}\n',
                encoding="utf-8",
            )
            _, rep_r5 = _run_skill_helper(fixture3, "ios", Path(tmp2) / "out-r5-ios")
            c_r5 = rep_r5["checks"]
            self.assertTrue(
                any(c["screen"] == "GoodWithAnimationFocusView" and c["rule"] == "focus-preservation" and c["status"] == "pass" for c in c_r5),
                c_r5,
            )
            self.assertTrue(
                any(c["screen"] == "BadFilterMutationView" and c["rule"] == "focus-preservation" and c["status"] == "fail" for c in c_r5),
                c_r5,
            )
            self.assertTrue(
                any(c["screen"] == "BadStoreDeleteView" and c["rule"] == "focus-preservation" and c["status"] == "fail" for c in c_r5),
                c_r5,
            )
            self.assertTrue(
                any(c["screen"] == "SwipeMaskedByDeleteAllView" and c["rule"] == "discoverable-labeled-controls" and c["status"] == "fail" for c in c_r5),
                c_r5,
            )
            self.assertTrue(
                any(c["screen"] == "TapGestureImageToggleView" and c["rule"] == "native-first-justification" and c["status"] == "fail" for c in c_r5),
                c_r5,
            )

            # 6) Sanitizer strips Xcode double-quoted Team ID error.
            xcode_team_err = 'error: No Account for Team "A1B2C3D4E5". Add a new account in Accounts settings.'
            sanitized_team = sanitize_evidence_text(xcode_team_err)
            self.assertNotIn("A1B2C3D4E5", sanitized_team)
            self.assertIn('<redacted-team>', sanitized_team)


if __name__ == "__main__":
    unittest.main()
