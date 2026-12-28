"""Regression tests for P10 UX verification scanner and runtime capture sanitizer."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.repo.tests.test_p10_per_app_ux_verification import (
    SEEDED_MATCHING_POPUP_HTML,
    _copy_ux_fixture,
    _run_skill_helper,
)
from tools.repo.ux_verify import (
    _evaluate_captured_accessibility,
    sanitize_evidence_text,
)


class P10UXScannerRegressionTests(unittest.TestCase):
    """Edge-case regression tests for Swift/MV3 UX scanning and runtime capture sanitization."""

    def test_scanner_edge_cases_urls_multi_controls_app_parity_and_focus_variants(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 Regression: URL string literals, multi-control views, generic/MainActor/extension views, app-side parity scoping, contextMenu discoverability, and onDelete/deleteFilter focus handling."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _copy_ux_fixture(Path(tmp), "edge-cases", blank_r1_screens=True)
            (fixture / "platform/apple/ios/App/AgreementAndMultiControl.swift").write_text(
                "import SwiftUI\n"
                "@MainActor struct AgreementView<C: View>: View {\n"
                "    var body: some View {\n"
                "        VStack {\n"
                '            Link("Privacy", destination: URL(string: "https://unpolar.app/privacy")!)\n'
                '            Button { showInfo.toggle() } label: { HStack { Image(systemName: "info"); Text("Info") } }\n'
                "        }\n"
                '        .accessibilityIdentifier("unpolar.agreement")\n'
                "    }\n"
                "    @State private var showInfo = false\n"
                "}\n"
                "struct MultiCustomView: View {\n"
                "    @State private var a = false\n"
                "    @State private var b = false\n"
                "    var body: some View {\n"
                "        VStack {\n"
                '            Text("Header").accessibilityIdentifier("hdr.title")\n'
                '            Button { a = !a } label: { Capsule() }.accessibilityIdentifier("custom.first")\n'
                '            Button(action: { b.toggle() }, label: { Circle() }).accessibilityIdentifier("custom.second")\n'
                "        }\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            (fixture / "platform/apple/ios/App/AppParityPickerView.swift").write_text(
                "import SwiftUI\n"
                "struct SiteSwitchesView: View {\n"
                "    @State private var compact = false\n"
                '    @State private var mode = "on"\n'
                "    var body: some View {\n"
                "        VStack {\n"
                '            Toggle("Compact mode", isOn: $compact)\n'
                '            Picker("Filter X", selection: $mode) { Text("On").tag("on") }\n'
                '                .accessibilityIdentifier("unpolar.sites.switch.x")\n'
                "        }\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            (fixture / "platform/apple/ios/Extension/Resources/popup.html").write_text(
                SEEDED_MATCHING_POPUP_HTML,
                encoding="utf-8",
            )
            (fixture / "platform/apple/ios/App/FocusAndContextMenuView.swift").write_text(
                "import SwiftUI\n"
                "struct UnrelatedFocusDeleteView: View {\n"
                "    @FocusState private var searchFocused: Bool\n"
                "    var body: some View {\n"
                "        VStack {\n"
                '            TextField("Search", text: .constant("")).focused($searchFocused)\n'
                '            Button("Delete") { deleteFilter(id: "x"); searchFocused = true }\n'
                '            Text("Row").contextMenu { Button("Archive") { } }\n'
                "        }\n"
                "    }\n"
                "}\n"
                "struct ProperOnDeleteView: View {\n"
                '    @State private var items = ["A", "B"]\n'
                "    @AccessibilityFocusState private var focusedItem: String?\n"
                "    var body: some View {\n"
                "        List {\n"
                "            ForEach(items, id: \\.self) { item in\n"
                "                Text(item).accessibilityFocused($focusedItem, equals: item)\n"
                "            }\n"
                "            .onDelete(perform: deleteItems)\n"
                "        }\n"
                "    }\n"
                "    func deleteItems(at offsets: IndexSet) {\n"
                "        items.remove(atOffsets: offsets)\n"
                "        focusedItem = items.first\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            _, report = _run_skill_helper(fixture, "ios", Path(tmp) / "out-edge")
            checks = report["checks"]
            self.assertFalse(
                any(c["screen"] == "AgreementView" and c["status"] == "fail" for c in checks),
                checks,
            )
            custom_fails = {
                c["element"]
                for c in checks
                if c["screen"] == "MultiCustomView"
                and c["rule"] == "native-first-justification"
                and c["status"] == "fail"
            }
            self.assertEqual(custom_fails, {"custom.first", "custom.second"}, checks)
            self.assertTrue(
                any(
                    c["rule"] == "shared-interaction-parity"
                    and c["status"] == "fail"
                    and "app (picker at" in c["evidence"]
                    for c in checks
                ),
                checks,
            )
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
                    c["screen"] == "ProperOnDeleteView" and c["rule"] == "focus-preservation" and c["status"] == "pass"
                    for c in checks
                ),
                checks,
            )
            self.assertTrue(
                any(
                    c["screen"] == "UnrelatedFocusDeleteView"
                    and c["rule"] == "discoverable-labeled-controls"
                    and c["status"] == "fail"
                    for c in checks
                ),
                checks,
            )

    def test_scanner_interpolation_hover_focus_discoverability_and_sanitizer_regressions(self) -> None:
        """@task-P10 @entry-platform-apple-ios-20261217-02 @entry-platform-apple-macos-20261217-02 Regression: Swift interpolation lexer, visual-only hover, multi-control parity, withAnimation/filter/store focus, destructive label and cross-modifier discoverability, TapGesture, and JSON/Team ID sanitization."""
        with tempfile.TemporaryDirectory() as tmp2:
            fixture2 = _copy_ux_fixture(Path(tmp2), "edge-r4", blank_r1_screens=True)
            (fixture2 / "platform/apple/ios/App/Round4Views.swift").write_text(
                "import SwiftUI\n"
                "struct InterpCustomView: View {\n"
                "    @State private var on = false\n"
                "    let link: String? = nil\n"
                "    var body: some View {\n"
                '        Text("\\(link ?? "https://unpolar.app")").onTapGesture { on.toggle() }\n'
                '            .accessibilityIdentifier("interp.toggle")\n'
                "    }\n"
                "}\n"
                "struct HoverVisualOnlyView: View {\n"
                "    @State private var hovering = false\n"
                "    var body: some View {\n"
                '        Text("Card").onHover { hovering = $0 }\n'
                "    }\n"
                "}\n"
                "struct SwipeTrailingTextView: View {\n"
                '    @State private var rows = ["a"]\n'
                "    var body: some View {\n"
                "        VStack {\n"
                '            Button("Add filter") { }\n'
                "            List(rows, id: \\.self) { f in\n"
                '                Text(f).swipeActions { Button(action: { rows.removeAll { $0 == f } }) { Text("Delete") } }\n'
                "            }\n"
                "        }\n"
                "    }\n"
                "}\n"
                "struct NilNotificationFocusView: View {\n"
                '    @State private var items = ["a"]\n'
                "    var body: some View {\n"
                '        Button("Delete") {\n'
                '            items.removeAll { $0 == "a" }\n'
                "            AccessibilityNotification.LayoutChanged(nil).post()\n"
                "        }\n"
                "    }\n"
                "}\n"
                "struct SiteSwitchesView: View {\n"
                "    @State private var xOn = true\n"
                "    @State private var igOn = true\n"
                "    var body: some View {\n"
                "        VStack {\n"
                '            Toggle("Filter X", isOn: $xOn)\n'
                '            Toggle("Filter Instagram", isOn: $igOn)\n'
                "        }\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            (fixture2 / "platform/apple/ios/Extension/Resources/popup.html").write_text(
                "<!DOCTYPE html><html><body>\n"
                '  <input id="site-switch-x" type="checkbox" />\n'
                '  <select id="site-switch-instagram"><option>on</option></select>\n'
                "</body></html>\n",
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
                any(
                    c["screen"] == "SwipeTrailingTextView"
                    and c["rule"] == "discoverable-labeled-controls"
                    and c["status"] == "fail"
                    for c in c_ios
                ),
                c_ios,
            )
            self.assertTrue(
                any(
                    c["screen"] == "NilNotificationFocusView"
                    and c["rule"] == "focus-preservation"
                    and c["status"] == "fail"
                    for c in c_ios
                ),
                c_ios,
            )
            self.assertTrue(
                any(
                    c["rule"] == "shared-interaction-parity"
                    and c["status"] == "fail"
                    and "picker+switch" in c["evidence"]
                    for c in c_ios
                ),
                c_ios,
            )
            _, rep_mac = _run_skill_helper(fixture2, "macos", Path(tmp2) / "out-r4-mac")
            mac_site = next(c for c in rep_mac["checks"] if c["id"] == "r1-need-site-switches")
            self.assertEqual(mac_site["status"], "not_present")

            # Capture sanitization: incomplete manifest, UUID-named exports, JSON with Preparing/name:, malformed JSON.
            inc_dir = Path(tmp2) / "inc"
            inc_cap = inc_dir / "captures/device"
            inc_cap.mkdir(parents=True)
            (inc_cap / "manifest.json").write_text(
                json.dumps(
                    [
                        {
                            "attachments": [
                                {
                                    "deviceId": "D338960B-1111-2222-3333-444455556666",
                                    "deviceName": "Owner iPad",
                                }
                            ]
                        }
                    ]
                ),
                encoding="utf-8",
            )
            inc_checks, _ = _evaluate_captured_accessibility("device", inc_cap, inc_dir)
            self.assertEqual(inc_checks[0].status, "fail")
            inc_text = (inc_cap / "manifest.json").read_text(encoding="utf-8")
            self.assertNotIn("deviceId", inc_text)
            self.assertNotIn("Owner iPad", inc_text)

            ok_dir = Path(tmp2) / "ok-cap"
            ok_cap = ok_dir / "captures/simulator"
            ok_cap.mkdir(parents=True)
            (ok_cap / "1262C7D7-1502-40D8-8BA6-4C64BA48F2AF.txt").write_text("Application 'unpolar'", encoding="utf-8")
            (ok_cap / "CDFF0D49-7567-4331-911C-E145966749EE.txt").write_text(
                json.dumps(
                    {
                        "platform": "ios",
                        "screen": "ModelPrepView",
                        "elements": [
                            {
                                "type": "container",
                                "identifier": "unpolar.model.prep",
                                "label": "",
                                "interactive": False,
                            },
                            {
                                "type": "staticText",
                                "identifier": "",
                                "label": "Preparing on-device model (name:local)",
                                "interactive": False,
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )
            (ok_cap / "723CE96D-78AE-4C4F-BE81-35E384A4CABE.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (ok_cap / "manifest.json").write_text(
                json.dumps(
                    [
                        {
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
                        }
                    ]
                ),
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

            bad_json_dir = Path(tmp2) / "bad-json-cap"
            bad_json_cap = bad_json_dir / "captures/simulator"
            bad_json_cap.mkdir(parents=True)
            (bad_json_cap / "tree.txt").write_text("Application 'unpolar'", encoding="utf-8")
            (bad_json_cap / "snap.txt").write_text("{not valid json", encoding="utf-8")
            (bad_json_cap / "screen.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (bad_json_cap / "manifest.json").write_text(
                json.dumps(
                    [
                        {
                            "attachments": [
                                {
                                    "exportedFileName": "tree.txt",
                                    "suggestedHumanReadableName": "ux-accessibility-tree.txt",
                                },
                                {
                                    "exportedFileName": "snap.txt",
                                    "suggestedHumanReadableName": "ux-accessibility-snapshot.json",
                                },
                                {
                                    "exportedFileName": "screen.png",
                                    "suggestedHumanReadableName": "ux-screen-bad.png",
                                },
                            ]
                        }
                    ]
                ),
                encoding="utf-8",
            )
            bad_json_checks, _ = _evaluate_captured_accessibility("simulator", bad_json_cap, bad_json_dir)
            self.assertEqual(bad_json_checks[0].status, "fail", bad_json_checks)

            # Round 5 & 6 regressions: withAnimation focus, non-mutating let .filter, mutating .filter / store.delete,
            # Button(role: .destructive) trailing label:, swipe+contextMenu cross-masking, TapGesture().onEnded, Team ID.
            fixture3 = _copy_ux_fixture(Path(tmp2), "r5-r6-regressions")
            (fixture3 / "platform/apple/ios/App/Round5And6Views.swift").write_text(
                "import SwiftUI\n"
                "struct GoodWithAnimationFocusView: View {\n"
                '    @State private var items = ["a", "b"]\n'
                "    @AccessibilityFocusState private var focused: String?\n"
                "    var body: some View {\n"
                "        let visible = items.filter { !$0.isEmpty }\n"
                '        Button("Delete") {\n'
                "            withAnimation(.easeInOut(duration: 0.2)) {\n"
                "                items.removeAll { $0 == visible.first }\n"
                "            }\n"
                "            focused = items.first\n"
                "        }\n"
                '        .accessibilityFocused($focused, equals: "a")\n'
                "    }\n"
                "}\n"
                "struct NonMutatingFilterView: View {\n"
                '    let rows = ["a", "b"]\n'
                "    var body: some View {\n"
                "        let visible = rows.filter { !$0.isEmpty }\n"
                "        let inactive = rows.filter { $0.isEmpty }\n"
                '        var included = rows.filter { $0 == "a" }\n'
                "        Text((visible + inactive + included).joined())\n"
                "    }\n"
                "}\n"
                "struct BadFilterMutationView: View {\n"
                '    @State private var items = ["a", "b"]\n'
                "    @AccessibilityFocusState private var focused: String?\n"
                "    var body: some View {\n"
                "        VStack {\n"
                '            Button("Delete") { items = items.filter { $0 != "a" } }\n'
                '            Button("Focus first") { focused = items.first }\n'
                "        }\n"
                '        .accessibilityFocused($focused, equals: "a")\n'
                "    }\n"
                "}\n"
                "struct BadClosureParamFilterView: View {\n"
                '    @State private var items = ["a", "b"]\n'
                "    @AccessibilityFocusState private var focused: String?\n"
                "    var body: some View {\n"
                "        VStack {\n"
                '            Text("Items").onChange(of: items.count) { _, row in items = items.filter { $0.count != row } }\n'
                '            Button("Focus first") { focused = items.first }\n'
                "        }\n"
                '        .accessibilityFocused($focused, equals: "a")\n'
                "    }\n"
                "}\n"
                "struct BadStoreDeleteView: View {\n"
                "    var body: some View {\n"
                '        Button("Delete") { store.delete(item) }\n'
                "    }\n"
                "}\n"
                "struct SwipeMaskedByDeleteAllView: View {\n"
                '    @State private var rows = ["a", "b"]\n'
                "    var body: some View {\n"
                "        VStack {\n"
                '            Button("Delete all") { clearAll() }\n'
                '            Text("Delete")\n'
                "            List(rows, id: \\.self) { row in\n"
                "                Text(row).swipeActions {\n"
                '                    Button("Delete") { deleteRow(row) }\n'
                "                }\n"
                "            }\n"
                "        }\n"
                "    }\n"
                "}\n"
                "struct DestructiveDeleteAllBypassView: View {\n"
                '    @State private var rows = ["a", "b"]\n'
                "    var body: some View {\n"
                "        VStack {\n"
                '            Button(role: .destructive) { clearAll() } label: { Label("Delete all", systemImage: "trash") }\n'
                '            Text("Delete")\n'
                "            List(rows, id: \\.self) { row in\n"
                "                Text(row).swipeActions {\n"
                '                    Button(role: .destructive) { deleteRow(row) } label: { Label("Delete", systemImage: "trash") }\n'
                "                }\n"
                "            }\n"
                "        }\n"
                "    }\n"
                "}\n"
                "struct SwipeAndContextMenuOnlyView: View {\n"
                '    @State private var rows = ["a", "b"]\n'
                "    var body: some View {\n"
                "        List(rows, id: \\.self) { row in\n"
                "            Text(row)\n"
                '                .swipeActions { Button("Delete") { deleteRow(row) } }\n'
                '                .contextMenu { Button("Delete") { deleteRow(row) } }\n'
                "        }\n"
                "    }\n"
                "}\n"
                "struct TapGestureImageToggleView: View {\n"
                "    @State private var on = false\n"
                "    var body: some View {\n"
                '        Image(systemName: "star")\n'
                "            .gesture(TapGesture().onEnded { on.toggle() })\n"
                '            .accessibilityIdentifier("img.tap.toggle")\n'
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            _, rep_r6 = _run_skill_helper(fixture3, "ios", Path(tmp2) / "out-r6-ios")
            c_r6 = rep_r6["checks"]
            self.assertTrue(
                any(
                    c["screen"] == "GoodWithAnimationFocusView"
                    and c["rule"] == "focus-preservation"
                    and c["status"] == "pass"
                    for c in c_r6
                ),
                c_r6,
            )
            self.assertFalse(
                any(c["screen"] == "NonMutatingFilterView" and c["status"] == "fail" for c in c_r6),
                c_r6,
            )
            self.assertTrue(
                any(
                    c["screen"] == "BadFilterMutationView"
                    and c["rule"] == "focus-preservation"
                    and c["status"] == "fail"
                    for c in c_r6
                ),
                c_r6,
            )
            self.assertTrue(
                any(
                    c["screen"] == "BadClosureParamFilterView"
                    and c["rule"] == "focus-preservation"
                    and c["status"] == "fail"
                    for c in c_r6
                ),
                c_r6,
            )
            self.assertTrue(
                any(
                    c["screen"] == "BadStoreDeleteView" and c["rule"] == "focus-preservation" and c["status"] == "fail"
                    for c in c_r6
                ),
                c_r6,
            )
            self.assertTrue(
                any(
                    c["screen"] == "SwipeMaskedByDeleteAllView"
                    and c["rule"] == "discoverable-labeled-controls"
                    and c["status"] == "fail"
                    for c in c_r6
                ),
                c_r6,
            )
            self.assertTrue(
                any(
                    c["screen"] == "DestructiveDeleteAllBypassView"
                    and c["rule"] == "discoverable-labeled-controls"
                    and c["status"] == "fail"
                    for c in c_r6
                ),
                c_r6,
            )
            self.assertTrue(
                any(
                    c["screen"] == "SwipeAndContextMenuOnlyView"
                    and c["rule"] == "discoverable-labeled-controls"
                    and c["status"] == "fail"
                    for c in c_r6
                ),
                c_r6,
            )
            self.assertTrue(
                any(
                    c["screen"] == "TapGestureImageToggleView"
                    and c["rule"] == "native-first-justification"
                    and c["status"] == "fail"
                    for c in c_r6
                ),
                c_r6,
            )

            for raw_team_err in (
                'error: No Account for Team "A1B2C3D4E5". Add a new account in Accounts settings.',
                'No "iOS Development" signing certificate matching team ID "A1B2C3D4E5" with a private key was found.',
            ):
                sanitized_team = sanitize_evidence_text(raw_team_err)
                self.assertNotIn("A1B2C3D4E5", sanitized_team)
                self.assertIn("<redacted-team>", sanitized_team)


if __name__ == "__main__":
    unittest.main()
