"""Native architecture and gate tests for task 045a: Bundle X and Instagram (A1-A4, @task-045a)."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

from tools.repo.licenses import check_licenses, render_acknowledgements
from tools.repo.pins import SITES_INSTALLED_REL, SITES_PKG_NAME, check_pins
from tools.repo.policy import run_policy_gate
from tools.repo.release_scope import (
    FORBIDDEN_LOCAL_SITES_PREFIX,
    PROD_MANIFEST_REL,
    PROD_SITE_CATALOG_REL,
    ReleaseValidationMode,
    check_release_scope,
)
from tools.repo.sites_gen import (
    audit_manifest_against_catalog,
    check_generated_sites,
    check_no_handwritten_site_hosts,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _git
from tools.repo.tests.test_p02_component_layout import _init_p02_fixture_repo
from tools.repo.traceability import check_traceability
from tools.repo.web_extension import FixtureRouteMode, audit_built_extension_dir, build_and_check_web_extension


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


class Task045aBundleXAndInstagramTests(unittest.TestCase):
    """@task-045a @REQ-SITE-CHOICE architecture checks (A1-A4), PIN-01, GEN-01, TRACE-01, LIC-01, and seeded deviations."""

    def test_a1_regenerated_manifest_forbids_all_urls_optional_hosts_and_undeclared_hosts_plus_deviation(self) -> None:
        """@task-045a @task-082a @REQ-SITE-CHOICE @REQ-IMPORTED-SITES @entry-shared-contracts-20261229-02 @entry-platform-web-extension-20261229-03 @entry-perf-20261229-01 @entry-perf-20261230-03 A1: regenerated manifest holds no <all_urls>, exact optional_host_permissions, and no host outside catalog."""
        manifest = json.loads((REPO_ROOT / PROD_MANIFEST_REL).read_text(encoding="utf-8"))
        catalog = json.loads((REPO_ROOT / PROD_SITE_CATALOG_REL).read_text(encoding="utf-8"))

        self.assertEqual(audit_manifest_against_catalog(manifest, catalog), [])
        self.assertEqual(manifest.get("optional_host_permissions"), ["https://*/*"])
        self.assertNotIn("<all_urls>", json.dumps(manifest))

        catalog_patterns = {m["pattern"] for site in catalog["sites"] for m in site["matches"]}
        self.assertEqual(set(manifest["host_permissions"]), catalog_patterns)
        self.assertEqual([site["siteId"] for site in catalog["sites"]], ["x", "instagram"])

        # Verify canonical domain aliasing for X (twitter.com -> x.com) and Instagram patterns.
        x_entry = next(s for s in catalog["sites"] if s["siteId"] == "x")
        x_by_pat = {m["pattern"]: m for m in x_entry["matches"]}
        self.assertEqual(x_by_pat["https://twitter.com/*"]["registrableDomain"], "twitter.com")
        self.assertEqual(x_by_pat["https://twitter.com/*"]["canonicalDomain"], "x.com")
        self.assertEqual(x_by_pat["https://mobile.x.com/*"]["canonicalDomain"], "x.com")

        # Verify PERF-04 builds content-x.js and content-instagram.js within per-site caps.
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dist_dir = tmp_path / "dist"
            rep_dir = tmp_path / "report"
            built = build_and_check_web_extension(REPO_ROOT, out_dir=dist_dir, report_dir=rep_dir)
            self.assertTrue(built.ok, built.errors)
            self.assertTrue((dist_dir / "content-x.js").is_file())
            self.assertTrue((dist_dir / "content-instagram.js").is_file())

            report = json.loads((rep_dir / "size-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["site_catalog_state"], "configured")
            self.assertEqual(report["catalog_sites"], ["x", "instagram"])
            self.assertIn("content-x.js", report["entries"])
            self.assertIn("content-instagram.js", report["entries"])

            # Seeded deviation #5a: adding a host to manifest.json by hand fails SITE-01.
            extra_host_dir = tmp_path / "seeded-extra-host"
            shutil.copytree(dist_dir, extra_host_dir)
            bad_man = json.loads((extra_host_dir / "manifest.json").read_text(encoding="utf-8"))
            bad_man["host_permissions"].append("https://unapproved.example.com/*")
            _write_json(extra_host_dir / "manifest.json", bad_man)
            extra_errs = audit_built_extension_dir(
                extra_host_dir, label="seeded-extra-host", mode=FixtureRouteMode.RELEASE, catalog_doc=catalog
            )
            self.assertTrue(
                any("SITE-01" in err and "unapproved.example.com" in err for err in extra_errs),
                extra_errs,
            )

            # Seeded deviation #5b: deviating optional_host_permissions from ADR-0098 exact ['https://*/*'] fails SITE-01.
            opt_host_dir = tmp_path / "seeded-opt-host"
            shutil.copytree(dist_dir, opt_host_dir)
            bad_opt = json.loads((opt_host_dir / "manifest.json").read_text(encoding="utf-8"))
            bad_opt["optional_host_permissions"] = ["http://*/*"]
            _write_json(opt_host_dir / "manifest.json", bad_opt)
            opt_errs = audit_built_extension_dir(
                opt_host_dir, label="seeded-opt-host", mode=FixtureRouteMode.RELEASE, catalog_doc=catalog
            )
            self.assertTrue(
                any("SITE-01" in err and "optional_host_permissions" in err for err in opt_errs),
                opt_errs,
            )

    def test_a2_missing_plugin_in_pinned_sites_package_fails_site_01_plus_deviation(self) -> None:
        """@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 A2: a sites entry naming a missing plugin in pinned @unpolar/sites fails SITE-01 naming the entry; omitting the check lets it pass."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            reg_path = tmp_path / "modules.missing-site.yaml"
            reg = yaml.safe_load((REPO_ROOT / "modules.yaml").read_text(encoding="utf-8"))
            for mod in reg["modules"]:
                if mod["id"] == "content-filtering":
                    mod["sites"] = [
                        {"id": "x", "release": "R1"},
                        {"id": "instagram", "release": "R1"},
                        {"id": "missing-plugin", "release": "R1"},
                    ]
            reg_path.write_text(yaml.safe_dump(reg, sort_keys=False), encoding="utf-8")

            res = check_generated_sites(REPO_ROOT, registry_path=reg_path, scan_sources=False)
            self.assertFalse(res.ok)
            self.assertTrue(
                any("SITE-01" in err and "missing-plugin" in err for err in res.errors),
                res.errors,
            )

            # Seeded deviation #6: if pinned @unpolar/sites drops a declared R1 plugin (e.g. instagram),
            # release scope alone still passes while SITE-01 must catch the missing plugin.json.
            reduced_pkg = tmp_path / "sites-missing-instagram"
            shutil.copytree(REPO_ROOT / SITES_INSTALLED_REL, reduced_pkg)
            shutil.rmtree(reduced_pkg / "plugins" / "instagram")
            missing_ig_res = check_generated_sites(REPO_ROOT, sites_package_dir=reduced_pkg, scan_sources=False)
            self.assertFalse(missing_ig_res.ok)
            self.assertTrue(
                any("SITE-01" in err and "instagram" in err for err in missing_ig_res.errors),
                missing_ig_res.errors,
            )
            rel_errs, _ = check_release_scope(REPO_ROOT, mode=ReleaseValidationMode.FOUNDATION)
            self.assertEqual(rel_errs, [], "Release scope alone does not inspect @unpolar/sites plugins; SITE-01 must.")

    def test_a3_gen_01_matches_pinned_v1_1_0_trace_01_and_acknowledgements_with_zero_local_sites_dir(self) -> None:
        """@task-045a @REQ-SITE-CHOICE @entry-shared-contracts-20261229-02 @entry-platform-apple-20261229-03 @entry-platform-apple-20261230-02 A3: GEN-01 matches committed files from pinned @unpolar/sites v1.2.0 alone, zero local sites dir, offline TRACE-01 reads release.json req_tags, and Acknowledgements records unpolar-sites v1.2.0."""
        self.assertFalse((REPO_ROOT / FORBIDDEN_LOCAL_SITES_PREFIX).exists())

        pin_res = check_pins(REPO_ROOT)
        self.assertTrue(pin_res.ok, pin_res.errors)
        assert pin_res.sites_pin is not None
        self.assertEqual(pin_res.sites_pin.tag, "v2.1.0")
        self.assertNotIn("entire://", pin_res.sites_pin.tarball_url)

        gen_res = check_generated_sites(REPO_ROOT)
        self.assertTrue(gen_res.ok, gen_res.errors)
        assert gen_res.bundle is not None
        self.assertEqual(gen_res.bundle.site_ids, ("x", "instagram"))
        self.assertEqual(check_no_handwritten_site_hosts(REPO_ROOT), [])

        # Confirm both plugin.json files exist inside pinned node_modules/@unpolar/sites/plugins/.
        for sid in ("x", "instagram"):
            self.assertTrue((REPO_ROOT / SITES_INSTALLED_REL / "plugins" / sid / "plugin.json").is_file())

        # Offline TRACE-01 reads release.json req_tags without network or entire:// auth.
        release_json = json.loads((REPO_ROOT / SITES_INSTALLED_REL / "release.json").read_text(encoding="utf-8"))
        self.assertIn("REQ-SITE-CHOICE", release_json.get("req_tags", []))
        trace_res = check_traceability(REPO_ROOT)
        self.assertEqual(trace_res.errors, (), trace_res.errors)
        self.assertIn("REQ-SITE-CHOICE", trace_res.covered_reqs)

        # LIC-01 & GEN-01 Acknowledgements record unpolar-sites v2.1.0 Apache-2.0 notice.
        lic_errs, _ = check_licenses(REPO_ROOT)
        self.assertEqual(lic_errs, [])
        rendered_ack, ack_errs, _ = render_acknowledgements(REPO_ROOT)
        self.assertEqual(ack_errs, [])
        assert rendered_ack is not None
        self.assertIn("### unpolar-sites", rendered_ack)
        self.assertIn("tag `v2.1.0`", rendered_ack)
        self.assertIn("Apache-2.0", rendered_ack)

    def test_a4_policy_gate_marks_sites_pin_and_modules_sites_protected(self) -> None:
        """@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 A4: policy-gate marks package.json, pnpm-lock.yaml, and modules.yaml content-filtering.sites protected (POL-01)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_p02_fixture_repo(Path(tmp))
            base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            _git(repo, "checkout", "-B", "protected-045a", base_sha)
            pkg = json.loads((repo / "package.json").read_text(encoding="utf-8"))
            pkg["dependencies"][SITES_PKG_NAME] = (
                "https://github.com/bajor/unpolar-sites/releases/download/v1.3.0/unpolar-sites-v1.3.0.tgz"
            )
            _write_json(repo / "package.json", pkg)
            (repo / "pnpm-lock.yaml").write_text(
                (repo / "pnpm-lock.yaml").read_text(encoding="utf-8") + "# 045a pin bump\n",
                encoding="utf-8",
            )
            reg = yaml.safe_load((repo / "modules.yaml").read_text(encoding="utf-8"))
            for mod in reg["modules"]:
                if mod["id"] == "content-filtering":
                    mod["sites"] = [{"id": "x", "release": "R1"}]
            (repo / "modules.yaml").write_text(yaml.safe_dump(reg, sort_keys=False), encoding="utf-8")
            _git(repo, "add", "package.json", "pnpm-lock.yaml", "modules.yaml")
            _git(repo, "commit", "-m", "test: protected 045a pin and sites change")

            code, errs, rendered = run_policy_gate(repo, base=base_sha, head="HEAD")
            self.assertEqual(code, 0, errs)
            self.assertEqual(errs, [])
            self.assertIn("needs_maintainer_approval=true", rendered)
            self.assertIn("protected=package.json", rendered)
            self.assertIn("protected=pnpm-lock.yaml", rendered)
            self.assertIn("protected_field=modules.yaml:modules.content-filtering.sites", rendered)


if __name__ == "__main__":
    unittest.main()
