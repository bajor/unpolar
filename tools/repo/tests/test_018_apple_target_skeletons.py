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

FORBIDDEN_SIGNING_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("concrete DEVELOPMENT_TEAM", re.compile(r'DEVELOPMENT_TEAM\s*=\s*"?[A-Z0-9]{10}"?')),
    (
        "private Apple signing identity",
        re.compile(r"Apple (?:Development|Distribution):\s*[^\"'\n]+"),
    ),
    (
        "private iPhone/Mac certificate",
        re.compile(r"(?:iPhone|Mac|3rd Party Mac) (?:Developer|Distribution):\s*[^\"'\n]+"),
    ),
    (
        "provisioning profile specifier",
        re.compile(r'PROVISIONING_PROFILE_SPECIFIER\s*=\s*"?[A-Za-z0-9._-]+"?'),
    ),
)

FORBIDDEN_ENTITLEMENT_SUBSTRINGS: tuple[str, ...] = (
    "icloud",
    "cloudkit",
    "com.apple.security.network.client",
    "com.apple.security.network.server",
    "storekit",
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


def _scan_for_private_signing(text: str) -> list[str]:
    hits: list[str] = []
    for label, pattern in FORBIDDEN_SIGNING_PATTERNS:
        if pattern.search(text):
            hits.append(label)
    return hits


def _inspect_packaging_tree(root: Path) -> list[str]:
    """Validate task 018 packaging, entitlements, privacy manifests, and zero weights."""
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
        raw_lower = path.read_text(encoding="utf-8").lower()
        for bad in FORBIDDEN_ENTITLEMENT_SUBSTRINGS:
            if bad in raw_lower:
                errors.append(f"{rel}: forbidden entitlement '{bad}'")
        ent = _load_plist(path)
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
        errors.append(f"unscheduled model weight present in R1 skeleton: {weight.relative_to(root).as_posix()}")

    return errors


class AppleTargetSkeletonsTests(unittest.TestCase):
    """@task-018 behavioral (B1-B4) and architecture (A1-A2) verification."""

    def test_b1_clean_public_project_declares_all_targets_with_warnings_as_errors(self) -> None:
        """@task-018 @REQ-OPEN-SOURCE @entry-platform-apple-20261217-01 @entry-platform-apple-ios-20261217-01 @entry-platform-apple-macos-20261217-01 B1: clean public project declares all app, extension, XPC, and bundled-model targets with warnings as errors and zero Premium secrets."""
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
            "UnpolarMacOS": ("application", "macOS", "app.unpolar.macos"),
            "UnpolarMacOSSafariExtension": ("app-extension", "macOS", "app.unpolar.macos.safari"),
            "UnpolarMacOSInferenceXPC": ("xpc-service", "macOS", "app.unpolar.macos.inference-xpc"),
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

        copy_script = (
            REPO_ROOT / "platform/apple/shared/BundledModel/copy-bundled-model-resources.sh"
        ).read_text(encoding="utf-8")
        self.assertIn('cp -c "${SRC}" "${DST}" 2>/dev/null || cp "${SRC}" "${DST}"', copy_script)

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
        """@task-018 @REQ-FREE @REQ-NO-COLLECTION @entry-platform-apple-20261217-01 @entry-platform-apple-ios-20261217-01 @entry-platform-apple-macos-20261217-01 B2: skeleton app and extension are inert, ask for no purchase or account, make no external request, and write no collected record."""
        swift_sources = sorted(
            p
            for p in (REPO_ROOT / "platform/apple").rglob("*.swift")
            if "Tests" not in p.parts
        )
        self.assertGreaterEqual(len(swift_sources), 6)
        combined_swift = "\n".join(p.read_text(encoding="utf-8") for p in swift_sources)
        for forbidden_api in ("URLSession", "StoreKit", "CloudKit", "CKContainer", "NLTagger", "NWConnection"):
            self.assertNotIn(forbidden_api, combined_swift)

        # Verify macOS App Group runtime lookup uses SecTaskCopyValueForEntitlement and fail-closed semantics.
        resolver_src = (
            REPO_ROOT / "platform/apple/shared/Store/AppGroupContainerResolver.swift"
        ).read_text(encoding="utf-8")
        self.assertIn("SecTaskCopyValueForEntitlement", resolver_src)
        self.assertIn('"com.apple.security.application-groups"', resolver_src)
        self.assertIn("group.app.unpolar.shared", resolver_src)
        self.assertIn("#if DEBUG", resolver_src)
        self.assertIn("--unpolar-fixture-mode", resolver_src)
        self.assertIn("return .unavailable(", resolver_src)

        # Verify inert Safari Web Extension manifests request zero host or optional permissions.
        for manifest_rel in (
            "platform/apple/ios/Extension/Resources/manifest.json",
            "platform/apple/macos/Extension/Resources/manifest.json",
        ):
            manifest = json.loads((REPO_ROOT / manifest_rel).read_text(encoding="utf-8"))
            self.assertEqual(manifest.get("manifest_version"), 3)
            self.assertEqual(manifest.get("permissions"), [])
            self.assertNotIn("host_permissions", manifest)
            self.assertNotIn("optional_host_permissions", manifest)
            self.assertNotIn("content_scripts", manifest)

    def test_b3_packaging_metadata_entitlements_privacy_and_seeded_deviations(self) -> None:
        """@task-018 @entry-platform-apple-ios-20261217-01 @entry-platform-apple-macos-20261217-01 B3: Info.plist, entitlements, XPC service, UnpolarBundledModel, AppIcon, Localizable.xcstrings, and PrivacyInfo.xcprivacy satisfy all R1 requirements and fail on seeded model weight or CloudKit entitlement."""
        self.assertEqual(_inspect_packaging_tree(REPO_ROOT), [])

        ios_info = _load_plist(REPO_ROOT / "platform/apple/ios/App/Info.plist")
        self.assertEqual(ios_info.get("UIRequiredDeviceCapabilities"), ["iphone-performance-gaming-tier"])
        self.assertIsInstance(ios_info.get("UILaunchScreen"), dict)
        self.assertIs(ios_info.get("ITSAppUsesNonExemptEncryption"), False)
        self.assertEqual(ios_info.get("CFBundleLocalizations"), ["en", "pl"])

        mac_info = _load_plist(REPO_ROOT / "platform/apple/macos/App/Info.plist")
        self.assertIs(mac_info.get("ITSAppUsesNonExemptEncryption"), False)
        self.assertTrue(str(mac_info.get("LSApplicationCategoryType", "")).startswith("public.app-category."))
        self.assertEqual(mac_info.get("CFBundleLocalizations"), ["en", "pl"])
        # macOS Info.plist must never contain $(TeamIdentifierPrefix).
        self.assertNotIn(
            "TeamIdentifierPrefix",
            (REPO_ROOT / "platform/apple/macos/App/Info.plist").read_text(encoding="utf-8"),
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

        # Seeded deviation #1a: adding an unscheduled model weight fails B3 inspection.
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "seeded-weight"
            shutil.copytree(REPO_ROOT / "platform", copy_root / "platform")
            (copy_root / "platform/apple/shared/BundledModel/rogue.gguf").write_bytes(b"GGUF")
            errs = _inspect_packaging_tree(copy_root)
            self.assertTrue(any("rogue.gguf" in err for err in errs), errs)

        # Seeded deviation #1b: adding a CloudKit entitlement to the extension target fails B3 inspection.
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "seeded-cloudkit"
            shutil.copytree(REPO_ROOT / "platform", copy_root / "platform")
            ext_ent = copy_root / "platform/apple/ios/Extension/UnpolarIOSSafariExtension.entitlements"
            ent_data = _load_plist(ext_ent)
            ent_data["com.apple.developer.icloud-services"] = ["CloudKit"]
            with ext_ent.open("wb") as fh:
                plistlib.dump(ent_data, fh)
            errs = _inspect_packaging_tree(copy_root)
            self.assertTrue(any("icloud" in err or "cloudkit" in err for err in errs), errs)

    def test_b4_check_r1_performance_rejects_missing_floor_mobile_row(self) -> None:
        """@task-018 @entry-perf-20261217-01 B4: make check-r1-performance validates budgets and memory ledger cleanly and fails naming the missing floor-mobile row when a candidate record set omits floor-mobile."""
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
                                "regression_pct": 2.0,
                                "peak_mib": 44.0,
                                "outcome": "pass",
                            },
                            {
                                "device_class": "floor-mac",
                                "workload": "launch_idle",
                                "metric": "app_launch_cold_ms",
                                "value": 280.0,
                                "regression_pct": 1.5,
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
                                "regression_pct": 1.5,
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

    def test_a1_no_private_signing_identity_in_shared_settings_and_seeded_deviation(self) -> None:
        """@task-018 @entry-platform-apple-20261217-01 A1: shared build settings contain zero private signing identities, and committing one fails the check."""
        for rel in ("project.yml", "Unpolar.xcodeproj/project.pbxproj"):
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertEqual(_scan_for_private_signing(text), [], f"Private signing found in {rel}")

        # Seeded deviation #3: committing a signing identity / team ID to a shared build setting fails A1.
        seeded_setting = PROJECT_YML.read_text(encoding="utf-8").replace(
            'DEVELOPMENT_TEAM: ""',
            'DEVELOPMENT_TEAM: "ABCDE12345"\n    CODE_SIGN_IDENTITY: "Apple Development: Private User (ABCDE12345)"',
        )
        hits = _scan_for_private_signing(seeded_setting)
        self.assertTrue(hits, "Seeded private signing identity must fail A1")

    def test_a2_own_01_classification_and_explicit_schemes(self) -> None:
        """@task-018 @entry-perf-20261217-01 A2: OWN-01 classifies targets under platform/apple/{shared,ios,macos}, perf/budgets.yaml and perf/memory-ledger.yaml under root_set, and project.yml declares explicit schemes for each app."""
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

        # Confirm every source path in project.yml belongs strictly to platform/apple/{shared,ios,macos} or perf/.
        allowed_prefixes = (
            "platform/apple/shared/",
            "platform/apple/ios/",
            "platform/apple/macos/",
            "perf/",
        )
        for target_name, target in spec["targets"].items():
            for src in target.get("sources", []):
                src_path = src["path"] if isinstance(src, dict) else str(src)
                self.assertTrue(
                    src_path.startswith(allowed_prefixes),
                    f"Target '{target_name}' source '{src_path}' escapes owned Apple/perf paths",
                )


if __name__ == "__main__":
    unittest.main()
