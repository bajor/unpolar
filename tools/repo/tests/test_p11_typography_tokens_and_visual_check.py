"""Native behavioral tests for Task P11: Typography tokens and visual-check (B1-B4, B6, A1-A3)."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.tokens_gen import (
    CSS_TOKENS_REL,
    SWIFT_TOKENS_REL,
    TOKENS_SOURCE_REL,
    check_generated_tokens,
    write_generated_tokens,
)
from tools.repo.visual_check import run_visual_check

REPO_ROOT = Path(__file__).resolve().parents[3]


def _seed_fixture_repo(tmp: Path) -> Path:
    """Create a minimal token-compliant repo copy for isolated P11 visual-check and GEN-01 fixtures."""
    (tmp / "shared/tokens").mkdir(parents=True)
    shutil.copy2(REPO_ROOT / TOKENS_SOURCE_REL, tmp / TOKENS_SOURCE_REL)
    _, errs = write_generated_tokens(tmp)
    assert not errs, f"Unexpected token generation errors: {errs}"

    (tmp / "platform/apple/shared/UI").mkdir(parents=True)
    (tmp / "platform/apple/ios/App").mkdir(parents=True)
    (tmp / "platform/apple/macos/App").mkdir(parents=True)
    (tmp / "platform/web-extension/static").mkdir(parents=True)

    (tmp / "platform/apple/shared/UI/ShellView.swift").write_text(
        "\n".join(
            [
                "import SwiftUI",
                "import Tokens",
                "struct ShellView: View {",
                "    var body: some View {",
                "        VStack {",
                '            Text("Title").unpolarFont(.title)',
                '            Text("Body").unpolarFont(.text)',
                '            Text("Note").unpolarFont(.note)',
                "        }",
                "    }",
                "}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    shutil.copy2(
        REPO_ROOT / "platform/web-extension/static/popup.css",
        tmp / "platform/web-extension/static/popup.css",
    )
    shutil.copy2(
        REPO_ROOT / "platform/web-extension/static/popup.html",
        tmp / "platform/web-extension/static/popup.html",
    )
    return tmp


def _write_swift_bypass_view(fixture: Path, expr_line: str) -> str:
    rel = "platform/apple/ios/App/BypassView.swift"
    (fixture / rel).write_text(
        "\n".join(
            [
                "import SwiftUI",
                "import Tokens",
                "struct BypassView: View {",
                "    var body: some View {",
                f"        {expr_line}",
                "    }",
                "}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return rel


class TestP11TypographyTokensAndVisualCheck(unittest.TestCase):
    """@task-P11 @entry-tokens-20261221-01 @entry-platform-web-extension-20261221-01"""

    def test_b1_failing_fixtures_report_app_file_line_and_sizes(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 @entry-platform-web-extension-20261221-01 B1: fourth size, fixed Swift size, and px CSS fail naming app, file, line, and sizes."""
        for app_name, app_swift_rel in (
            ("ios", "platform/apple/ios/App/BadTypographyView.swift"),
            ("macos", "platform/apple/macos/App/BadTypographyView.swift"),
        ):
            with self.subTest(app=app_name, case="fourth-size"), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                (fixture / app_swift_rel).write_text(
                    'import SwiftUI\nimport Tokens\nstruct BadView: View {\n    var body: some View {\n        Text("Extra").unpolarFont(.caption)\n    }\n}\n',
                    encoding="utf-8",
                )
                report = run_visual_check(fixture, apps=(app_name,))
                self.assertFalse(report.ok)
                joined = "\n".join(report.errors)
                self.assertIn(f"[app={app_name}]", joined)
                self.assertIn(f"{app_swift_rel}:5", joined)
                self.assertIn("sizes found:", joined)
                self.assertIn("caption", joined)
                overflow_lines = [err for err in report.errors if "base typography sizes (max 3)" in err]
                self.assertEqual(len(overflow_lines), 1)
                self.assertIn(f"{app_swift_rel}:5", overflow_lines[0])

            with self.subTest(app=app_name, case="fixed-swift-size"), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                (fixture / app_swift_rel).write_text(
                    'import SwiftUI\nstruct FixedView: View {\n    var body: some View {\n        Text("Fixed").font(.system(size: 15))\n    }\n}\n',
                    encoding="utf-8",
                )
                report = run_visual_check(fixture, apps=(app_name,))
                self.assertFalse(report.ok)
                joined = "\n".join(report.errors)
                self.assertIn(f"[app={app_name}]", joined)
                self.assertIn(f"{app_swift_rel}:4", joined)
                self.assertIn("sizes found:", joined)
                self.assertIn("15", joined)

            with self.subTest(app=app_name, case="pixel-popup-css"), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                popup_css = fixture / "platform/web-extension/static/popup.css"
                original_css = popup_css.read_text(encoding="utf-8")
                expected_line = len(original_css.splitlines()) + 2
                popup_css.write_text(
                    original_css + "\n.bad-pixel { font-size: 14px; }\n",
                    encoding="utf-8",
                )
                report = run_visual_check(fixture, apps=(app_name,))
                self.assertFalse(report.ok)
                joined = "\n".join(report.errors)
                self.assertIn(f"[app={app_name}]", joined)
                self.assertIn(f"platform/web-extension/static/popup.css:{expected_line}", joined)
                self.assertIn("sizes found:", joined)
                self.assertIn("14px", joined)

    def test_swift_fixed_and_non_token_font_constructions_fail(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 Swift direct, implicit, property, dictionary, and CoreText font bypasses fail."""
        cases: tuple[tuple[str, str, str | None], ...] = (
            (
                "env-font-inside-unpolarFont-callee",
                'VStack { Text("a").environment(\\.font, Font.system(size: 40)) }.unpolarFont(.text)',
                "fixed:",
            ),
            ("env-dot-system-font", 'Text("a").environment(\\.font, .system(size: 40))', "fixed:"),
            (
                "nsfont-inside-unpolarFont-callee",
                'VStack { Text(AttributedString("a", attributes: AttributeContainer([.font: NSFont.systemFont(ofSize: 40)]))) }.unpolarFont(.text)',
                "fixed:",
            ),
            ("implicit-uikit-system-font", "l.font = .systemFont(ofSize: 15)", "fixed:"),
            ("implicit-attributed-system-font", "s.font = .system(size: 15)", "fixed:"),
            ("module-qualified-swiftui-font", "let f = SwiftUI.Font.system(size: 15)", "fixed:"),
            ("explicit-uifont-init", 'let g = UIFont.init(name: "X", size: 15)', "fixed:"),
            ("nsfont-label-font", "let f = NSFont.labelFont(ofSize: 15)", "fixed:"),
            ("implicit-nsfont-user-font", "let f: NSFont = .userFont(ofSize: 15)", "fixed:"),
            ("nsfont-manager-convert-to-size", "let f = NSFontManager.shared.convert(base, toSize: 15)", "fixed:"),
            ("font-property-assignment-dot-caption2", "s.font = .caption2", None),
            ("font-property-assignment-dot-system", "s.font = .system(.caption2)", None),
            ("font-property-assignment-font-caption2", "s.font = Font.caption2", None),
            ("attribute-container-dict-font", "let a = AttributeContainer([.font: Font.caption2])", None),
            ("direct-ctfont-wrapper", 'let b = Font(CTFontCreateWithName("Helvetica" as CFString, 15, nil))', "fixed:"),
            ("coretext-ctfont-create", 'let ct = CTFontCreateWithName("Helvetica" as CFString, 15, nil)', "fixed:"),
            ("catextlayer-font-size-assignment", "textLayer.fontSize = 15", "fixed:"),
            ("subscript-keypath-font-assignment", "a[keyPath: \\.font] = ff", None),
            ("subscript-dot-font-assignment", "attrs[.font] = .caption2", None),
            ("add-attribute-font-with-size", "s.addAttribute(.font, value: base.withSize(40), range: r)", None),
            ("dict-update-value-font", "attrs.updateValue(big, forKey: .font)", None),
            ("standalone-with-size", "let derived = base.withSize(40)", "fixed:"),
            ("uikit-default-fixed-label", "let l = UILabel()", "fixed:"),
            ("appkit-default-fixed-textfield", 'let f = NSTextField(labelWithString: "x")', "fixed:"),
        )
        for case_name, expr_line, expected_marker in cases:
            with self.subTest(case=case_name), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                bad_rel = _write_swift_bypass_view(fixture, expr_line)
                report = run_visual_check(fixture, apps=("ios",))
                self.assertFalse(report.ok, f"Expected violation for {case_name}")
                joined = "\n".join(report.errors)
                self.assertIn(f"{bad_rel}:5", joined)
                if expected_marker is not None:
                    self.assertIn(expected_marker, joined)

    def test_swift_scaling_overrides_fail_and_noop_range_passes(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 Swift modifiers and UIKit/AppKit properties lowering or pinning scaling fail while no-op ranges pass."""
        cases: tuple[tuple[str, str], ...] = (
            ("env-dynamic-type-override", 'Text("a").environment(\\.dynamicTypeSize, .xSmall)'),
            ("env-size-category-override", 'Text("a").environment(\\.sizeCategory, .small)'),
            (
                "transform-env-dynamic-type-override",
                'Text("a").transformEnvironment(\\.dynamicTypeSize) { $0 = .xSmall }',
            ),
            ("dynamic-type-pinned-single-value", 'Text("a").dynamicTypeSize(.accessibility5)'),
            ("dynamic-type-capped-below-ax5", 'Text("a").dynamicTypeSize(...DynamicTypeSize.xxLarge)'),
            ("dynamic-type-raised-minimum-ax5", 'Text("a").unpolarFont(.text).dynamicTypeSize(.accessibility5...)'),
            ("dynamic-type-raised-minimum-xxxlarge", 'Text("a").unpolarFont(.text).dynamicTypeSize(.xxxLarge...)'),
            ("minimum-scale-factor-lowers-scaling", 'Text("a").minimumScaleFactor(0.2)'),
            ("swiftui-text-scale-secondary", 'Text("a").unpolarFont(.text).textScale(.secondary)'),
            ("swiftui-font-design-serif", 'Text("a").unpolarFont(.text).fontDesign(.serif)'),
            ("swiftui-monospaced-modifier", 'Text("a").unpolarFont(.text).monospaced()'),
            ("swiftui-font-width-compressed", 'Text("a").unpolarFont(.text).fontWidth(.compressed)'),
            ("control-size-modifier", 'Button("a") {}.controlSize(.mini)'),
            ("environment-control-size", 'Button("a") {}.environment(\\.controlSize, .mini)'),
            ("appkit-control-size-assignment", "button.controlSize = .small"),
            ("uikit-adjusts-font-size-to-fit-width", "label.adjustsFontSizeToFitWidth = true"),
            ("uikit-adjusts-font-size-to-fit-width-non-literal", "label.adjustsFontSizeToFitWidth = flag"),
            ("uikit-disables-dynamic-type", "label.adjustsFontForContentSizeCategory = false"),
            ("uikit-disables-dynamic-type-non-literal", "label.adjustsFontForContentSizeCategory = isEnabled"),
            ("uikit-max-content-size-category", "v.maximumContentSizeCategory = .large"),
            ("uikit-trait-overrides-preferred-size-category", "v.traitOverrides.preferredContentSizeCategory = .small"),
            ("uikit-set-override-trait-collection", "vc.setOverrideTraitCollection(tc, forChild: child)"),
            (
                "uikit-trait-collection-preferred-size-category",
                "let tc = UITraitCollection(preferredContentSizeCategory: .small)",
            ),
        )
        for case_name, expr_line in cases:
            with self.subTest(case=case_name), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                bad_rel = _write_swift_bypass_view(fixture, expr_line)
                report = run_visual_check(fixture, apps=("ios",))
                self.assertFalse(report.ok, f"Expected violation for {case_name}")
                self.assertIn(f"{bad_rel}:5", "\n".join(report.errors))

        for case_name, expr_line in (
            (
                "non-restrictive-dynamic-type-range",
                'Text("ok").unpolarFont(.text).dynamicTypeSize(...DynamicTypeSize.accessibility5)',
            ),
            ("qualified-unpolar-font-token", 'Text("ok").unpolarFont(UnpolarTextSize.title)'),
            (
                "ternary-unpolar-font-expression",
                'Text("ok").font(flag ? UnpolarTextSize.title.font : UnpolarTextSize.note.font)',
            ),
            ("non-text-image-scale-effect", 'Image(systemName: "gear").scaleEffect(0.9)'),
        ):
            with self.subTest(case=case_name), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                _write_swift_bypass_view(fixture, expr_line)
                report = run_visual_check(fixture, apps=("ios",))
                self.assertTrue(report.ok, f"Expected valid Swift case '{case_name}' to pass: {report.errors}")

    def test_swift_fixed_vs_non_token_classification(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 Dynamic-Type custom fonts report non-token while ternary with .system(size:) reports fixed."""
        with tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            probe_rel = "platform/apple/ios/App/ClassifyView.swift"
            (fixture / probe_rel).write_text(
                "\n".join(
                    [
                        "import SwiftUI",
                        "struct ClassifyView: View {",
                        "    let cond = true",
                        "    var body: some View {",
                        "        VStack {",
                        '            Text("a").font(.custom("X", size: 15))',
                        '            Text("b").font(cond ? .system(size: 15) : .custom("X", size: 12, relativeTo: .body))',
                        "        }",
                        "    }",
                        "}",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            report = run_visual_check(fixture, apps=("ios",))
            self.assertFalse(report.ok)
            line6 = [e for e in report.errors if f"{probe_rel}:6:" in e]
            line7 = [e for e in report.errors if f"{probe_rel}:7:" in e]
            self.assertEqual(len(line6), 1)
            self.assertIn("non-token font", line6[0])
            self.assertEqual(len(line7), 1)
            self.assertIn("fixed font size", line7[0])

    def test_css_token_and_scaling_bypasses_fail(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 CSS token redefinitions, root overrides, imports, escapes, and font-face at-rules fail."""
        cases: tuple[tuple[str, str], ...] = (
            ("css-token-redefinition-outside-tokens-css", ":root { --size-text: 0.5rem; }\n"),
            ("css-star-root-font-size-override", "* { font-size: var(--size-title); }\n"),
            ("css-at-import-rejected", "@import url('https://example.com/x.css');\n"),
            ("css-upper-at-import-rejected", "@IMPORT url('https://example.com/x.css');\n"),
            ("css-escaped-property-rejected", ".x { font\\-size: 40px; }\n"),
            ("css-escaped-html-selector-rejected", "h\\74ml { font-size: var(--size-note); }\n"),
            ("css-mixed-case-html-selector-rejected", "hTML { font-size: var(--size-note); }\n"),
            (
                "css-namespace-html-selector-rejected",
                "@namespace x url(http://www.w3.org/1999/xhtml); x|html { font-size: var(--size-note); }\n",
            ),
            ("css-webkit-font-size-wrong-token-rejected", ".a { -webkit-font-size: var(--font); }\n"),
            ("css-not-root-selector-rejected", ":not(.zz) { font-size: var(--size-title); }\n"),
            ("css-compound-class-root-selector-rejected", ".x:root { font-size: var(--size-title); }\n"),
            ("css-compound-id-root-selector-rejected", "#a:root { font-size: var(--size-title); }\n"),
            ("css-attr-root-selector-rejected", "[lang] { font-size: var(--size-title); }\n"),
            ("css-font-face-rejected", '@font-face { font-family: "Custom"; src: local("Arial"); }\n'),
        )
        for css_case, css_prefix in cases:
            with self.subTest(case=css_case), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                popup_css = fixture / "platform/web-extension/static/popup.css"
                popup_css.write_text(css_prefix + popup_css.read_text(encoding="utf-8"), encoding="utf-8")
                report = run_visual_check(fixture, apps=("ios",))
                self.assertFalse(report.ok, f"Expected violation for {css_case}")
                joined = "\n".join(report.errors)
                self.assertIn("platform/web-extension/static/popup.css:1", joined)
                if css_case == "css-font-face-rejected":
                    self.assertIn("@font-face", joined)
                    self.assertNotIn("root <html>", joined)

        with self.subTest(case="css-missing-body-universal-inheritance"), tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            popup_css = fixture / "platform/web-extension/static/popup.css"
            popup_css.write_text(
                popup_css.read_text(encoding="utf-8").replace("font-size: var(--size-text);\n", ""),
                encoding="utf-8",
            )
            report = run_visual_check(fixture, apps=("ios",))
            self.assertFalse(report.ok, "Missing body font-size universal inheritance must fail STYLE-01")
            self.assertIn("universal inheritance", "\n".join(report.errors))

        with self.subTest(case="css-non-typography-transform-allowed"), tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            popup_css = fixture / "platform/web-extension/static/popup.css"
            popup_css.write_text(
                popup_css.read_text(encoding="utf-8") + "\n.spinner { transform: translate3d(0, 0, 0); }\n",
                encoding="utf-8",
            )
            report = run_visual_check(fixture, apps=("ios",))
            self.assertTrue(report.ok, f"Non-typography CSS transform must not fail STYLE-01: {report.errors}")

    def test_html_style_and_ua_default_bypasses_fail(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 Inline HTML styles, external links, root class/id, and unstyled UA heading/mono tags fail."""
        cases: tuple[tuple[str, str], ...] = (
            ("html-inline-style-attr", '<html><body style="font-size: 14px">Hi</body></html>\n'),
            (
                "html-inline-style-tag",
                "<html><head><style>body { font-size: 14px; }</style></head><body>Hi</body></html>\n",
            ),
            ("html-font-tag", '<html><body><font size="7">Hi</font></body></html>\n'),
            ("html-svg-font-size-attr", '<html><body><svg><text font-size="40">Hi</text></svg></body></html>\n'),
            (
                "html-external-stylesheet-link",
                '<html><head><link rel="stylesheet" href="https://cdn.example.com/x.css" /></head><body>Hi</body></html>\n',
            ),
            ("html-root-class-attr", '<html class="x"><body>Hi</body></html>\n'),
            ("html-unstyled-h2-ua-size", "<html><body><h2>Heading</h2></body></html>\n"),
            ("html-unstyled-code-ua-mono", "<html><body><code>mono</code></body></html>\n"),
            ("html-unstyled-button-ua-control", "<html><body><button>Go</button></body></html>\n"),
            ("html-unstyled-input-ua-control", '<html><body><input type="text" /></body></html>\n'),
        )
        for html_case, html_body in cases:
            with self.subTest(case=html_case), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                popup_html = fixture / "platform/web-extension/static/popup.html"
                popup_html.write_text(html_body, encoding="utf-8")
                report = run_visual_check(fixture, apps=("ios",))
                self.assertFalse(report.ok, f"Expected violation for {html_case}")
                self.assertIn("platform/web-extension/static/popup.html:1", "\n".join(report.errors))

    def test_four_sizes_in_tokens_json_rejected_by_style_not_gen(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 Four sizes in tokens.json leave GEN-01 unblocked while advisory STYLE-01 fails naming app, file, line, and sizes."""
        with tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            tokens_path = fixture / TOKENS_SOURCE_REL
            payload = json.loads(tokens_path.read_text(encoding="utf-8"))
            payload["typography"]["sizes"].append({"id": "extra", "css_rem": "0.75rem", "swift_text_style": "caption"})
            tokens_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            _, write_errs = write_generated_tokens(fixture)
            self.assertEqual(write_errs, [], f"GEN-01 must remain unblocked by STYLE-01 cap: {write_errs}")
            gen_errs, _ = check_generated_tokens(fixture)
            self.assertEqual(gen_errs, [], f"GEN-01 must not enforce advisory STYLE-01 cap: {gen_errs}")
            vis_report = run_visual_check(fixture, apps=("ios",))
            self.assertFalse(vis_report.ok, "Expected STYLE-01 visual-check to reject 4 sizes in tokens.css")
            joined = "\n".join(vis_report.errors)
            self.assertIn("[app=ios]", joined)
            self.assertIn(f"{CSS_TOKENS_REL}:", joined)
            self.assertIn("max 3", joined)
            self.assertIn("extra", joined)

    def test_new_swift_subdir_under_platform_apple_scanned(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 New subdirectories under platform/apple/shared are scanned automatically by visual-check."""
        with tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            new_view_rel = "platform/apple/shared/Settings/BadSettingsView.swift"
            new_view_path = fixture / new_view_rel
            new_view_path.parent.mkdir(parents=True, exist_ok=True)
            new_view_path.write_text(
                'import SwiftUI\nstruct BadSettingsView: View { var body: some View { Text("x").font(.system(size: 15)) } }\n',
                encoding="utf-8",
            )
            report = run_visual_check(fixture, apps=("ios", "macos"))
            self.assertFalse(report.ok, "Expected Swift view in new subdirectory to be scanned and rejected")
            joined = "\n".join(report.errors)
            self.assertIn(f"[app=ios] {new_view_rel}:2", joined)
            self.assertIn(f"[app=macos] {new_view_rel}:2", joined)

    def test_b2_token_only_and_shared_token_counted_once(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 @entry-platform-web-extension-20261221-01 B2: token-only code passes and counts shared app/extension tokens once."""
        with tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            report = run_visual_check(fixture, apps=("ios", "macos"))
            self.assertTrue(report.ok, f"Expected token-only fixture to pass: {report.errors}")
            self.assertEqual(len(report.apps), 2)
            for app_summary in report.apps:
                self.assertEqual(app_summary.sizes_used, ("note", "text", "title"))

    def test_b3_unparseable_swift_and_css_fail_naming_file(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 B3: unparseable Swift or CSS fails naming the file."""
        with self.subTest(case="unparseable-swift"), tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            broken_swift = "platform/apple/ios/App/BrokenSyntax.swift"
            (fixture / broken_swift).write_text("struct Broken { func f( {\n", encoding="utf-8")
            report = run_visual_check(fixture, apps=("ios",))
            self.assertFalse(report.ok)
            joined = "\n".join(report.errors)
            self.assertIn(broken_swift, joined)
            self.assertIn("unparseable Swift", joined)

        with self.subTest(case="unparseable-css"), tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            broken_css = "platform/web-extension/static/popup.css"
            (fixture / broken_css).write_text("body { font-size: var(--size-text);\n", encoding="utf-8")
            report = run_visual_check(fixture, apps=("ios",))
            self.assertFalse(report.ok)
            joined = "\n".join(report.errors)
            self.assertIn(broken_css, joined)
            self.assertIn("unparseable CSS", joined)

    def test_b4_string_literal_with_fixed_font_counts_no_size(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 B4: string literal holding '.font(.system(size: 15))' counts zero sizes because AST parsing is used."""
        with tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            (fixture / "platform/apple/shared/UI/ShellView.swift").write_text(
                "\n".join(
                    [
                        "import SwiftUI",
                        "struct LiteralOnlyView: View {",
                        '    let sample = ".font(.system(size: 15))"',
                        "    // Example ignored comment: .font(.system(size: 24))",
                        "    var body: some View {",
                        "        Text(sample)",
                        "    }",
                        "}",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            shutil.rmtree(fixture / "platform/web-extension/static")
            (fixture / CSS_TOKENS_REL).unlink()
            report = run_visual_check(fixture, apps=("ios", "macos"))
            self.assertTrue(report.ok, f"String literal must not trigger visual-check violation: {report.errors}")
            for app_summary in report.apps:
                self.assertEqual(app_summary.sizes_used, ())

    def test_b6_hand_edit_to_generated_tokens_fails_gen_01(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 B6: hand-editing generated Swift or CSS token file fails GEN-01 naming the file."""
        for rel_target in (SWIFT_TOKENS_REL, CSS_TOKENS_REL):
            with self.subTest(edited_file=rel_target), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                target_path = fixture / rel_target
                target_path.write_text(
                    target_path.read_text(encoding="utf-8") + "\n/* hand edit */\n", encoding="utf-8"
                )
                errs, _ = check_generated_tokens(fixture)
                self.assertTrue(errs, f"Expected GEN-01 drift failure for {rel_target}")
                joined = "\n".join(errs)
                self.assertIn("GEN-01", joined)
                self.assertIn(rel_target, joined)

    def test_duplicate_style_or_rem_in_tokens_json_fails_gen_01(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 Duplicate swift_text_style, css_rem, Swift keyword id, or unsafe font.stack fails GEN-01."""
        cases = (
            (
                "duplicate-swift-style",
                {"id": "dup", "css_rem": "0.75rem", "swift_text_style": "body"},
                "swift_text_style",
            ),
            ("duplicate-css-rem", {"id": "dup", "css_rem": "1.125rem", "swift_text_style": "caption"}, "css_rem"),
            (
                "swift-keyword-id",
                {"id": "default", "css_rem": "0.75rem", "swift_text_style": "caption"},
                "reserved Swift keyword",
            ),
        )
        for case_name, entry, expected in cases:
            with self.subTest(case=case_name), tempfile.TemporaryDirectory() as td:
                fixture = _seed_fixture_repo(Path(td))
                tokens_path = fixture / TOKENS_SOURCE_REL
                payload = json.loads(tokens_path.read_text(encoding="utf-8"))
                payload["typography"]["sizes"].append(entry)
                tokens_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
                errs, _ = check_generated_tokens(fixture)
                self.assertTrue(errs, f"Expected GEN-01 failure for {case_name}")
                self.assertIn(expected, "\n".join(errs))

        with self.subTest(case="unsafe-font-stack"), tempfile.TemporaryDirectory() as td:
            fixture = _seed_fixture_repo(Path(td))
            tokens_path = fixture / TOKENS_SOURCE_REL
            payload = json.loads(tokens_path.read_text(encoding="utf-8"))
            payload["font"]["stack"] = "sans-serif; } body { font-size: 10px"
            tokens_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            errs, _ = check_generated_tokens(fixture)
            self.assertTrue(errs, "Expected GEN-01 failure for CSS delimiter injection in font.stack")
            self.assertIn("font.stack", "\n".join(errs))

    def test_a1_tokens_module_registered_with_changelog_and_section_5_3(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 A1: modules.yaml registers tokens with CHANGELOG.md and section 5.3 records shared/tokens/."""
        registry = yaml.safe_load((REPO_ROOT / "modules.yaml").read_text(encoding="utf-8"))
        mods = {m["id"]: m for m in registry["modules"]}
        self.assertIn("tokens", mods)
        self.assertEqual(mods["tokens"]["path"], "shared/tokens")
        self.assertEqual(mods["tokens"]["kind"], "shared")
        self.assertTrue((REPO_ROOT / "shared/tokens/CHANGELOG.md").is_file())
        monorepo_doc = (REPO_ROOT / "docs/architecture/05-monorepo.md").read_text(encoding="utf-8")
        sec_53 = monorepo_doc.split("## 5.3 ", 1)[1].split("## 5.4 ", 1)[0]
        self.assertIn("shared/tokens/", sec_53)

    def test_a2_nightly_visual_check_configured_and_pre_commit_unblocked(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 @entry-platform-apple-20261221-01 A2: STYLE-01 runs via nightly macos-26 make visual-check while pre-commit and check-fast* stay unblocked."""
        nightly = yaml.safe_load((REPO_ROOT / ".github/workflows/nightly.yml").read_text(encoding="utf-8"))
        jobs = nightly["jobs"]
        self.assertIn("check-visual", jobs)
        self.assertIn("STYLE-01", jobs["check-visual"]["name"])
        self.assertEqual(jobs["check-visual"]["runs-on"], "macos-26")
        steps = jobs["check-visual"]["steps"]
        self.assertTrue(any("make visual-check" in str(s.get("run", "")) for s in steps))

        pre_commit = (REPO_ROOT / ".githooks/pre-commit").read_text(encoding="utf-8")
        self.assertNotIn("visual-check", pre_commit)

        makefile_lines = (REPO_ROOT / "Makefile").read_text(encoding="utf-8").splitlines()
        recipes: dict[str, list[str]] = {}
        current_target: str | None = None
        for line in makefile_lines:
            if line and not line[0].isspace() and ":" in line and not line.startswith("#"):
                current_target = line.split(":", 1)[0].strip()
                recipes.setdefault(current_target, []).append(line)
            elif current_target is not None and line.startswith("\t"):
                recipes[current_target].append(line)
            elif line.strip() == "":
                current_target = None
        for target in ("check-fast", "check-fast-portable", "check-fast-staged", "check-fast-swift"):
            self.assertIn(target, recipes, f"Missing Makefile target '{target}'")
            self.assertNotIn(
                "visual-check",
                "\n".join(recipes[target]),
                f"Advisory STYLE-01 visual-check must not run inside blocking target '{target}'",
            )

    def test_a3_swift_and_css_ast_parsers_pinned_in_tooling_locks(self) -> None:
        """@task-P11 @entry-tokens-20261221-01 A3: tree-sitter-swift and postcss AST parsers are pinned under PKG-01 locks and licenses.yaml."""
        toolchain = json.loads((REPO_ROOT / "tools/repo/toolchain.json").read_text(encoding="utf-8"))
        self.assertEqual(toolchain["parser_grammars"]["swift"]["ast_parser"], "tree-sitter-swift")
        self.assertEqual(toolchain["parser_grammars"]["css"]["parser"], "postcss")

        uv_lock = (REPO_ROOT / "uv.lock").read_text(encoding="utf-8")
        self.assertIn('name = "tree-sitter"', uv_lock)
        self.assertIn('name = "tree-sitter-swift"', uv_lock)

        pnpm_lock = (REPO_ROOT / "pnpm-lock.yaml").read_text(encoding="utf-8")
        self.assertIn("postcss:", pnpm_lock)

        licenses = yaml.safe_load((REPO_ROOT / "licenses.yaml").read_text(encoding="utf-8"))
        approved_ids = {entry["id"] for entry in licenses["inputs"] if entry.get("status") == "approved"}
        self.assertTrue({"tree-sitter", "tree-sitter-swift", "postcss"}.issubset(approved_ids))


if __name__ == "__main__":
    unittest.main()
