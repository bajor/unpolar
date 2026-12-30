"""Native behavioral and architecture tests for task 018 (B1-B4, A1-A2, @task-018)."""

from __future__ import annotations

import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

from tools.repo.apple_audit_policy import scan_private_signing_identities
from tools.repo.apple_verify import check_xcodeproj_drift

REPO_ROOT = Path(__file__).resolve().parents[3]
PROJECT_YML = REPO_ROOT / "project.yml"
XCODEPROJ = REPO_ROOT / "Unpolar.xcodeproj"
PBXPROJ = XCODEPROJ / "project.pbxproj"

SENSITIVE_ENV_KEYS = (
    "GH_TOKEN",
    "GITHUB_TOKEN",
    "GIT_ASKPASS",
    "BASE_SHA",
    "MAKEFLAGS",
    "MFLAGS",
    "MAKELEVEL",
    "STAGED",
    "GITHUB_EVENT_NAME",
    "GITHUB_REF",
    "GITHUB_STEP_SUMMARY",
    "GITHUB_OUTPUT",
    "DEVICE_CLASS",
    "RECORDS",
    "PAYLOAD",
)

IOS_ALLOWED_ENTITLEMENT_KEYS: frozenset[str] = frozenset({"com.apple.security.application-groups"})
MACOS_ALLOWED_ENTITLEMENT_KEYS: frozenset[str] = frozenset(
    {
        "com.apple.security.app-sandbox",
        "com.apple.security.application-groups",
    }
)


def _clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in SENSITIVE_ENV_KEYS}
    env["GIT_TERMINAL_PROMPT"] = "0"
    if extra:
        env.update(extra)
    return env


def _run(
    cmd: list[str],
    *,
    cwd: Path = REPO_ROOT,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env or _clean_env(),
        check=False,
    )


def _load_plist(path: Path) -> dict[str, Any]:
    with path.open("rb") as fh:
        loaded = plistlib.load(fh)
    assert isinstance(loaded, dict), f"{path} must parse as a plist dict"
    return loaded


def _inspect_packaging_tree(root: Path) -> list[str]:
    """Validate task 018 packaging, strict entitlement allowlists, privacy manifests, and zero weights."""
    errors: list[str] = []
    entitlement_expectations = {
        "platform/apple/ios/App/UnpolarIOS.entitlements": ("ios", ["group.app.unpolar.shared"]),
        "platform/apple/ios/Extension/UnpolarIOSSafariExtension.entitlements": (
            "ios",
            ["group.app.unpolar.shared"],
        ),
        "platform/apple/macos/App/UnpolarMacOS.entitlements": (
            "macos",
            ["$(TeamIdentifierPrefix)app.unpolar.shared"],
        ),
        "platform/apple/macos/Extension/UnpolarMacOSSafariExtension.entitlements": (
            "macos",
            ["$(TeamIdentifierPrefix)app.unpolar.shared"],
        ),
        "platform/apple/macos/InferenceXPC/UnpolarMacOSInferenceXPC.entitlements": (
            "macos",
            ["$(TeamIdentifierPrefix)app.unpolar.shared"],
        ),
    }
    for rel, (plat, expected_groups) in entitlement_expectations.items():
        path = root / rel
        if not path.is_file():
            errors.append(f"missing entitlement file: {rel}")
            continue
        ent = _load_plist(path)
        allowed_keys = IOS_ALLOWED_ENTITLEMENT_KEYS if plat == "ios" else MACOS_ALLOWED_ENTITLEMENT_KEYS
        unexpected = sorted(set(ent.keys()) - allowed_keys)
        if unexpected:
            errors.append(f"{rel}: disallowed entitlement keys {unexpected}")
        if ent.get("com.apple.security.application-groups") != expected_groups:
            errors.append(f"{rel}: unexpected application-groups {ent.get('com.apple.security.application-groups')!r}")
        if plat == "macos" and ent.get("com.apple.security.app-sandbox") is not True:
            errors.append(f"{rel}: macOS target missing com.apple.security.app-sandbox = true")

    privacy_paths = (
        "platform/apple/shared/BundledModel/PrivacyInfo.xcprivacy",
        "platform/apple/ios/App/PrivacyInfo.xcprivacy",
        "platform/apple/ios/Extension/PrivacyInfo.xcprivacy",
        "platform/apple/macos/App/PrivacyInfo.xcprivacy",
        "platform/apple/macos/Extension/PrivacyInfo.xcprivacy",
        "platform/apple/macos/InferenceXPC/PrivacyInfo.xcprivacy",
    )
    for rel in privacy_paths:
        path = root / rel
        if not path.is_file():
            errors.append(f"missing privacy manifest: {rel}")
            continue
        manifest = _load_plist(path)
        if manifest.get("NSPrivacyTracking") is not False:
            errors.append(f"{rel}: NSPrivacyTracking must be false")
        api_types = {
            item.get("NSPrivacyAccessedAPIType"): item.get("NSPrivacyAccessedAPITypeReasons")
            for item in manifest.get("NSPrivacyAccessedAPITypes", [])
            if isinstance(item, dict)
        }
        if api_types.get("NSPrivacyAccessedAPICategoryFileTimestamp") != ["C617.1"]:
            errors.append(f"{rel}: missing FileTimestamp reason C617.1")
        if api_types.get("NSPrivacyAccessedAPICategorySystemBootTime") != ["35F9.1"]:
            errors.append(f"{rel}: missing SystemBootTime reason 35F9.1")

    for weight in root.rglob("*.gguf"):
        rel_parts = weight.relative_to(root).parts
        if rel_parts and rel_parts[0] in ("build", ".build"):
            continue
        errors.append(f"unscheduled model weight present in R1 skeleton: {weight.relative_to(root).as_posix()}")

    return errors


class AppleTargetSkeletonsTests(unittest.TestCase):
    """@task-018 behavioral (B1-B4) and architecture (A1-A2) verification."""

    def test_b1_clean_public_project_declares_all_targets_with_warnings_as_errors(self) -> None:
        """@task-018 @REQ-OPEN-SOURCE @entry-platform-apple-20261217-01 @entry-platform-apple-ios-20261217-01 @entry-platform-apple-macos-20261217-01 B1: clean public project declares all app, extension, XPC, UI test, and bundled-model targets with warnings as errors, wired into make check and macOS CI."""
        self.assertTrue(PROJECT_YML.is_file(), "Missing root project.yml")
        self.assertTrue(PBXPROJ.is_file(), "Missing generated Unpolar.xcodeproj/project.pbxproj")

        spec = yaml.safe_load(PROJECT_YML.read_text(encoding="utf-8"))
        self.assertIsInstance(spec, dict)
        base_settings = spec["settings"]["base"]
        self.assertEqual(base_settings["SWIFT_VERSION"], "6.0")
        self.assertEqual(base_settings["SWIFT_STRICT_CONCURRENCY"], "complete")
        self.assertIs(base_settings["SWIFT_TREAT_WARNINGS_AS_ERRORS"], True)
        self.assertIs(base_settings["GCC_TREAT_WARNINGS_AS_ERRORS"], True)

        targets = spec["targets"]
        expected_targets = {
            "UnpolarBundledModeliOS": ("framework", "iOS", "app.unpolar.bundled-model"),
            "UnpolarBundledModelmacOS": ("framework", "macOS", "app.unpolar.bundled-model"),
            "UnpolarIOS": ("application", "iOS", "app.unpolar.ios"),
            "UnpolarIOSSafariExtension": ("app-extension", "iOS", "app.unpolar.ios.safari"),
            "UnpolarIOSTests": ("bundle.unit-test", "iOS", "app.unpolar.ios.tests"),
            "UnpolarIOSUITests": ("bundle.ui-testing", "iOS", "app.unpolar.ios.uitests"),
            "UnpolarMacOS": ("application", "macOS", "app.unpolar.macos"),
            "UnpolarMacOSSafariExtension": ("app-extension", "macOS", "app.unpolar.macos.safari"),
            "UnpolarMacOSInferenceXPC": ("xpc-service", "macOS", "app.unpolar.macos.inference-xpc"),
            "UnpolarMacOSTests": ("bundle.unit-test", "macOS", "app.unpolar.macos.tests"),
            "UnpolarMacOSUITests": ("bundle.ui-testing", "macOS", "app.unpolar.macos.uitests"),
        }
        for name, (kind, plat, bundle_id) in expected_targets.items():
            self.assertIn(name, targets, f"Missing target '{name}' in project.yml")
            target = targets[name]
            self.assertEqual(target["type"], kind)
            self.assertEqual(target["platform"], plat)
            self.assertEqual(target["deploymentTarget"], "26.0")
            self.assertEqual(target["settings"]["base"]["PRODUCT_BUNDLE_IDENTIFIER"], bundle_id)

        # Verify UnpolarBundledModel is dynamic Mach-O dylib with extension API safety and Embed on .app only.
        for fw in ("UnpolarBundledModeliOS", "UnpolarBundledModelmacOS"):
            fw_base = targets[fw]["settings"]["base"]
            self.assertEqual(fw_base["MACH_O_TYPE"], "mh_dylib")
            self.assertIs(fw_base["APPLICATION_EXTENSION_API_ONLY"], True)
            scripts = targets[fw].get("postBuildScripts", [])
            self.assertTrue(scripts, f"{fw} missing resource copy phase")
            self.assertTrue(scripts[0].get("inputFileLists"))
            self.assertTrue(scripts[0].get("outputFileLists"))

        copy_script_path = REPO_ROOT / "platform/apple/shared/BundledModel/copy-bundled-model-resources.sh"
        copy_script = copy_script_path.read_text(encoding="utf-8")
        self.assertIn('cp -c "${src}" "${dst}" 2>/dev/null || cp "${src}" "${dst}"', copy_script)
        self.assertIn("UNPOLAR_SKIP_BUNDLED_WEIGHTS", copy_script)

        # Behaviorally execute copy-bundled-model-resources.sh in default and skip-weights modes (L7).
        for skip_flag in ("0", "1"):
            with tempfile.TemporaryDirectory() as tmp:
                dst_root = Path(tmp) / "out"
                script_env = _clean_env(
                    {
                        "SRCROOT": str(REPO_ROOT),
                        "TARGET_BUILD_DIR": str(dst_root),
                        "UNLOCALIZED_RESOURCES_FOLDER_PATH": "Resources",
                        "UNPOLAR_SKIP_BUNDLED_WEIGHTS": skip_flag,
                    }
                )
                run_copy = _run(["sh", str(copy_script_path)], env=script_env)
                self.assertEqual(run_copy.returncode, 0, f"copy script failed (skip={skip_flag}): {run_copy.stderr}")
                copied_manifest = dst_root / "Resources" / "BundledModelManifest.json"
                self.assertTrue(copied_manifest.is_file(), f"manifest not copied (skip={skip_flag})")
                self.assertEqual(
                    copied_manifest.read_bytes(),
                    (REPO_ROOT / "platform/apple/shared/BundledModel/BundledModelManifest.json").read_bytes(),
                )

        # Verify Do Not Embed on extensions and XPC service (ITMS-90206 guard).
        for ext_name, expected_rpath in (
            ("UnpolarIOSSafariExtension", "@executable_path/../../Frameworks"),
            ("UnpolarMacOSSafariExtension", "@executable_path/../../../../Frameworks"),
            ("UnpolarMacOSInferenceXPC", "@executable_path/../../../../Frameworks"),
        ):
            deps = targets[ext_name]["dependencies"]
            fw_deps = [d for d in deps if str(d.get("target", "")).startswith("UnpolarBundledModel")]
            self.assertEqual(len(fw_deps), 1)
            self.assertIs(fw_deps[0]["embed"], False)
            self.assertIn(expected_rpath, targets[ext_name]["settings"]["base"]["LD_RUNPATH_SEARCH_PATHS"])
            self.assertIs(targets[ext_name]["settings"]["base"]["APPLICATION_EXTENSION_API_ONLY"], True)

        # Confirm zero Premium/private references in project.yml or generated pbxproj.
        combined = PROJECT_YML.read_text(encoding="utf-8") + "\n" + PBXPROJ.read_text(encoding="utf-8")
        self.assertNotIn("unpolar-premium", combined.lower())

        # Confirm native Apple build/test check is wired into Makefile (pre-commit staged + check)
        # and manual advisory macos-26 CI workflow.
        makefile_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("check-apple:", makefile_text)
        self.assertIn("$(MAKE) check-apple", makefile_text)
        self.assertIn("tools/repo check-apple --staged", makefile_text)
        ci_wf = yaml.safe_load((REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        self.assertIn("check-apple", ci_wf["jobs"])
        self.assertEqual(ci_wf["jobs"]["check-apple"]["runs-on"], "macos-26")
        self.assertEqual(
            ci_wf["jobs"]["check-apple"]["if"],
            "github.event_name == 'workflow_dispatch' && !failure() && !cancelled() && needs.plan.outputs.run_apple == 'true'",
        )

        # On macOS, verify xcodebuild -list succeeds on the generated project.
        if sys.platform == "darwin" and shutil.which("xcodebuild"):
            listed = _run(["xcodebuild", "-project", str(XCODEPROJ), "-list", "-json"])
            self.assertEqual(listed.returncode, 0, f"xcodebuild -list failed:\n{listed.stderr}")
            info = json.loads(listed.stdout)["project"]
            for target_name in expected_targets:
                self.assertIn(target_name, info["targets"])
            self.assertIn("UnpolarIOS", info["schemes"])
            self.assertIn("UnpolarMacOS", info["schemes"])

    def test_b2_skeleton_launch_and_extension_are_inert_with_zero_network_or_collection(self) -> None:
        """@task-018 @REQ-FREE @REQ-NO-COLLECTION @entry-platform-apple-20261217-01 @entry-platform-apple-ios-20261217-01 @entry-platform-apple-macos-20261217-01 B2: skeleton app and extension are inert, enforce Team ID fail-closed App Group lookup, keep perf benchmarks decoupled (DEP-01), and request zero browser permissions."""
        swift_sources = sorted(
            p for p in (REPO_ROOT / "platform/apple").rglob("*.swift") if not ({"Tests", "UITests"} & set(p.parts))
        )
        self.assertGreaterEqual(len(swift_sources), 6)
        combined_swift = "\n".join(p.read_text(encoding="utf-8") for p in swift_sources)
        for forbidden_api in (
            "URLSession",
            "StoreKit",
            "CloudKit",
            "CKContainer",
            "NLTagger",
            "NWConnection",
        ):
            self.assertNotIn(forbidden_api, combined_swift)

        # Verify lowercase store/ path and macOS fail-closed Team ID + App Group entitlement checks.
        resolver_path = REPO_ROOT / "platform/apple/shared/store/AppGroupContainerResolver.swift"
        self.assertTrue(resolver_path.is_file(), "Expected lowercase platform/apple/shared/store/")
        resolver_src = resolver_path.read_text(encoding="utf-8")
        self.assertIn("SecTaskCopyValueForEntitlement", resolver_src)
        self.assertIn('"com.apple.security.application-groups"', resolver_src)
        self.assertIn('"com.apple.developer.team-identifier"', resolver_src)
        self.assertIn("group.app.unpolar.shared", resolver_src)
        self.assertIn("#if DEBUG", resolver_src)
        self.assertIn("--unpolar-fixture-mode", resolver_src)
        self.assertIn(".unavailable(.fixtureOverrideInvalid)", resolver_src)
        self.assertIn(".unavailable(.entitlementMissing)", resolver_src)

        # Verify perf smoke benchmark obeys perf/AGENTS.md DEP-01 (no @testable import of product targets),
        # carries scoped @task-018/@REQ-FREE/@REQ-NO-COLLECTION tags (with @device strictly on PERF-09 metrics),
        # and exercises real XCUIApplication + XCTApplicationLaunchMetric + XCTMemoryMetric.
        bench_src = (REPO_ROOT / "perf/benchmarks/LaunchIdleSmokeBenchmarks.swift").read_text(encoding="utf-8")
        self.assertNotIn("@testable import UnpolarIOS", bench_src)
        self.assertNotIn("@testable import UnpolarMacOS", bench_src)
        self.assertIn("XCUIApplication", bench_src)
        self.assertIn("XCTApplicationLaunchMetric", bench_src)
        self.assertIn("XCTMemoryMetric(application:", bench_src)
        for req_tag in ("@task-018", "@REQ-FREE", "@REQ-NO-COLLECTION", "@device"):
            self.assertIn(req_tag, bench_src)

        # Verify unit skeleton tests use Swift Testing (@Suite/@Test) with scoped behavioral tags (no @device).
        for unit_test_rel in (
            "platform/apple/ios/Tests/UnpolarIOSSkeletonTests.swift",
            "platform/apple/macos/Tests/UnpolarMacOSSkeletonTests.swift",
        ):
            test_src = (REPO_ROOT / unit_test_rel).read_text(encoding="utf-8")
            self.assertIn("import Testing", test_src)
            self.assertIn("@Suite", test_src)
            self.assertIn("@Test", test_src)
            self.assertIn("@task-018", test_src)
            self.assertIn("@REQ-NO-COLLECTION", test_src)
            self.assertNotIn("@device", test_src)

        # Verify BDD-01 discovers perf/benchmarks/LaunchIdleSmokeBenchmarks.swift with exact @task/@REQ/@device scoping (F1).
        from tools.repo.behavioral_tags import ScopeTag, discover_tests_in_tree

        discovered, parse_errs = discover_tests_in_tree(REPO_ROOT)
        self.assertEqual(parse_errs, [])
        bench_tests = {
            t.name: t for t in discovered if t.file_path == "perf/benchmarks/LaunchIdleSmokeBenchmarks.swift"
        }
        self.assertIn("testInertLaunchShowsStatusWithoutAccountOrPurchaseAndLeavesContainerEmpty", bench_tests)
        inert_ui = bench_tests["testInertLaunchShowsStatusWithoutAccountOrPurchaseAndLeavesContainerEmpty"]
        self.assertIn("018", inert_ui.task_ids)
        self.assertIn("REQ-FREE", inert_ui.req_ids)
        self.assertIn("REQ-NO-COLLECTION", inert_ui.req_ids)
        self.assertNotIn(ScopeTag.DEVICE, inert_ui.scope_tags)
        for metric_name in ("testApplicationLaunchSmokeMetric", "testApplicationIdleMemorySmokeMetric"):
            self.assertIn(metric_name, bench_tests)
            self.assertIn("018", bench_tests[metric_name].task_ids)
            self.assertIn(ScopeTag.DEVICE, bench_tests[metric_name].scope_tags)

        # Verify BDD-01 Xcode deferral branch still rejects statically skipped Swift tests (F1).
        from tools.repo.behavioral_coverage import check_behavioral_coverage
        from tools.repo.tests.test_p08_behavioral_coverage import _init_p08_fixture_repo

        with tempfile.TemporaryDirectory() as tmp:
            fixture, base_sha = _init_p08_fixture_repo(Path(tmp))
            (fixture / "Unpolar.xcodeproj").mkdir()
            apple_tests_dir = fixture / "platform/apple/ios/Tests"
            apple_tests_dir.mkdir(parents=True)
            swift_test = apple_tests_dir / "DeferredSkeletonTests.swift"
            swift_test.write_text(
                'import Testing\n@Suite("@task-P08")\nstruct DeferredSkeletonTests {\n'
                '    @Test("plain apple test")\n    func plainAppleTest() {}\n}\n',
                encoding="utf-8",
            )
            ok_cov = check_behavioral_coverage(fixture, base=base_sha)
            self.assertEqual(ok_cov.errors, [], ok_cov.errors)
            self.assertEqual(ok_cov.stats.get("apple_xcode_via_check_apple"), 1)

            swift_test.write_text(
                'import Testing\n@Suite("@task-P08")\nstruct DeferredSkeletonTests {\n'
                '    @Test("skipped apple test", .disabled("nope"))\n    func skippedAppleTest() {}\n}\n',
                encoding="utf-8",
            )
            skip_cov = check_behavioral_coverage(fixture, base=base_sha)
            self.assertTrue(
                any("skippedAppleTest" in err and "state=skipped" in err for err in skip_cov.errors),
                skip_cov.errors,
            )

        # Verify Safari Web Extension manifest (single source in platform/web-extension/manifest.json since task 019)
        # declares MV3 non-host permissions only with zero optional_host_permissions, zero <all_urls>,
        # and host_permissions/content_scripts derived strictly from shared/contracts/sites/catalog.json.
        manifest = json.loads((REPO_ROOT / "platform/web-extension/manifest.json").read_text(encoding="utf-8"))
        catalog = json.loads((REPO_ROOT / "shared/contracts/sites/catalog.json").read_text(encoding="utf-8"))
        catalog_hosts = [m["pattern"] for s in catalog.get("sites", []) for m in s.get("matches", [])]
        self.assertEqual(manifest.get("manifest_version"), 3)
        self.assertEqual(manifest.get("permissions"), ["nativeMessaging", "scripting", "storage", "tabs"])
        self.assertEqual(manifest.get("optional_host_permissions"), ["https://*/*"])
        self.assertEqual(manifest.get("host_permissions", []), catalog_hosts)
        self.assertNotIn("<all_urls>", json.dumps(manifest))

    def test_b3_packaging_metadata_entitlements_privacy_and_seeded_deviations(self) -> None:
        """@task-018 @entry-platform-apple-ios-20261217-01 @entry-platform-apple-macos-20261217-01 B3: Info.plist, strict entitlement allowlists, XPC service, UnpolarBundledModel, AppIcon, Localizable.xcstrings, and PrivacyInfo.xcprivacy satisfy all R1 requirements and fail on seeded model weight, CloudKit, or iCloud ubiquity entitlement."""
        self.assertEqual(_inspect_packaging_tree(REPO_ROOT), [])

        # Confirm EVERY CODE_SIGN_ENTITLEMENTS setting in project.pbxproj (all configs/targets) equals
        # the exact 5 audited files (M2 / N4; project.pbxproj is locked to project.yml by drift check).
        pbx_text = PBXPROJ.read_text(encoding="utf-8")
        declared_entitlements = {
            m.group(1).strip('"') for m in re.finditer(r"CODE_SIGN_ENTITLEMENTS\s*=\s*([^;]+);", pbx_text)
        }
        self.assertEqual(
            declared_entitlements,
            {
                "platform/apple/ios/App/UnpolarIOS.entitlements",
                "platform/apple/ios/Extension/UnpolarIOSSafariExtension.entitlements",
                "platform/apple/macos/App/UnpolarMacOS.entitlements",
                "platform/apple/macos/Extension/UnpolarMacOSSafariExtension.entitlements",
                "platform/apple/macos/InferenceXPC/UnpolarMacOSInferenceXPC.entitlements",
            },
        )

        ios_info = _load_plist(REPO_ROOT / "platform/apple/ios/App/Info.plist")
        self.assertEqual(ios_info.get("UIRequiredDeviceCapabilities"), ["iphone-performance-gaming-tier"])
        self.assertIsInstance(ios_info.get("UILaunchScreen"), dict)
        self.assertIs(ios_info.get("ITSAppUsesNonExemptEncryption"), False)
        self.assertEqual(ios_info.get("CFBundleLocalizations"), ["en", "pl"])

        mac_info = _load_plist(REPO_ROOT / "platform/apple/macos/App/Info.plist")
        self.assertIs(mac_info.get("ITSAppUsesNonExemptEncryption"), False)
        self.assertTrue(str(mac_info.get("LSApplicationCategoryType", "")).startswith("public.app-category."))
        self.assertEqual(mac_info.get("CFBundleLocalizations"), ["en", "pl"])

        # None of the three macOS Info.plist files may contain $(TeamIdentifierPrefix).
        for mac_plist_rel in (
            "platform/apple/macos/App/Info.plist",
            "platform/apple/macos/Extension/Info.plist",
            "platform/apple/macos/InferenceXPC/Info.plist",
        ):
            self.assertNotIn(
                "TeamIdentifierPrefix",
                (REPO_ROOT / mac_plist_rel).read_text(encoding="utf-8"),
                f"{mac_plist_rel} must never reference TeamIdentifierPrefix",
            )

        for ext_plist_rel in (
            "platform/apple/ios/Extension/Info.plist",
            "platform/apple/macos/Extension/Info.plist",
        ):
            ext_info = _load_plist(REPO_ROOT / ext_plist_rel)
            ns_ext = ext_info.get("NSExtension", {})
            self.assertEqual(ns_ext.get("NSExtensionPointIdentifier"), "com.apple.Safari.web-extension")
            self.assertEqual(
                ns_ext.get("NSExtensionPrincipalClass"),
                "$(PRODUCT_MODULE_NAME).SafariWebExtensionHandler",
            )
            self.assertIs(ext_info.get("ITSAppUsesNonExemptEncryption"), False)

        xpc_info = _load_plist(REPO_ROOT / "platform/apple/macos/InferenceXPC/Info.plist")
        self.assertEqual(xpc_info.get("CFBundlePackageType"), "XPC!")
        self.assertIs(xpc_info.get("ITSAppUsesNonExemptEncryption"), False)

        for icon_dir in (
            "platform/apple/ios/App/Assets.xcassets/AppIcon.appiconset",
            "platform/apple/macos/App/Assets.xcassets/AppIcon.appiconset",
        ):
            contents = json.loads((REPO_ROOT / icon_dir / "Contents.json").read_text(encoding="utf-8"))
            self.assertTrue(contents["images"])
            for img in contents["images"]:
                self.assertTrue((REPO_ROOT / icon_dir / img["filename"]).is_file())

        xcstrings = json.loads(
            (REPO_ROOT / "platform/apple/shared/Resources/Localizable.xcstrings").read_text(encoding="utf-8")
        )
        self.assertEqual(xcstrings["sourceLanguage"], "en")
        for key, entry in xcstrings["strings"].items():
            locs = entry.get("localizations", {})
            self.assertIn("en", locs, f"Missing EN localization for {key}")
            self.assertIn("pl", locs, f"Missing PL localization for {key}")

        copy_ignore = shutil.ignore_patterns("node_modules", ".vitest-cache", ".build")

        # Seeded deviation #1a: adding an unscheduled model weight fails B3 inspection.
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "seeded-weight"
            shutil.copytree(REPO_ROOT / "platform", copy_root / "platform", ignore=copy_ignore)
            (copy_root / "platform/apple/shared/BundledModel/rogue.gguf").write_bytes(b"GGUF")
            errs = _inspect_packaging_tree(copy_root)
            self.assertTrue(any("rogue.gguf" in err for err in errs), errs)

        # Seeded deviation #1b: adding CloudKit entitlement fails strict allowlist inspection.
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "seeded-cloudkit"
            shutil.copytree(REPO_ROOT / "platform", copy_root / "platform", ignore=copy_ignore)
            ext_ent = copy_root / "platform/apple/ios/Extension/UnpolarIOSSafariExtension.entitlements"
            ent_data = _load_plist(ext_ent)
            ent_data["com.apple.developer.icloud-services"] = ["CloudKit"]
            with ext_ent.open("wb") as fh:
                plistlib.dump(ent_data, fh)
            errs = _inspect_packaging_tree(copy_root)
            self.assertTrue(any("com.apple.developer.icloud-services" in err for err in errs), errs)

        # Seeded deviation #1c: adding iCloud ubiquity KV-store entitlement (non-obvious name) also fails allowlist.
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "seeded-ubiquity"
            shutil.copytree(REPO_ROOT / "platform", copy_root / "platform", ignore=copy_ignore)
            mac_ent = copy_root / "platform/apple/macos/App/UnpolarMacOS.entitlements"
            ent_data = _load_plist(mac_ent)
            ent_data["com.apple.developer.ubiquity-kvstore-identifier"] = "$(TeamIdentifierPrefix)app.unpolar.macos"
            with mac_ent.open("wb") as fh:
                plistlib.dump(ent_data, fh)
            errs = _inspect_packaging_tree(copy_root)
            self.assertTrue(any("ubiquity-kvstore-identifier" in err for err in errs), errs)

    def test_b4_check_r1_performance_enforces_device_rows_schema_and_regressions(self) -> None:
        """@task-018 @entry-perf-20261217-01 B4: make check-r1-performance validates single-source budgets/ledger and fails closed on missing floor-mobile, empty records, missing outcome, null budgets, excessive computed regression, or unsupported payload."""
        # Confirm launch/idle tolerances live solely under bootstrap_tolerances.launch_idle (not duplicated).
        budgets = yaml.safe_load((REPO_ROOT / "perf/budgets.yaml").read_text(encoding="utf-8"))
        for dev_key in ("floor-mobile", "floor-mac"):
            dev_section = budgets["budgets"][dev_key]
            self.assertNotIn("app_launch_cold_ms", dev_section)
            self.assertNotIn("app_launch_warm_ms", dev_section)
            self.assertNotIn("app_idle_memory_mib", dev_section)

        # Baseline config/ledger validation succeeds.
        base_run = _run(["make", "check-r1-performance"])
        self.assertEqual(base_run.returncode, 0, f"{base_run.stdout}\n{base_run.stderr}")
        self.assertIn("PERF-09:", base_run.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # Complete candidate record set with both floor-mobile and floor-mac passes.
            complete_records = tmp_path / "complete.json"
            complete_records.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "device_class": "floor-mobile",
                                "workload": "launch_idle",
                                "metric": "app_launch_cold_ms",
                                "value": 420.0,
                                "baseline_value": 410.0,
                                "peak_mib": 44.0,
                                "outcome": "pass",
                            },
                            {
                                "device_class": "floor-mac",
                                "workload": "launch_idle",
                                "metric": "app_launch_cold_ms",
                                "value": 280.0,
                                "baseline_value": 275.0,
                                "peak_mib": 46.0,
                                "outcome": "pass",
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            ok_run = _run(["make", "check-r1-performance", f"RECORDS={complete_records}"])
            self.assertEqual(ok_run.returncode, 0, f"{ok_run.stdout}\n{ok_run.stderr}")
            self.assertIn("PERF-09: OK", ok_run.stdout)

            # Candidate record set missing floor-mobile MUST FAIL naming floor-mobile (018-bdd B4).
            missing_mobile = tmp_path / "missing-mobile.json"
            missing_mobile.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "device_class": "floor-mac",
                                "workload": "launch_idle",
                                "metric": "app_launch_cold_ms",
                                "value": 280.0,
                                "baseline_value": 275.0,
                                "peak_mib": 46.0,
                                "outcome": "pass",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            fail_run = _run(["make", "check-r1-performance", f"RECORDS={missing_mobile}"])
            self.assertNotEqual(fail_run.returncode, 0, fail_run.stdout)
            self.assertIn("floor-mobile", fail_run.stderr)

            # Empty candidate directory MUST FAIL naming both floor-mobile and floor-mac.
            empty_dir = tmp_path / "empty-records"
            empty_dir.mkdir()
            empty_run = _run(["make", "check-r1-performance", f"RECORDS={empty_dir}"])
            self.assertNotEqual(empty_run.returncode, 0, empty_run.stdout)
            self.assertIn("floor-mobile", empty_run.stderr)
            self.assertIn("floor-mac", empty_run.stderr)

            # Contentless record (only device_class) MUST FAIL and not count as valid coverage.
            contentless = tmp_path / "contentless.json"
            contentless.write_text(
                json.dumps(
                    {
                        "records": [
                            {"device_class": "floor-mobile"},
                            {"device_class": "floor-mac"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            contentless_run = _run(["make", "check-r1-performance", f"RECORDS={contentless}"])
            self.assertNotEqual(contentless_run.returncode, 0, contentless_run.stdout)
            self.assertIn("outcome", contentless_run.stderr)

            # Unknown metric and unset (null) budget metric must both fail closed.
            null_budget = tmp_path / "null-budget.json"
            null_budget.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "device_class": "floor-mobile",
                                "metric": "model_load_ms",
                                "value": 120.0,
                                "outcome": "pass",
                            },
                            {
                                "device_class": "floor-mac",
                                "metric": "bogus_metric",
                                "value": 10.0,
                                "outcome": "pass",
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            null_run = _run(["make", "check-r1-performance", f"RECORDS={null_budget}"])
            self.assertNotEqual(null_run.returncode, 0, null_run.stdout)
            self.assertIn("model_load_ms", null_run.stderr)
            self.assertIn("bogus_metric", null_run.stderr)

            # Computed regression exceeding 15% must fail even when reported regression_pct is understated.
            regressed = tmp_path / "regressed.json"
            regressed.write_text(
                json.dumps(
                    {
                        "records": [
                            {
                                "device_class": "floor-mobile",
                                "metric": "app_launch_cold_ms",
                                "baseline_value": 100.0,
                                "value": 120.0,
                                "regression_pct": 1.0,
                                "outcome": "pass",
                            },
                            {
                                "device_class": "floor-mac",
                                "metric": "app_launch_cold_ms",
                                "baseline_value": 100.0,
                                "value": 101.0,
                                "outcome": "pass",
                            },
                        ]
                    }
                ),
                encoding="utf-8",
            )
            reg_run = _run(["make", "check-r1-performance", f"RECORDS={regressed}"])
            self.assertNotEqual(reg_run.returncode, 0, reg_run.stdout)
            self.assertIn("regression", reg_run.stderr)

            # Unsupported --payload must fail closed in R1 skeleton.
            payload_run = _run(["make", "check-r1-performance", "PAYLOAD=fixture.json"])
            self.assertNotEqual(payload_run.returncode, 0, payload_run.stdout)
            self.assertIn("PAYLOAD", payload_run.stderr)

            # Null YAML sections (including nested null metric mappings) must produce clean PERF errors, never AttributeError (L6 / N5).
            from tools.repo.r1_performance import check_r1_performance

            for case_name, budgets_body in (
                ("top-null", "schema: 1\nbudgets: null\nbootstrap_tolerances: null\n"),
                (
                    "nested-null",
                    "schema: 1\nmemory_unit: MiB\nbudgets:\n  floor-mobile:\n    extension_peak_memory_mib: null\n  floor-mac:\n    xpc_service_peak_memory_mib: null\n",
                ),
            ):
                null_repo = tmp_path / f"null-yaml-{case_name}"
                (null_repo / "perf").mkdir(parents=True)
                (null_repo / "perf/budgets.yaml").write_text(budgets_body, encoding="utf-8")
                (null_repo / "perf/memory-ledger.yaml").write_text("schema: 1\n", encoding="utf-8")
                null_yaml_res = check_r1_performance(null_repo, records_path=complete_records)
                self.assertTrue(null_yaml_res.errors, case_name)
                self.assertTrue(
                    all(e.startswith(("PERF-09:", "PERF-03:")) for e in null_yaml_res.errors),
                    null_yaml_res.errors,
                )

    def test_a1_no_private_signing_identity_in_shared_settings_and_seeded_deviation(self) -> None:
        """@task-018 @entry-platform-apple-20261217-01 A1: shared project.yml, pbxproj, and xcschemes contain zero private signing identities, and YAML-only DEVELOPMENT_TEAM or certificate identity each fail A1."""
        schemes = sorted((XCODEPROJ / "xcshareddata" / "xcschemes").glob("*.xcscheme"))
        self.assertGreaterEqual(len(schemes), 2, "Expected shared UnpolarIOS and UnpolarMacOS schemes")

        for path in (PROJECT_YML, PBXPROJ, *schemes):
            text = path.read_text(encoding="utf-8")
            self.assertEqual(
                scan_private_signing_identities(text),
                [],
                f"Private signing found in {path.relative_to(REPO_ROOT).as_posix()}",
            )

        # Seeded deviation #3a: YAML-only DEVELOPMENT_TEAM (without any Apple Development string) fails A1.
        seeded_yaml_team = PROJECT_YML.read_text(encoding="utf-8").replace(
            'DEVELOPMENT_TEAM: ""',
            'DEVELOPMENT_TEAM: "ABCDE12345"',
        )
        team_hits = scan_private_signing_identities(seeded_yaml_team)
        self.assertIn("concrete DEVELOPMENT_TEAM", team_hits)

        # Seeded deviation #3b: private Apple Development identity fails A1.
        seeded_identity = 'CODE_SIGN_IDENTITY: "Apple Development: Private User (ABCDE12345)"\n'
        id_hits = scan_private_signing_identities(seeded_identity)
        self.assertIn("private Apple signing identity", id_hits)

        # Seeded deviation #3c: provisioning profile specifier in YAML fails A1.
        seeded_profile = 'PROVISIONING_PROFILE_SPECIFIER: "Unpolar_AppStore_Profile"\n'
        prof_hits = scan_private_signing_identities(seeded_profile)
        self.assertIn("provisioning profile specifier", prof_hits)

    def test_a2_own_01_classification_explicit_schemes_and_zero_xcodeproj_drift(self) -> None:
        """@task-018 @entry-perf-20261217-01 A2: OWN-01 classifies targets under platform/apple/{shared,ios,macos}, perf/budgets.yaml and perf/memory-ledger.yaml under root_set, project.yml declares explicit schemes, and committed Unpolar.xcodeproj matches project.yml."""
        own_run = _run([sys.executable, "tools/repo", "check-ownership"])
        self.assertEqual(own_run.returncode, 0, f"{own_run.stdout}\n{own_run.stderr}")
        self.assertIn("OWN-01: OK", own_run.stdout)

        modules = yaml.safe_load((REPO_ROOT / "modules.yaml").read_text(encoding="utf-8"))
        root_set = modules["root_set"]
        self.assertIn("project.yml", root_set)
        self.assertIn("perf/budgets.yaml", root_set)
        self.assertIn("perf/memory-ledger.yaml", root_set)
        self.assertTrue((REPO_ROOT / "perf/budgets.yaml").is_file())
        self.assertTrue((REPO_ROOT / "perf/memory-ledger.yaml").is_file())

        spec = yaml.safe_load(PROJECT_YML.read_text(encoding="utf-8"))
        self.assertIn("UnpolarIOS", spec["schemes"])
        self.assertIn("UnpolarMacOS", spec["schemes"])

        # Confirm committed Unpolar.xcodeproj matches project.yml without drift (fail-closed on macOS, no network in unit tests).
        self.assertEqual(
            check_xcodeproj_drift(
                REPO_ROOT,
                require_tool=(sys.platform == "darwin"),
                allow_download=False,
            ),
            [],
        )
        # Confirm check_xcodeproj_drift fails closed when require_tool=True and xcodegen is unavailable (M1).
        orig_path = os.environ.get("PATH")
        orig_cache = os.environ.get("UNPOLAR_XCODEGEN_CACHE_DIR")
        with tempfile.TemporaryDirectory() as empty_tmp:
            try:
                os.environ["PATH"] = empty_tmp
                os.environ["UNPOLAR_XCODEGEN_CACHE_DIR"] = str(Path(empty_tmp) / "no-cache")
                missing_errs = check_xcodeproj_drift(REPO_ROOT, require_tool=True, allow_download=False)
                self.assertTrue(any("xcodegen" in err.lower() for err in missing_errs), missing_errs)
            finally:
                if orig_path is None:
                    os.environ.pop("PATH", None)
                else:
                    os.environ["PATH"] = orig_path
                if orig_cache is None:
                    os.environ.pop("UNPOLAR_XCODEGEN_CACHE_DIR", None)
                else:
                    os.environ["UNPOLAR_XCODEGEN_CACHE_DIR"] = orig_cache

        # Confirm check_xcodeproj_drift fails closed when toolchain.json range excludes installed xcodegen or has invalid max_exclusive (Round-5 N1 / Round-6 T1).
        for bad_label, mutator, expected_substr in (
            ("excluded-min", lambda cfg: cfg["apple"]["xcodegen"].update({"min": "2.99.0"}), ">=2.99.0"),
            (
                "invalid-max",
                lambda cfg: cfg["apple"]["xcodegen"].update({"max_exclusive": "not-a-ver"}),
                "max_exclusive",
            ),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                fake_root = Path(tmp) / bad_label
                (fake_root / "tools/repo").mkdir(parents=True)
                (fake_root / "Unpolar.xcodeproj").mkdir()
                shutil.copy2(PROJECT_YML, fake_root / "project.yml")
                shutil.copy2(PBXPROJ, fake_root / "Unpolar.xcodeproj/project.pbxproj")
                tc = json.loads((REPO_ROOT / "tools/repo/toolchain.json").read_text(encoding="utf-8"))
                mutator(tc)
                (fake_root / "tools/repo/toolchain.json").write_text(json.dumps(tc), encoding="utf-8")
                range_errs = check_xcodeproj_drift(fake_root, require_tool=True, allow_download=False)
                self.assertTrue(
                    any(expected_substr in err for err in range_errs),
                    f"Expected '{expected_substr}' in {range_errs} for {bad_label}",
                )

        # Confirm every source path in project.yml belongs strictly to platform/apple/{shared,ios,macos},
        # perf/, or the generated/pinned shared site resources (catalog.json, public_suffix_list.dat).
        allowed_prefixes = (
            "platform/apple/shared/",
            "platform/apple/ios/",
            "platform/apple/macos/",
            "perf/",
            "shared/contracts/sites/catalog.json",
            "shared/contracts/sites/public_suffix_list.dat",
        )
        for target_name, target in spec["targets"].items():
            for src in target.get("sources", []):
                src_path = src["path"] if isinstance(src, dict) else str(src)
                self.assertTrue(
                    src_path.startswith(allowed_prefixes),
                    f"Target '{target_name}' source '{src_path}' escapes owned Apple/perf paths",
                )

    def test_advisory_macos_ci_gate_and_staged_apple_triggers(self) -> None:
        """@task-018 regression: advisory macos-26 check-apple skips cleanly in ci-gate and fails if run and red; staged pre-commit triggers on Apple/workflow paths."""
        from tools.repo.ci_gate import evaluate_ci_gate, staged_apple_paths_require_check

        base_needs = {
            "plan": {"result": "success"},
            "check-fast-portable": {"result": "success"},
            "check-changelog": {"result": "success"},
            "check-behavioral-coverage": {"result": "success"},
            "check-traceability": {"result": "success"},
            "hygiene": {"result": "success"},
            "policy-gate": {"result": "success"},
            "policy-approval": {"result": "skipped"},
            "actionlint": {"result": "skipped"},
            "check-r1-performance": {"result": "success"},
            "check-apple": {"result": "skipped"},
        }
        self.assertEqual(
            evaluate_ci_gate(
                needs=base_needs,
                plan_outputs={"run_actionlint": "false", "run_apple": "true"},
                policy_outputs={"needs_maintainer_approval": "false"},
            ),
            [],
        )
        failed_errors = evaluate_ci_gate(
            needs={**base_needs, "check-apple": {"result": "failure"}},
            plan_outputs={"run_actionlint": "false", "run_apple": "true"},
            policy_outputs={"needs_maintainer_approval": "false"},
        )
        self.assertTrue(any("check-apple" in err for err in failed_errors), failed_errors)

        self.assertFalse(staged_apple_paths_require_check(["README.md", "tools/repo/ci_gate.py"]))
        for path in (
            "platform/apple/ios/App/UnpolarIOSApp.swift",
            "project.yml",
            "Unpolar.xcodeproj/project.pbxproj",
            ".github/workflows/ci.yml",
        ):
            self.assertTrue(staged_apple_paths_require_check([path]), f"Expected trigger for {path}")


if __name__ == "__main__":
    unittest.main()
