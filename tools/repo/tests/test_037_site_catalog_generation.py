"""Native behavioral and architecture tests for task 037 (B1-B5, A1-A3, @task-037)."""

from __future__ import annotations

import functools
import hashlib
import http.server
import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any

import yaml

from tools.repo.licenses import check_licenses
from tools.repo.pins import SITES_PKG_NAME, check_pins, verify_remote_sites_release
from tools.repo.policy import run_policy_gate
from tools.repo.psl import BUNDLED_PSL_REL, BUNDLED_PSL_SHA256, load_bundled_psl
from tools.repo.release_scope import (
    PROD_MANIFEST_REL,
    PROD_SITE_CATALOG_REL,
    ReleaseValidationMode,
    audit_release_candidate_for_fixture_leaks,
    check_release_scope,
)
from tools.repo.sites_gen import (
    audit_manifest_against_catalog,
    build_sites_bundle,
    check_generated_sites,
    check_no_handwritten_site_hosts,
    write_generated_sites,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.tests.test_p02_component_layout import _init_p02_fixture_repo
from tools.repo.web_extension import FIXTURE_HOST_PERMISSION

TEST_PSL_REL = Path("shared/contracts/sites/test_psl.txt")
SAMPLE_FIXTURE_PLUGIN: dict[str, Any] = {
    "schema": 1,
    "siteId": "fixture-social",
    "name": "Fixture Social",
    "matches": [
        "https://example.com/*",
        "https://www.example.com/*",
        "https://alias.example.org/*",
        "https://news.bbc.co.uk/*",
        "https://alice.github.io/*",
    ],
    "canonicalDomainAliases": {"example.org": "example.com"},
    "reads": ["post text", "post captions"],
}


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _seed_fixture_sites_package(
    pkg_dir: Path,
    plugins: dict[str, dict[str, Any]],
    *,
    tag: str = "v1.0.0",
    commit_sha: str = "a" * 40,
) -> None:
    pkg_dir.mkdir(parents=True, exist_ok=True)
    _write_json(pkg_dir / "package.json", {"name": SITES_PKG_NAME, "version": tag.lstrip("v")})
    (pkg_dir / "packages/contract").mkdir(parents=True, exist_ok=True)
    (pkg_dir / "packages/contract/VERSION").write_text("1\n", encoding="utf-8")
    plugin_records: list[dict[str, str]] = []
    for dirname, manifest in plugins.items():
        manifest_file = pkg_dir / "plugins" / dirname / "plugin.json"
        _write_json(manifest_file, manifest)
        plugin_records.append(
            {
                "id": str(manifest.get("siteId", dirname)),
                "plugin_json_sha256": hashlib.sha256(manifest_file.read_bytes()).hexdigest(),
            }
        )
    _write_json(
        pkg_dir / "release.json",
        {
            "schema_version": 1,
            "tag": tag,
            "commit_sha": commit_sha,
            "contract_version": 1,
            "plugins": plugin_records,
            "req_tags": ["REQ-SITE-CHOICE"],
        },
    )


def _write_registry_with_sites(dst: Path, sites: list[dict[str, str]]) -> None:
    reg = yaml.safe_load((REPO_ROOT / "modules.yaml").read_text(encoding="utf-8"))
    for mod in reg["modules"]:
        if mod["id"] == "content-filtering":
            mod["sites"] = sites
    dst.write_text(yaml.safe_dump(reg, sort_keys=False), encoding="utf-8")


def _run_make_check_fast(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["make", "--no-print-directory", "check-fast"],
        cwd=repo,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )


def _parse_test_psl_cases(psl_test_text: str) -> list[tuple[str | None, str | None]]:
    cases: list[tuple[str | None, str | None]] = []
    for raw in psl_test_text.splitlines():
        line = raw.strip()
        if not line or line.startswith("//") or not line.startswith("checkPublicSuffix("):
            continue
        inner = line[len("checkPublicSuffix(") : line.rfind(")")]
        left_raw, right_raw = [part.strip() for part in inner.split(",", 1)]
        left = None if left_raw == "null" else left_raw.strip("'")
        right = None if right_raw == "null" else right_raw.strip("'")
        cases.append((left, right))
    return cases


class Task037SiteCatalogGenerationTests(unittest.TestCase):
    """@task-037 @REQ-SITE-CHOICE behavioral (B1-B5), architecture (A1-A3), PSL, and PIN-01 tests."""

    def test_b1_live_empty_sites_generate_empty_catalog_and_hostless_manifest(self) -> None:
        """@task-037 @REQ-SITE-CHOICE @entry-shared-contracts-20261227-02 @entry-platform-apple-20261227-02 B1: live sites entries yield empty catalog before 045a and manifest holds no host outside them; PSL and @unpolar/sites licenses are approved."""
        pin_res = check_pins(REPO_ROOT)
        self.assertTrue(pin_res.ok, pin_res.errors)
        assert pin_res.sites_pin is not None
        self.assertEqual(pin_res.sites_pin.tag, "v2.1.0")

        gen_res = check_generated_sites(REPO_ROOT)
        self.assertTrue(gen_res.ok, gen_res.errors)
        assert gen_res.bundle is not None
        self.assertEqual(gen_res.bundle.site_ids, ("x", "instagram"))

        live_manifest = json.loads((REPO_ROOT / PROD_MANIFEST_REL).read_text(encoding="utf-8"))
        self.assertEqual(live_manifest["manifest_version"], 3)
        self.assertEqual(live_manifest["permissions"], ["nativeMessaging", "scripting", "storage", "tabs"])
        self.assertEqual(live_manifest["background"], {"scripts": ["background.js"], "persistent": False})
        self.assertEqual(live_manifest.get("optional_host_permissions"), ["https://*/*"])
        self.assertNotIn("<all_urls>", json.dumps(live_manifest))

        # Verify empty sites registry still generates empty catalog and hostless manifest.
        with tempfile.TemporaryDirectory() as empty_tmp:
            empty_path = Path(empty_tmp)
            empty_pkg = empty_path / "empty-pkg"
            _seed_fixture_sites_package(empty_pkg, {})
            empty_reg = empty_path / "modules.empty.yaml"
            _write_registry_with_sites(empty_reg, [])
            empty_built = build_sites_bundle(REPO_ROOT, registry_path=empty_reg, sites_package_dir=empty_pkg)
            self.assertTrue(empty_built.ok, empty_built.errors)
            assert empty_built.bundle is not None
            self.assertEqual(empty_built.bundle.catalog_doc, {"schema": 1, "sites": []})
            self.assertNotIn("host_permissions", empty_built.bundle.manifest_doc)
            self.assertNotIn("content_scripts", empty_built.bundle.manifest_doc)

        # Verify bundled PSL snapshot digest, official test_psl.txt suite (FILTER-02), and LIC-01 / Acknowledgements.
        psl_bytes = (REPO_ROOT / BUNDLED_PSL_REL).read_bytes()
        self.assertEqual(hashlib.sha256(psl_bytes).hexdigest(), BUNDLED_PSL_SHA256)
        psl, psl_errs = load_bundled_psl(REPO_ROOT)
        self.assertEqual(psl_errs, [])
        assert psl is not None
        cases = _parse_test_psl_cases((REPO_ROOT / TEST_PSL_REL).read_text(encoding="utf-8"))
        self.assertGreater(len(cases), 50)
        for host, expected in cases:
            self.assertEqual(psl.registrable_domain(host or ""), expected, f"PSL mismatch for {host!r}")

        lic_errs, _ = check_licenses(REPO_ROOT)
        self.assertEqual(lic_errs, [])
        ack_text = (REPO_ROOT / "platform/apple/shared/legal/ACKNOWLEDGEMENTS.md").read_text(encoding="utf-8")
        self.assertIn("### public-suffix-list", ack_text)
        self.assertIn("### unpolar-sites", ack_text)
        self.assertTrue((REPO_ROOT / "platform/apple/shared/legal/MPL-2.0.txt").is_file())

    def test_b2_fixture_plugin_generates_fixture_catalog_leaving_release_catalog_unchanged(self) -> None:
        """@task-037 @REQ-SITE-CHOICE B2: fixture plugin.json generates fixture catalog with PSL registrableDomain and canonicalDomainAliases while release catalog stays unchanged."""
        before_release_catalog = (REPO_ROOT / PROD_SITE_CATALOG_REL).read_bytes()
        before_release_manifest = (REPO_ROOT / PROD_MANIFEST_REL).read_bytes()

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pkg_dir = tmp_path / "sites-pkg"
            _seed_fixture_sites_package(pkg_dir, {"fixture-social": SAMPLE_FIXTURE_PLUGIN})
            reg_path = tmp_path / "modules.fixture.yaml"
            _write_registry_with_sites(reg_path, [{"id": "fixture-social", "release": "R1"}])
            fix_cat = tmp_path / "out/catalog.json"
            fix_man = tmp_path / "out/manifest.json"
            fix_man.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / PROD_MANIFEST_REL, fix_man)

            res = write_generated_sites(
                REPO_ROOT,
                registry_path=reg_path,
                sites_package_dir=pkg_dir,
                catalog_output=fix_cat,
                manifest_output=fix_man,
            )
            self.assertTrue(res.ok, res.errors)

            cat_doc = json.loads(fix_cat.read_text(encoding="utf-8"))
            self.assertEqual(cat_doc["schema"], 1)
            self.assertEqual(len(cat_doc["sites"]), 1)
            entry = cat_doc["sites"][0]
            self.assertEqual(entry["siteId"], "fixture-social")
            self.assertEqual(entry["name"], "Fixture Social")
            self.assertEqual(entry["reads"], ["post text", "post captions"])
            by_pattern = {m["pattern"]: m for m in entry["matches"]}
            self.assertEqual(by_pattern["https://www.example.com/*"]["registrableDomain"], "example.com")
            self.assertEqual(by_pattern["https://alias.example.org/*"]["registrableDomain"], "example.org")
            self.assertEqual(by_pattern["https://alias.example.org/*"]["canonicalDomain"], "example.com")
            self.assertEqual(by_pattern["https://news.bbc.co.uk/*"]["registrableDomain"], "bbc.co.uk")
            self.assertEqual(by_pattern["https://alice.github.io/*"]["registrableDomain"], "alice.github.io")

            chk = check_generated_sites(
                REPO_ROOT,
                registry_path=reg_path,
                sites_package_dir=pkg_dir,
                catalog_output=fix_cat,
                manifest_output=fix_man,
                scan_sources=False,
            )
            self.assertTrue(chk.ok, chk.errors)

        self.assertEqual((REPO_ROOT / PROD_SITE_CATALOG_REL).read_bytes(), before_release_catalog)
        self.assertEqual((REPO_ROOT / PROD_MANIFEST_REL).read_bytes(), before_release_manifest)

    def test_b3_seeded_violations_fail_naming_file_and_rule_plus_stale_comparison_deviation(self) -> None:
        """@task-037 @REQ-SITE-CHOICE B3: <all_urls>, undeclared host, orphan plugin dir, duplicate ID, entire:// or untagged pin, and stale output each fail make check-fast naming file and rule (SITE-01, PIN-01, GEN-01)."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            repo = _init_p02_fixture_repo(tmp_path)

            # 1. Seed <all_urls> in manifest.json -> fails SITE-01 naming manifest.json.
            man_path = repo / PROD_MANIFEST_REL
            orig_man = man_path.read_text(encoding="utf-8")
            bad_man = json.loads(orig_man)
            bad_man["host_permissions"] = ["<all_urls>"]
            _write_json(man_path, bad_man)
            proc = _run_make_check_fast(repo)
            out = f"{proc.stdout}\n{proc.stderr}"
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("SITE-01", out)
            self.assertIn(PROD_MANIFEST_REL, out)

            # 2. Seed undeclared host in manifest.json -> fails SITE-01 naming manifest.json.
            bad_man["host_permissions"] = ["https://undeclared.example.com/*"]
            _write_json(man_path, bad_man)
            res_undecl = check_generated_sites(repo)
            self.assertFalse(res_undecl.ok)
            self.assertTrue(
                any(
                    "SITE-01" in e and PROD_MANIFEST_REL in e and "undeclared.example.com" in e
                    for e in res_undecl.errors
                ),
                res_undecl.errors,
            )
            man_path.write_text(orig_man, encoding="utf-8")

            # 3. Seed orphan plugin directory in @unpolar/sites -> fails SITE-01 naming orphan dir.
            orphan_pkg = tmp_path / "orphan-sites-pkg"
            _seed_fixture_sites_package(orphan_pkg, {"orphan-site": {**SAMPLE_FIXTURE_PLUGIN, "siteId": "orphan-site"}})
            res_orphan = check_generated_sites(repo, sites_package_dir=orphan_pkg, scan_sources=False)
            self.assertFalse(res_orphan.ok)
            self.assertTrue(
                any("SITE-01" in e and "plugins/orphan-site" in e for e in res_orphan.errors),
                res_orphan.errors,
            )

            # 4. Seed duplicate siteId across two plugin dirs -> fails SITE-01 naming plugin.json.
            dup_pkg = tmp_path / "dup-sites-pkg"
            _seed_fixture_sites_package(
                dup_pkg,
                {
                    "first-site": {**SAMPLE_FIXTURE_PLUGIN, "siteId": "dup-id"},
                    "second-site": {**SAMPLE_FIXTURE_PLUGIN, "siteId": "dup-id"},
                },
            )
            res_dup = check_generated_sites(repo, sites_package_dir=dup_pkg, scan_sources=False)
            self.assertFalse(res_dup.ok)
            self.assertTrue(
                any("SITE-01" in e and "dup-id" in e and "plugin.json" in e for e in res_dup.errors),
                res_dup.errors,
            )

            # 5. Seed entire://, untagged branch, and file: @unpolar/sites pins -> each fails PIN-01 naming package.json.
            pkg_path = repo / "package.json"
            orig_pkg = pkg_path.read_text(encoding="utf-8")
            for bad_spec in (
                "entire://et/unpolar/unpolar-sites#v1.0.0",
                "https://github.com/bajor/unpolar-sites/archive/refs/heads/main.tar.gz",
                "file:../unpolar-sites",
            ):
                mutated = json.loads(orig_pkg)
                mutated["dependencies"][SITES_PKG_NAME] = bad_spec
                _write_json(pkg_path, mutated)
                pin_res = check_pins(repo)
                self.assertFalse(pin_res.ok, f"Expected PIN-01 failure for {bad_spec}")
                self.assertTrue(
                    any("PIN-01" in e and "package.json" in e for e in pin_res.errors),
                    pin_res.errors,
                )
            pkg_path.write_text(orig_pkg, encoding="utf-8")

            # Also verify SHA256SUMS mismatch and non-main git tag fail PIN-01.
            bad_sums = tmp_path / "SHA256SUMS"
            bad_sums.write_text(f"{'0' * 64}  unpolar-sites-v1.0.0.tgz\n", encoding="utf-8")
            bad_rel = tmp_path / "release.json"
            _write_json(
                bad_rel,
                {
                    "schema_version": 1,
                    "tag": "v1.0.0",
                    "commit_sha": "45cbc5d7eb556f43cc59ef44a7bd3834319fc88e",
                    "tarball": "unpolar-sites-v1.0.0.tgz",
                    "tarball_sha256": "1" * 64,
                    "tarball_sri_sha512": "sha512-" + "A" * 86 + "==",
                },
            )
            hash_res = check_pins(repo, release_json_path=bad_rel, sha256sums_path=bad_sums)
            self.assertFalse(hash_res.ok)
            self.assertTrue(any("PIN-01" in e for e in hash_res.errors), hash_res.errors)

            # Non-main tag in a local unpolar-sites git fixture fails PIN-01, while a valid main tag + matching
            # SHA256SUMS/release.json passes verify_remote_sites_release and a missing tag fails PIN-01.
            sites_git = tmp_path / "fake-unpolar-sites"
            sites_git.mkdir()
            _git(sites_git, "init", "-b", "main")
            _git(sites_git, "config", "user.name", "Fixture")
            _git(sites_git, "config", "user.email", "fixture@unpolar.invalid")
            (sites_git / "README.md").write_text("main\n", encoding="utf-8")
            _git(sites_git, "add", ".")
            _git(sites_git, "commit", "-m", "main")
            main_sha = _git(sites_git, "rev-parse", "HEAD").stdout.strip()
            live_pin = check_pins(repo)
            assert live_pin.sites_pin is not None
            live_tag = live_pin.sites_pin.tag
            _git(sites_git, "tag", "v2.0.0")
            _git(sites_git, "checkout", "-b", "side-branch")
            (sites_git / "README.md").write_text("side\n", encoding="utf-8")
            _git(sites_git, "add", ".")
            _git(sites_git, "commit", "-m", "side")
            _git(sites_git, "tag", live_tag)
            _git(sites_git, "checkout", "main")
            tag_res = check_pins(repo, sites_repo=sites_git)
            self.assertFalse(tag_res.ok)
            self.assertTrue(any("PIN-01" in e and "ancestor" in e for e in tag_res.errors), tag_res.errors)

            # Deterministic local HTTP + local git remote verification for verify_remote_sites_release (PIN-01):
            # valid main tag passes; genuinely missing git tag (with matching release.json/SHA256SUMS),
            # non-main tag, and SHA256SUMS mismatch each fail PIN-01.
            http_dir = tmp_path / "release-http"
            http_dir.mkdir()
            good_sri = "sha512-" + "B" * 86 + "=="

            def _seed_release_dir(target_dir: Path, *, tag_name: str, sha: str, tamper_sums: bool = False) -> None:
                target_dir.mkdir(parents=True, exist_ok=True)
                rel_bytes = json.dumps(
                    {
                        "schema_version": 1,
                        "tag": tag_name,
                        "commit_sha": sha,
                        "tarball": f"unpolar-sites-{tag_name}.tgz",
                        "tarball_sha256": "a" * 64,
                        "tarball_sri_sha512": good_sri,
                    }
                ).encode("utf-8")
                (target_dir / "release.json").write_bytes(rel_bytes)
                rel_sha = "0" * 64 if tamper_sums else hashlib.sha256(rel_bytes).hexdigest()
                (target_dir / "SHA256SUMS").write_text(
                    f"{'a' * 64}  unpolar-sites-{tag_name}.tgz\n{rel_sha}  release.json\n",
                    encoding="utf-8",
                )

            side_sha = _git(sites_git, "rev-parse", f"refs/tags/{live_tag}^{{commit}}").stdout.strip()
            _seed_release_dir(http_dir / "v2.0.0", tag_name="v2.0.0", sha=main_sha)
            _seed_release_dir(http_dir / "v1.9.0", tag_name="v1.9.0", sha=main_sha)
            _seed_release_dir(http_dir / live_tag, tag_name=live_tag, sha=side_sha)
            _seed_release_dir(http_dir / "bad-sums", tag_name="v2.0.0", sha=main_sha, tamper_sums=True)

            class _QuietHandler(http.server.SimpleHTTPRequestHandler):
                def log_message(self, fmt: str, *args: object) -> None:
                    _ = (fmt, args)

            handler = functools.partial(_QuietHandler, directory=str(http_dir))
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base_url = f"http://127.0.0.1:{server.server_port}"
                self.assertEqual(
                    verify_remote_sites_release(
                        tag="v2.0.0",
                        expected_commit=main_sha,
                        expected_sri=good_sri,
                        release_base_url=f"{base_url}/v2.0.0",
                        git_remote_url=str(sites_git),
                    ),
                    [],
                )
                missing_tag_errs = verify_remote_sites_release(
                    tag="v1.9.0",
                    expected_commit=main_sha,
                    expected_sri=good_sri,
                    release_base_url=f"{base_url}/v1.9.0",
                    git_remote_url=str(sites_git),
                )
                self.assertTrue(any("does not exist" in e for e in missing_tag_errs), missing_tag_errs)

                non_main_errs = verify_remote_sites_release(
                    tag=live_tag,
                    expected_commit=side_sha,
                    expected_sri=good_sri,
                    release_base_url=f"{base_url}/{live_tag}",
                    git_remote_url=str(sites_git),
                )
                self.assertTrue(any("ancestor" in e for e in non_main_errs), non_main_errs)

                bad_sums_errs = verify_remote_sites_release(
                    tag="v2.0.0",
                    expected_commit=main_sha,
                    expected_sri=good_sri,
                    release_base_url=f"{base_url}/bad-sums",
                    git_remote_url=str(sites_git),
                )
                self.assertTrue(any("SHA256SUMS" in e for e in bad_sums_errs), bad_sums_errs)
            finally:
                server.shutdown()
                server.server_close()

            # 6. Seed semantic drift in catalog.json -> fails GEN-01 naming catalog.json;
            #    seeded deviation #2: build_sites_bundle alone (without stale comparison) misses the committed drift.
            cat_path = repo / PROD_SITE_CATALOG_REL
            orig_cat = cat_path.read_text(encoding="utf-8")
            _write_json(
                cat_path,
                {
                    "schema": 1,
                    "sites": [
                        {
                            "siteId": "stale-site",
                            "name": "Stale",
                            "matches": [
                                {
                                    "pattern": "https://example.com/*",
                                    "registrableDomain": "example.com",
                                    "canonicalDomain": "example.com",
                                }
                            ],
                            "reads": ["post text"],
                        }
                    ],
                },
            )
            stale_res = check_generated_sites(repo)
            self.assertFalse(stale_res.ok)
            self.assertTrue(
                any("GEN-01" in e and PROD_SITE_CATALOG_REL in e for e in stale_res.errors),
                stale_res.errors,
            )
            without_stale_compare = build_sites_bundle(repo)
            self.assertTrue(without_stale_compare.ok, "build_sites_bundle without stale diff misses committed drift")
            cat_path.write_text(orig_cat, encoding="utf-8")

            # 7. Future-release declared site directories are not misreported as orphans, while unsupported
            #    manifest keys (optional_permissions, web_accessible_resources, optional_host_permissions) and
            #    tampered MV3 core fields each fail SITE-01 in both write and --check modes.
            custom_man = tmp_path / "custom-manifest.json"
            custom_man.write_text(orig_man, encoding="utf-8")
            custom_cat = tmp_path / "custom-catalog.json"
            r2_reg = tmp_path / "modules.r2.yaml"
            _write_registry_with_sites(r2_reg, [{"id": "future-r2", "release": "R2"}])
            r2_pkg = tmp_path / "r2-sites-pkg"
            _seed_fixture_sites_package(r2_pkg, {"future-r2": {**SAMPLE_FIXTURE_PLUGIN, "siteId": "future-r2"}})
            r2_ok = write_generated_sites(
                repo,
                registry_path=r2_reg,
                sites_package_dir=r2_pkg,
                catalog_output=custom_cat,
                manifest_output=custom_man,
            )
            self.assertTrue(r2_ok.ok, r2_ok.errors)

            for field_name, bad_val, expected_token in (
                ("optional_host_permissions", ["https://example.com/*"], "optional_host_permissions"),
                ("optional_permissions", ["https://evil.example/*"], "optional_permissions"),
                (
                    "web_accessible_resources",
                    [{"resources": ["*"], "matches": ["https://evil.example/*"]}],
                    "web_accessible_resources",
                ),
                ("manifest_version", 2, "manifest_version"),
                ("permissions", ["nativeMessaging", "storage", "tabs", "cookies"], "permissions"),
                ("background", {"scripts": ["background.js"], "persistent": True}, "background"),
            ):
                bad_man_path = tmp_path / f"bad-{field_name}.json"
                bad_doc = json.loads(orig_man)
                bad_doc[field_name] = bad_val
                _write_json(bad_man_path, bad_doc)
                write_res = write_generated_sites(repo, catalog_output=custom_cat, manifest_output=bad_man_path)
                self.assertFalse(write_res.ok, f"write_generated_sites unexpectedly accepted {field_name}")
                self.assertTrue(
                    any("SITE-01" in e and expected_token in e for e in write_res.errors),
                    write_res.errors,
                )
                chk_res = check_generated_sites(
                    repo, catalog_output=custom_cat, manifest_output=bad_man_path, scan_sources=False
                )
                self.assertFalse(chk_res.ok, f"check_generated_sites unexpectedly accepted {field_name}")
                self.assertTrue(
                    any("SITE-01" in e and expected_token in e for e in chk_res.errors),
                    chk_res.errors,
                )

    def test_b4_generated_catalog_entry_declares_scope_only_with_no_activation_state(self) -> None:
        """@task-037 @REQ-SITE-CHOICE B4: regenerated catalog entry carries scope only and zero activation state or default."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pkg_dir = tmp_path / "sites-pkg"
            _seed_fixture_sites_package(pkg_dir, {"fixture-social": SAMPLE_FIXTURE_PLUGIN})
            reg_path = tmp_path / "modules.fixture.yaml"
            _write_registry_with_sites(reg_path, [{"id": "fixture-social", "release": "R1"}])

            built = build_sites_bundle(REPO_ROOT, registry_path=reg_path, sites_package_dir=pkg_dir)
            self.assertTrue(built.ok, built.errors)
            assert built.bundle is not None
            entry = built.bundle.catalog_doc["sites"][0]
            self.assertEqual(set(entry.keys()), {"siteId", "name", "matches", "reads"})

            # Injecting an activation/default field into catalog.json fails SITE-01.
            cat_file = tmp_path / "catalog.json"
            mutated_doc = json.loads(built.bundle.catalog_json)
            mutated_doc["sites"][0]["enabled"] = True
            _write_json(cat_file, mutated_doc)
            man_file = tmp_path / "manifest.json"
            man_file.write_text(built.bundle.manifest_json, encoding="utf-8")
            bad = check_generated_sites(
                REPO_ROOT,
                registry_path=reg_path,
                sites_package_dir=pkg_dir,
                catalog_output=cat_file,
                manifest_output=man_file,
                scan_sources=False,
            )
            self.assertFalse(bad.ok)
            self.assertTrue(any("SITE-01" in e and "enabled" in e for e in bad.errors), bad.errors)

    def test_b5_generated_manifest_content_scripts_never_match_all_or_load_external_code(self) -> None:
        """@task-037 @REQ-SITE-CHOICE B5: generated manifest content scripts never match every site and load only bundled code."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pkg_dir = tmp_path / "sites-pkg"
            _seed_fixture_sites_package(pkg_dir, {"fixture-social": SAMPLE_FIXTURE_PLUGIN})
            reg_path = tmp_path / "modules.fixture.yaml"
            _write_registry_with_sites(reg_path, [{"id": "fixture-social", "release": "R1"}])

            built = build_sites_bundle(REPO_ROOT, registry_path=reg_path, sites_package_dir=pkg_dir)
            self.assertTrue(built.ok, built.errors)
            assert built.bundle is not None
            manifest = built.bundle.manifest_doc
            self.assertEqual(manifest.get("optional_host_permissions"), ["https://*/*"])
            self.assertEqual(len(manifest["content_scripts"]), 1)
            cs = manifest["content_scripts"][0]
            self.assertEqual(cs["js"], ["content-fixture-social.js"])
            self.assertTrue(all(m.startswith("https://") and "<all_urls>" not in m for m in cs["matches"]))

            # Seeded external script URL and wildcard-all match each fail SITE-01.
            bad_ext = json.loads(built.bundle.manifest_json)
            bad_ext["content_scripts"][0]["js"] = ["https://cdn.example.invalid/plugin.js"]
            ext_errs = audit_manifest_against_catalog(bad_ext, built.bundle.catalog_doc)
            self.assertTrue(any("SITE-01" in e and "non-bundle" in e for e in ext_errs), ext_errs)

            bad_all = json.loads(built.bundle.manifest_json)
            bad_all["content_scripts"][0]["matches"] = ["<all_urls>"]
            all_errs = audit_manifest_against_catalog(bad_all, built.bundle.catalog_doc)
            self.assertTrue(any("SITE-01" in e and "<all_urls>" in e for e in all_errs), all_errs)

    def test_a1_no_handwritten_site_hosts_in_sources_and_seeded_popup_deviation(self) -> None:
        """@task-037 A1: extension and app sources hold zero hand-written site hosts; seeding a host in popup source fails A1."""
        self.assertEqual(check_no_handwritten_site_hosts(REPO_ROOT), [])

        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_p02_fixture_repo(Path(tmp))
            popup_rel = "platform/web-extension/src/popup/index.ts"
            popup_path = repo / popup_rel
            orig_popup = popup_path.read_text(encoding="utf-8")
            # Benign non-site docs URL does not false-positive.
            popup_path.write_text(
                orig_popup + '\nexport const DOCS = "https://github.com/bajor/unpolar";\n', encoding="utf-8"
            )
            self.assertEqual(check_no_handwritten_site_hosts(repo), [])

            # Hand-written host pattern fails A1.
            popup_path.write_text(orig_popup + '\nexport const HANDWRITTEN = ["https://x.com/*"];\n', encoding="utf-8")
            errs = check_no_handwritten_site_hosts(repo)
            self.assertTrue(any("SITE-01" in e and popup_rel in e and "https://x.com/*" in e for e in errs), errs)

            # Hand-written site ID literal also fails A1.
            popup_path.write_text(orig_popup + '\nexport const SITE = { siteId: "x" };\n', encoding="utf-8")
            id_errs = check_no_handwritten_site_hosts(repo)
            self.assertTrue(any("SITE-01" in e and popup_rel in e and 'siteId: "x"' in e for e in id_errs), id_errs)

    def test_a2_sites_pin_bump_or_modules_sites_addition_requires_maintainer_approval(self) -> None:
        """@task-037 A2: updating @unpolar/sites in package.json/pnpm-lock.yaml or adding a host to modules.yaml sites triggers POL-01/PKG-01."""
        with tempfile.TemporaryDirectory() as tmp:
            repo = _init_p02_fixture_repo(Path(tmp))
            base_sha = _git(repo, "rev-parse", "HEAD").stdout.strip()

            # Case 1: bump @unpolar/sites in package.json and pnpm-lock.yaml.
            _git(repo, "checkout", "-B", "bump-sites", base_sha)
            pkg = json.loads((repo / "package.json").read_text(encoding="utf-8"))
            pkg["dependencies"][SITES_PKG_NAME] = (
                "https://github.com/bajor/unpolar-sites/releases/download/v1.3.0/unpolar-sites-v1.3.0.tgz"
            )
            _write_json(repo / "package.json", pkg)
            (repo / "pnpm-lock.yaml").write_text(
                (repo / "pnpm-lock.yaml").read_text(encoding="utf-8") + "# bump\n",
                encoding="utf-8",
            )
            _git(repo, "add", "package.json", "pnpm-lock.yaml")
            _git(repo, "commit", "-m", "test: bump @unpolar/sites pin")
            code, errs, out = run_policy_gate(repo, base=base_sha, head="HEAD")
            self.assertEqual(code, 0, errs)
            self.assertIn("needs_maintainer_approval=true", out)
            self.assertIn("protected=package.json", out)
            self.assertIn("protected=pnpm-lock.yaml", out)

            # Case 2: update a site entry in content-filtering.sites in modules.yaml.
            _git(repo, "checkout", "-B", "add-site", base_sha)
            _write_registry_with_sites(
                repo / "modules.yaml",
                [{"id": "x", "release": "R1"}, {"id": "instagram", "release": "R1"}, {"id": "extra", "release": "R2"}],
            )
            _git(repo, "add", "modules.yaml")
            _git(repo, "commit", "-m", "test: add x site to modules.yaml")
            code2, errs2, out2 = run_policy_gate(repo, base=base_sha, head="HEAD")
            self.assertEqual(code2, 0, errs2)
            self.assertIn("needs_maintainer_approval=true", out2)
            self.assertIn("protected_field=modules.yaml:modules.content-filtering.sites", out2)

    def test_a3_release_configuration_excludes_fixture_catalog_and_seeded_deviation_fails(self) -> None:
        """@task-037 A3: release configuration holds no fixture host, catalog, or 020a route (REL-01); generating fixture catalog into release fails A3."""
        rel_errs, _ = check_release_scope(REPO_ROOT, mode=ReleaseValidationMode.FOUNDATION)
        self.assertEqual(rel_errs, [])

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Generate a real fixture catalog via write_generated_sites into a release candidate checkout and verify A3 fails.
            pkg_dir = tmp_path / "fixture-pkg"
            _seed_fixture_sites_package(
                pkg_dir, {"safari-fixture": {**SAMPLE_FIXTURE_PLUGIN, "siteId": "safari-fixture"}}
            )
            reg_path = tmp_path / "modules.fixture.yaml"
            _write_registry_with_sites(reg_path, [{"id": "safari-fixture", "release": "R1"}])
            candidate = tmp_path / "release-candidate"
            cand_cat = candidate / PROD_SITE_CATALOG_REL
            cand_man = candidate / PROD_MANIFEST_REL
            cand_man.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO_ROOT / PROD_MANIFEST_REL, cand_man)
            gen_fix = write_generated_sites(
                REPO_ROOT,
                registry_path=reg_path,
                sites_package_dir=pkg_dir,
                catalog_output=cand_cat,
                manifest_output=cand_man,
            )
            self.assertTrue(gen_fix.ok, gen_fix.errors)
            errs = audit_release_candidate_for_fixture_leaks(candidate, label="seeded-release")
            self.assertTrue(
                any("REL-01" in e and "safari-fixture" in e for e in errs),
                errs,
            )
            # Also verify a 127.0.0.1 fixture host pattern in release catalog fails REL-01.
            _write_json(
                cand_cat,
                {
                    "schema": 1,
                    "sites": [
                        {
                            "siteId": "fixture-loopback",
                            "name": "Fixture Loopback",
                            "matches": [
                                {
                                    "pattern": FIXTURE_HOST_PERMISSION,
                                    "registrableDomain": "127.0.0.1",
                                    "canonicalDomain": "127.0.0.1",
                                }
                            ],
                            "reads": ["fixture text"],
                        }
                    ],
                },
            )
            host_errs = audit_release_candidate_for_fixture_leaks(candidate, label="seeded-release-host")
            self.assertTrue(
                any("REL-01" in e and FIXTURE_HOST_PERMISSION in e for e in host_errs),
                host_errs,
            )


if __name__ == "__main__":
    unittest.main()
