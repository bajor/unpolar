"""Native behavioral and architecture tests for task 020a (B2-B4, A1-A3, @task-020a)."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.ownership import OwnerKind, check_ownership, classify_path, load_module_registry
from tools.repo.release_scope import (
    ReleaseValidationMode,
    audit_release_candidate_for_fixture_leaks,
    check_release_scope,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT
from tools.repo.web_extension import (
    FIXTURE_CANARY_SCRIPT,
    FIXTURE_CATALOG_REL,
    FIXTURE_HOST_PERMISSION,
    FIXTURE_MANIFEST_REL,
    FixtureRouteMode,
    audit_built_extension_dir,
    audit_fixture_catalog,
    build_and_check_web_extension,
)


def _write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


class Task020aSafariFixtureRouteTests(unittest.TestCase):
    """@task-020a @REQ-SITE-CHOICE behavioral (B2-B4) and architecture (A1-A3) verification."""

    _tmp_ctx: tempfile.TemporaryDirectory[str]
    _dist_dir: Path
    _fix_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp_ctx = tempfile.TemporaryDirectory(prefix="unpolar-020a-tests-")
        tmp_path = Path(cls._tmp_ctx.name)
        cls._dist_dir = tmp_path / "dist"
        cls._fix_dir = tmp_path / "dist-fixture"
        res = build_and_check_web_extension(
            REPO_ROOT,
            out_dir=cls._dist_dir,
            report_dir=tmp_path / "report",
        )
        assert res.ok, res.errors

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp_ctx.cleanup()

    def test_b2_release_checks_reject_leaked_fixture_permission_and_resource_plus_seeded_deviation(self) -> None:
        """@task-020a @REQ-SITE-CHOICE @entry-platform-web-extension-20261224-02 B2: Release SITE-01 and REL-01 fail naming any leaked fixture permission or fixture resource; relaxing SITE-01 breaks B2."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # Candidate 1: Release bundle with a leaked fixture host permission.
            leaked_perm_dir = tmp_path / "release-leaked-perm"
            shutil.copytree(self._dist_dir, leaked_perm_dir)
            manifest_path = leaked_perm_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["host_permissions"] = [FIXTURE_HOST_PERMISSION]
            _write_json(manifest_path, manifest)

            site01_perm_errs = audit_built_extension_dir(
                leaked_perm_dir,
                label="release-leaked-perm",
                mode=FixtureRouteMode.RELEASE,
            )
            self.assertTrue(
                any(FIXTURE_HOST_PERMISSION in err and "SITE-01" in err for err in site01_perm_errs),
                site01_perm_errs,
            )

            rel_scope_errs, _ = check_release_scope(
                REPO_ROOT,
                mode=ReleaseValidationMode.FOUNDATION,
                payload=leaked_perm_dir,
            )
            self.assertTrue(
                any(FIXTURE_HOST_PERMISSION in err and "REL-01" in err for err in rel_scope_errs),
                rel_scope_errs,
            )

            # Candidate 2: Release bundle with a leaked fixture resource.
            leaked_res_dir = tmp_path / "release-leaked-resource"
            shutil.copytree(self._dist_dir, leaked_res_dir)
            shutil.copy2(self._fix_dir / FIXTURE_CANARY_SCRIPT, leaked_res_dir / FIXTURE_CANARY_SCRIPT)

            site01_res_errs = audit_built_extension_dir(
                leaked_res_dir,
                label="release-leaked-resource",
                mode=FixtureRouteMode.RELEASE,
            )
            self.assertTrue(
                any(FIXTURE_CANARY_SCRIPT in err and "SITE-01" in err for err in site01_res_errs),
                site01_res_errs,
            )

            rel01_res_errs, _ = check_release_scope(
                REPO_ROOT,
                mode=ReleaseValidationMode.FOUNDATION,
                payload=leaked_res_dir,
            )
            self.assertTrue(
                any(FIXTURE_CANARY_SCRIPT in err and "REL-01" in err for err in rel01_res_errs),
                rel01_res_errs,
            )

            # Mode contrast & load-bearing Release check: FIXTURE_TEST accepts loopback fixture route,
            # while RELEASE rejects both the fixture permission and canary script on the exact same bundle.
            seed_relaxed = audit_built_extension_dir(
                self._fix_dir,
                label="fixture-test-mode",
                mode=FixtureRouteMode.FIXTURE_TEST,
            )
            self.assertEqual(seed_relaxed, [], "Fixture test rules accept loopback fixture route")
            strict_on_same = audit_built_extension_dir(
                self._fix_dir,
                label="strict-release-check",
                mode=FixtureRouteMode.RELEASE,
            )
            self.assertTrue(
                any(FIXTURE_HOST_PERMISSION in err for err in strict_on_same)
                and any(FIXTURE_CANARY_SCRIPT in err for err in strict_on_same),
                strict_on_same,
            )

            # Inert canary messaging/DOM-read guard rejects runtime.sendMessage, runtime.connect, and runtime.connectNative.
            bad_canary_dir = tmp_path / "fixture-messaging-canary"
            shutil.copytree(self._fix_dir, bad_canary_dir)
            for forbidden_call in ("runtime.sendMessage", "runtime.connectNative"):
                (bad_canary_dir / FIXTURE_CANARY_SCRIPT).write_text(
                    f"chrome.{forbidden_call}({{}});\n",
                    encoding="utf-8",
                )
                canary_errs = audit_built_extension_dir(
                    bad_canary_dir,
                    label="fixture-messaging-canary",
                    mode=FixtureRouteMode.FIXTURE_TEST,
                )
                self.assertTrue(any(forbidden_call in err for err in canary_errs), canary_errs)

    def test_b3_release_manifest_and_catalog_exclude_fixture_site_host_and_route_plus_seeded_deviation(self) -> None:
        """@task-020a @REQ-SITE-CHOICE @entry-platform-web-extension-20261224-02 B3: Release manifest and production catalog list no fixture site, host, or route; adding a fixture site to live catalog fails."""
        prod_manifest = json.loads((self._dist_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertNotIn("host_permissions", prod_manifest)
        self.assertNotIn("optional_host_permissions", prod_manifest)
        self.assertNotIn("content_scripts", prod_manifest)
        self.assertFalse((self._dist_dir / FIXTURE_CANARY_SCRIPT).exists())
        self.assertEqual(audit_release_candidate_for_fixture_leaks(self._dist_dir, label="prod-dist"), [])

        # Production site catalog remains empty until task 045a.
        catalog_path = REPO_ROOT / "shared/contracts/sites/catalog.json"
        if catalog_path.is_file():
            live_catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            self.assertEqual(live_catalog, {"schema": 1, "sites": []})
        registry, reg_errs = load_module_registry(REPO_ROOT)
        self.assertEqual(reg_errs, [])
        assert registry is not None
        live_sites = [site.id for mod in registry.modules for site in mod.sites]
        self.assertEqual(live_sites, [])

        # Seeded deviation #2: adding a fixture site to live modules.yaml or production catalog.json fails B3.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            seeded_reg_path = tmp_path / "modules.seeded.yaml"
            raw_reg = yaml.safe_load((REPO_ROOT / "modules.yaml").read_text(encoding="utf-8"))
            for mod in raw_reg["modules"]:
                if mod["id"] == "content-filtering":
                    mod["sites"] = [{"id": "safari-fixture", "release": "R1"}]
            seeded_reg_path.write_text(yaml.safe_dump(raw_reg, sort_keys=False), encoding="utf-8")
            seeded_reg_errs, _ = check_release_scope(
                REPO_ROOT,
                registry_path=seeded_reg_path,
                mode=ReleaseValidationMode.FOUNDATION,
            )
            self.assertTrue(
                any("safari-fixture" in err and "REL-01" in err for err in seeded_reg_errs),
                seeded_reg_errs,
            )

            seeded_catalog_dir = tmp_path / "seeded-prod-catalog"
            _write_json(
                seeded_catalog_dir / "shared/contracts/sites/catalog.json",
                {
                    "schema": 1,
                    "sites": [{"id": "safari-fixture", "matches": [FIXTURE_HOST_PERMISSION]}],
                },
            )
            cat_errs = audit_release_candidate_for_fixture_leaks(seeded_catalog_dir, label="seeded-catalog")
            self.assertTrue(
                any("safari-fixture" in err and "REL-01" in err for err in cat_errs),
                cat_errs,
            )

    def test_b4_test_configuration_manifest_forbids_all_urls_and_extra_hosts_plus_seeded_deviation(self) -> None:
        """@task-020a @REQ-SITE-CHOICE @entry-platform-web-extension-20261224-02 B4: test configuration requests neither <all_urls> nor any host beyond http://127.0.0.1/*; requesting <all_urls> fails B4."""
        self.assertEqual(audit_fixture_catalog(REPO_ROOT), [])

        fix_manifest = json.loads((self._fix_dir / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(fix_manifest["host_permissions"], [FIXTURE_HOST_PERMISSION])
        self.assertNotIn("optional_host_permissions", fix_manifest)
        self.assertNotIn("<all_urls>", json.dumps(fix_manifest))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # Seeded deviation #3: requesting <all_urls> in the test configuration fails B4.
            all_urls_dir = tmp_path / "fixture-all-urls"
            shutil.copytree(self._fix_dir, all_urls_dir)
            bad_all = json.loads((all_urls_dir / "manifest.json").read_text(encoding="utf-8"))
            bad_all["host_permissions"] = ["<all_urls>"]
            _write_json(all_urls_dir / "manifest.json", bad_all)
            all_urls_errs = audit_built_extension_dir(
                all_urls_dir,
                label="fixture-all-urls",
                mode=FixtureRouteMode.FIXTURE_TEST,
            )
            self.assertTrue(any("<all_urls>" in err for err in all_urls_errs), all_urls_errs)

            # Requesting a real site host beyond the fixture host also fails B4.
            extra_host_dir = tmp_path / "fixture-extra-host"
            shutil.copytree(self._fix_dir, extra_host_dir)
            bad_extra = json.loads((extra_host_dir / "manifest.json").read_text(encoding="utf-8"))
            bad_extra["host_permissions"] = [FIXTURE_HOST_PERMISSION, "https://x.com/*"]
            _write_json(extra_host_dir / "manifest.json", bad_extra)
            extra_errs = audit_built_extension_dir(
                extra_host_dir,
                label="fixture-extra-host",
                mode=FixtureRouteMode.FIXTURE_TEST,
            )
            self.assertTrue(any("https://x.com/*" in err for err in extra_errs), extra_errs)

    def test_a1_fixture_catalog_and_manifest_owned_as_test_inputs_outside_live_sites(self) -> None:
        """@task-020a A1: OWN-01 classifies fixture catalog and manifest as test inputs under platform-web-extension, and live site entries do not list them."""
        own_errs, _ = check_ownership(REPO_ROOT)
        self.assertEqual(own_errs, [], own_errs)

        registry, reg_errs = load_module_registry(REPO_ROOT)
        self.assertEqual(reg_errs, [])
        assert registry is not None

        for rel_path in (FIXTURE_CATALOG_REL.as_posix(), FIXTURE_MANIFEST_REL.as_posix()):
            self.assertIn("/test/fixtures/", rel_path)
            cls, err = classify_path(rel_path, registry)
            self.assertIsNone(err)
            assert cls is not None
            self.assertEqual(cls.owner_kind, OwnerKind.MODULE)
            self.assertEqual(cls.module_id, "platform-web-extension")

    def test_a2_route_record_maps_all_r1_journeys_and_x_instagram_release_qualification(self) -> None:
        """@task-020a A2: route record names how 021-023, 042-044, 050, 075, and 079 use the fixture route and assigns X and Instagram sealed-release qualification to 075 and 079."""
        route_doc_path = REPO_ROOT / "docs/safari-fixture-route.md"
        self.assertTrue(route_doc_path.is_file(), "Missing docs/safari-fixture-route.md")
        text = route_doc_path.read_text(encoding="utf-8")

        self.assertIn("127.0.0.1", text)
        self.assertIn("41973", text)
        for task_id in ("021", "022", "023", "042", "043", "044", "050", "075", "079"):
            self.assertIn(f"| `{task_id}` |", text, f"Route record missing task {task_id}")
        self.assertIn("X and Instagram", text)
        self.assertIn("ADR-0062", text)
        self.assertIn("063", text)
        self.assertIn("064", text)
        self.assertIn("049", text)
        self.assertIn("059", text)

    def test_a3_test_and_release_share_native_build_tooling_with_fixture_only_in_debug(self) -> None:
        """@task-020a @entry-platform-apple-ios-20261224-02 @entry-platform-apple-macos-20261224-02 A3: test and Release configurations share the same Xcode build script while only Debug holds fixture declarations."""
        project_spec = yaml.safe_load((REPO_ROOT / "project.yml").read_text(encoding="utf-8"))
        for ext_target in ("UnpolarIOSSafariExtension", "UnpolarMacOSSafariExtension"):
            target = project_spec["targets"][ext_target]
            scripts = target.get("postBuildScripts", [])
            self.assertTrue(
                any(s.get("path") == "platform/web-extension/copy-extension-resources.sh" for s in scripts),
                f"{ext_target} missing shared copy-extension-resources.sh script",
            )
            configs = target["settings"]["configs"]
            self.assertIs(configs["Debug"]["UNPOLAR_SAFARI_FIXTURE_ROUTE"], True)
            self.assertIs(configs["Release"]["UNPOLAR_SAFARI_FIXTURE_ROUTE"], False)
            self.assertIn(
                "build/web-extension-fixture/manifest.json",
                configs["Debug"]["UNPOLAR_WEB_EXT_MANIFEST_INPUT"],
            )
            self.assertIn(
                "platform/web-extension/dist/manifest.json",
                configs["Release"]["UNPOLAR_WEB_EXT_MANIFEST_INPUT"],
            )
            self.assertIn("fixture-canary.js", configs["Debug"]["UNPOLAR_WEB_EXT_FIXTURE_OUTPUT"])
            self.assertNotIn("fixture-canary.js", configs["Release"]["UNPOLAR_WEB_EXT_FIXTURE_OUTPUT"])

        # Shipped targets must never include the UITests SafariFixtureHost source directory.
        for shipped in (
            "UnpolarIOS",
            "UnpolarIOSSafariExtension",
            "UnpolarMacOS",
            "UnpolarMacOSSafariExtension",
            "UnpolarMacOSInferenceXPC",
        ):
            src_paths = [
                (s["path"] if isinstance(s, dict) else s) for s in project_spec["targets"][shipped].get("sources", [])
            ]
            self.assertNotIn("platform/apple/shared/UITests", src_paths)


if __name__ == "__main__":
    unittest.main()
