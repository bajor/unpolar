"""Native behavioral and seeded-deviation tests for Task 071a (B1, B2, A1, @task-071a)."""

from __future__ import annotations

import functools
import hashlib
import http.server
import json
import os
import shutil
import struct
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any

import yaml

from tools.repo.bundled_models import (
    BUNDLED_MODELS_LOCK_REL,
    BundledModelPlatform,
    fetch_bundled_models,
    load_bundled_models_lock,
    verify_lock_licenses,
)
from tools.repo.licenses import DEFAULT_ACKNOWLEDGEMENTS_REL, check_licenses
from tools.repo.model_size_audit import inspect_built_model_archive
from tools.repo.perf_validators import MIB_BYTES

REPO_ROOT = Path(__file__).resolve().parents[3]


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        _ = (fmt, args)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _build_synthetic_fixture_repo(
    tmp_root: Path,
    *,
    server_url: str,
    serve_dir: Path,
    exclude_ios_license: bool = False,
) -> tuple[Path, Path]:
    repo = tmp_root / "repo"
    (repo / "perf").mkdir(parents=True)
    serve_dir.mkdir(parents=True, exist_ok=True)

    mac_files_raw: dict[str, tuple[str, bytes]] = {
        "basal-omni-pico-Q8_0.gguf": ("model", b"GGUF" + b"\x01" * 1020),
        "CALIBRATION.gguf.json": ("calibration", b'{"schema":1}\n'),
        "basal.json": ("basal_config", b'{"prompt":2}\n'),
        "chat_template.jinja": ("chat_template", b"{{ prompt }}\n"),
        "tokenizer.json": ("tokenizer", b'{"model":{}}\n'),
        "tokenizer_config.json": ("tokenizer_config", b"{}\n"),
        "macos-decision.provenance.json": ("provenance", b'{"kind":"release-provenance"}\n'),
    }
    ios_files_raw: dict[str, tuple[str, bytes]] = {
        "pico-t-Q8_0.gguf": ("model", b"GGUF" + b"\x02" * 508),
        "CALIBRATION.gguf.json": ("calibration", b'{"schema":1}\n'),
        "basal.json": ("basal_config", b'{"prompt":2}\n'),
        "chat_template.jinja": ("chat_template", b"{{ prompt }}\n"),
        "pico-t-tokenizer.json": ("tokenizer", b'{"model":{}}\n'),
        "tokenizer_config.json": ("tokenizer_config", b"{}\n"),
        "ios-decision.provenance.json": ("provenance", b'{"kind":"release-provenance"}\n'),
        "pico-t-derivation-record.json": ("derivation_record", b'{"stage":"qualified"}\n'),
    }

    mac_tuple = "a" * 64
    ios_tuple = "b" * 64

    def _finish_profile(
        profile: str,
        model_path: str,
        provenance_path: str,
        tuple_sha: str,
        manifest_name: str,
        raw_map: dict[str, tuple[str, bytes]],
    ) -> list[dict[str, Any]]:
        blobs = [
            {"path": name, "bytes": len(payload), "sha256": _sha256_bytes(payload)}
            for name, (_, payload) in sorted(raw_map.items())
            if name != "pico-t-derivation-record.json"
        ]
        manifest_doc = {
            "schema": 1,
            "kind": "release",
            "release_kind": "bundled-default",
            "audience": "public",
            "trained_filters": [],
            "profiles": [
                {
                    "profile": profile,
                    "model_path": model_path,
                    "provenance_path": provenance_path,
                    "tuple_sha256": tuple_sha,
                }
            ],
            "blobs": blobs,
        }
        full_map = dict(raw_map)
        full_map[manifest_name] = ("release_manifest", json.dumps(manifest_doc, sort_keys=True).encode("utf-8"))
        entries: list[dict[str, Any]] = []
        for name, (role, payload) in sorted(full_map.items()):
            rel_srv = f"{profile}/{name}"
            dest = serve_dir / rel_srv
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(payload)
            entries.append(
                {
                    "path": name,
                    "role": role,
                    "url": f"{server_url}/{rel_srv}",
                    "bytes": len(payload),
                    "sha256": _sha256_bytes(payload),
                }
            )
        return entries

    mac_entries = _finish_profile(
        "macos-decision",
        "basal-omni-pico-Q8_0.gguf",
        "macos-decision.provenance.json",
        mac_tuple,
        "macos-decision.release.json",
        mac_files_raw,
    )
    ios_entries = _finish_profile(
        "ios-decision",
        "pico-t-Q8_0.gguf",
        "ios-decision.provenance.json",
        ios_tuple,
        "ios-decision.release.json",
        ios_files_raw,
    )

    lock_doc = {
        "schema": 1,
        "contract_version": 6,
        "models": [
            {
                "id": "basal-omni-pico-q8_0",
                "profile": "macos-decision",
                "platform": "macos",
                "release_kind": "bundled-default",
                "license_id": "basal-omni-pico-q8_0",
                "tokenizer_id": "basal-omni-pico-tokenizer",
                "revision": "f13a8cd528e446dc705131373371e0755e3ad1cf",
                "vocab_revision": "f598459767ba6c7a1a911ba839011fe49f10957f",
                "cap_mib": 858,
                "model_filename": "basal-omni-pico-Q8_0.gguf",
                "tuple_sha256": mac_tuple,
                "manifest_filename": "macos-decision.release.json",
                "provenance_filename": "macos-decision.provenance.json",
                "files": mac_entries,
            },
            {
                "id": "pico-t-q8_0",
                "profile": "ios-decision",
                "platform": "ios",
                "release_kind": "bundled-default",
                "license_id": "pico-t-q8_0",
                "tokenizer_id": "pico-t-tokenizer",
                "revision": "b516d552157f7f1cc7dab420c40be731fe468769",
                "vocab_revision": "b516d552157f7f1cc7dab420c40be731fe468769",
                "cap_mib": 572,
                "model_filename": "pico-t-Q8_0.gguf",
                "tuple_sha256": ios_tuple,
                "manifest_filename": "ios-decision.release.json",
                "provenance_filename": "ios-decision.provenance.json",
                "derivation_record_filename": "pico-t-derivation-record.json",
                "files": ios_entries,
            },
        ],
    }
    lock_path = repo / BUNDLED_MODELS_LOCK_REL
    lock_path.write_text(json.dumps(lock_doc, indent=2) + "\n", encoding="utf-8")

    inputs: list[dict[str, Any]] = []
    for entry_id, kind, rev, src in (
        (
            "basal-omni-pico-q8_0",
            "model",
            "f13a8cd528e446dc705131373371e0755e3ad1cf",
            "https://huggingface.co/Remek/basal-omni-pico-GGUF",
        ),
        (
            "basal-omni-pico-tokenizer",
            "tokenizer",
            "f598459767ba6c7a1a911ba839011fe49f10957f",
            "https://huggingface.co/Remek/basal-omni-pico",
        ),
        (
            "pico-t-q8_0",
            "model",
            "b516d552157f7f1cc7dab420c40be731fe468769",
            "https://github.com/bajor/unpolar-inference",
        ),
        (
            "pico-t-tokenizer",
            "tokenizer",
            "b516d552157f7f1cc7dab420c40be731fe468769",
            "https://github.com/bajor/unpolar-inference",
        ),
    ):
        if exclude_ios_license and entry_id == "pico-t-q8_0":
            continue
        inputs.append(
            {
                "id": entry_id,
                "kind": kind,
                "scope": "app",
                "source": src,
                "revision": rev,
                "license": "Apache-2.0",
                "shipped": True,
                "status": "approved",
                "commercial_use_review": {
                    "verified_date": "2026-12-30",
                    "basis": "published_permissive_license_checked",
                    "source_document": src,
                    "notes": "Synthetic test fixture approval.",
                },
                "notices": ["Apache-2.0 Notice"],
                "notice_text": "Apache-2.0 test notice.",
            }
        )
    (repo / "licenses.yaml").write_text(yaml.safe_dump({"schema": 1, "inputs": inputs}), encoding="utf-8")
    return repo, lock_path


def _build_fake_app_archive(
    dest_root: Path,
    *,
    platform: BundledModelPlatform,
    staged_profile_dir: Path,
) -> Path:
    app = dest_root / f"{platform.value}-Unpolar.app"
    # Minimal non-truncated 64-bit arm64 Mach-O MH_DYLIB header (32 B) + 1 load command (32 B).
    macho_dylib_header = struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 0, 6, 1, 32, 0, 0) + (b"\x00" * 32)
    if platform is BundledModelPlatform.IOS:
        ext = app / "PlugIns" / "UnpolarSafariExtension.appex"
        fw = app / "Frameworks" / "UnpolarBundledModel.framework"
        fw_res = fw
        ext.mkdir(parents=True, exist_ok=True)
        fw.mkdir(parents=True, exist_ok=True)
        (fw / "UnpolarBundledModel").write_bytes(macho_dylib_header)
    else:
        ext = app / "Contents" / "PlugIns" / "UnpolarSafariExtension.appex"
        xpc = app / "Contents" / "XPCServices" / "app.unpolar.macos.inference-xpc.xpc"
        fw = app / "Contents" / "Frameworks" / "UnpolarBundledModel.framework"
        ver_a = fw / "Versions" / "A"
        fw_res = ver_a / "Resources"
        ext.mkdir(parents=True, exist_ok=True)
        xpc.mkdir(parents=True, exist_ok=True)
        fw_res.mkdir(parents=True, exist_ok=True)
        (ver_a / "UnpolarBundledModel").write_bytes(macho_dylib_header)
        (fw / "Versions" / "Current").symlink_to("A")
        (fw / "Resources").symlink_to("Versions/Current/Resources")
        (fw / "UnpolarBundledModel").symlink_to("Versions/Current/UnpolarBundledModel")

    for src_file in sorted(staged_profile_dir.iterdir()):
        if src_file.is_file():
            shutil.copy2(src_file, fw_res / src_file.name)
    return app


class BundledModelsTests(unittest.TestCase):
    """@task-071a behavioral verification for B1, B2, A1, and seeded deviations."""

    def test_b1_fetch_artifact_verifies_digests_cache_and_fails_on_tamper_or_missing_license(self) -> None:
        """@task-071a @REQ-MODEL-ATOMIC @REQ-COMMERCIAL-USE @REQ-MODEL-CHOICE @entry-perf-20261230-01 B1: fetch-artifact passes on pinned digests, reuses cache, and fails on 1-byte GGUF tamper or missing LIC-01 approval."""
        # Verify production lockfile schema, caps, and LIC-01 approval directly on repo root.
        prod_lock, prod_errs = load_bundled_models_lock(REPO_ROOT / BUNDLED_MODELS_LOCK_REL)
        self.assertEqual(prod_errs, [], prod_errs)
        assert prod_lock is not None
        self.assertEqual(prod_lock.contract_version, 6)
        self.assertEqual(verify_lock_licenses(REPO_ROOT, prod_lock.profiles), [])
        self.assertEqual({p.profile for p in prod_lock.profiles}, {"ios-decision", "macos-decision"})
        self.assertEqual(prod_lock.by_platform()[BundledModelPlatform.IOS].cap_mib, 572)
        self.assertEqual(prod_lock.by_platform()[BundledModelPlatform.MACOS].cap_mib, 858)

        with tempfile.TemporaryDirectory(prefix="test-071a-b1-") as tmp:
            tmp_path = Path(tmp)
            serve_dir = tmp_path / "www"
            handler = functools.partial(_QuietHandler, directory=str(serve_dir))
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base_url = f"http://127.0.0.1:{port}"
                repo, lock_path = _build_synthetic_fixture_repo(tmp_path, server_url=base_url, serve_dir=serve_dir)
                cache_dir = tmp_path / "cache"
                out_dir = repo / "build" / "bundled-models"

                # Pass 1: fresh download + SHA-256 + LIC-01 + release manifest cross-check.
                summaries, errs = fetch_bundled_models(
                    repo,
                    lock_path=lock_path,
                    cache_dir=cache_dir,
                    out_dir=out_dir,
                    allow_loopback_http=True,
                )
                self.assertEqual(errs, [], errs)
                self.assertEqual(len(summaries), 2)
                self.assertTrue(all(s.downloaded > 0 for s in summaries))
                self.assertTrue((out_dir / "ios-decision" / "BundledModelManifest.json").is_file())
                self.assertTrue((out_dir / "macos-decision" / "BundledModelManifest.json").is_file())

                # Pass 2: cache reuse (zero fresh downloads).
                summaries_cached, cached_errs = fetch_bundled_models(
                    repo,
                    lock_path=lock_path,
                    cache_dir=cache_dir,
                    out_dir=out_dir,
                    allow_loopback_http=True,
                )
                self.assertEqual(cached_errs, [], cached_errs)
                self.assertTrue(all(s.downloaded == 0 and s.cache_hits == s.files_verified for s in summaries_cached))

                # Seeded deviation 1: tamper 1 byte of the served GGUF -> fetch-artifact MUST FAIL.
                tampered_gguf = serve_dir / "ios-decision" / "pico-t-Q8_0.gguf"
                raw = bytearray(tampered_gguf.read_bytes())
                raw[-1] ^= 0xFF
                tampered_gguf.write_bytes(bytes(raw))
                fresh_cache = tmp_path / "cache-tampered"
                _, tamper_errs = fetch_bundled_models(
                    repo,
                    lock_path=lock_path,
                    profile="ios-decision",
                    cache_dir=fresh_cache,
                    out_dir=tmp_path / "out-tampered",
                    allow_loopback_http=True,
                )
                self.assertTrue(
                    any("SHA-256 verification" in err and "pico-t-Q8_0.gguf" in err for err in tamper_errs),
                    tamper_errs,
                )

                # Seeded deviation 2: tamper 1 byte of staged GGUF on disk -> --check-only MUST FAIL.
                staged_ios = out_dir / "ios-decision" / "pico-t-Q8_0.gguf"
                staged_raw = bytearray(staged_ios.read_bytes())
                staged_raw[0] ^= 0xFF
                staged_ios.write_bytes(bytes(staged_raw))
                _, staged_tamper_errs = fetch_bundled_models(
                    repo,
                    lock_path=lock_path,
                    profile="ios-decision",
                    cache_dir=cache_dir,
                    out_dir=out_dir,
                    check_only=True,
                    allow_loopback_http=True,
                )
                self.assertTrue(any("failed SHA-256 verification" in err for err in staged_tamper_errs))

                # Seeded deviation 3: remove pico-t-q8_0 row from licenses.yaml -> LIC-01 MUST FAIL.
                repo_no_lic, lock_no_lic = _build_synthetic_fixture_repo(
                    tmp_path / "no-lic",
                    server_url=base_url,
                    serve_dir=serve_dir,
                    exclude_ios_license=True,
                )
                _, lic_errs = fetch_bundled_models(
                    repo_no_lic,
                    lock_path=lock_no_lic,
                    profile="ios-decision",
                    cache_dir=cache_dir,
                    out_dir=tmp_path / "out-no-lic",
                    allow_loopback_http=True,
                )
                self.assertTrue(any("LIC-01" in err and "pico-t-q8_0" in err for err in lic_errs), lic_errs)

                # Regression: profile/platform binding rejects macos-decision declaring platform='ios'.
                bad_platform_lock = tmp_path / "bad-platform.lock.json"
                bad_platform_doc = json.loads(lock_path.read_text(encoding="utf-8"))
                spoofed_mac = dict(bad_platform_doc["models"][1])
                spoofed_mac["profile"] = "macos-decision"
                bad_platform_doc["models"][0] = spoofed_mac
                bad_platform_lock.write_text(json.dumps(bad_platform_doc), encoding="utf-8")
                _, plat_errs = load_bundled_models_lock(bad_platform_lock, allow_loopback_http=True)
                self.assertTrue(any("must declare platform 'macos'" in err for err in plat_errs), plat_errs)

                # Regression: unknown extra R1 profile is rejected instead of overwriting by_platform().
                extra_profile_lock = tmp_path / "extra-profile.lock.json"
                extra_doc = json.loads(lock_path.read_text(encoding="utf-8"))
                extra_entry = dict(extra_doc["models"][0])
                extra_entry["profile"] = "macos-extra"
                extra_doc["models"].append(extra_entry)
                extra_profile_lock.write_text(json.dumps(extra_doc), encoding="utf-8")
                _, extra_errs = load_bundled_models_lock(extra_profile_lock, allow_loopback_http=True)
                self.assertTrue(any("unsupported R1 profile 'macos-extra'" in err for err in extra_errs), extra_errs)

                # Regression: provenance_filename must match the locked role='provenance' file.
                bad_prov_lock = tmp_path / "bad-prov.lock.json"
                bad_prov_doc = json.loads(lock_path.read_text(encoding="utf-8"))
                bad_prov_doc["models"][0]["provenance_filename"] = "basal.json"
                bad_prov_lock.write_text(json.dumps(bad_prov_doc), encoding="utf-8")
                _, prov_errs = load_bundled_models_lock(bad_prov_lock, allow_loopback_http=True)
                self.assertTrue(any("must match provenance_filename" in err for err in prov_errs), prov_errs)

                # Regression: tokenizer license row cannot substitute for model weight approval.
                sub_lock_path = tmp_path / "sub-lic.lock.json"
                sub_doc = json.loads(lock_path.read_text(encoding="utf-8"))
                sub_doc["models"][1]["license_id"] = "pico-t-tokenizer"
                sub_lock_path.write_text(json.dumps(sub_doc), encoding="utf-8")
                sub_lock, sub_load_errs = load_bundled_models_lock(sub_lock_path, allow_loopback_http=True)
                self.assertEqual(sub_load_errs, [], sub_load_errs)
                assert sub_lock is not None
                sub_lic_errs = verify_lock_licenses(repo, sub_lock.profiles)
                self.assertTrue(any("distinct model and tokenizer" in err for err in sub_lic_errs), sub_lic_errs)
                self.assertTrue(any("must be 'model'" in err for err in sub_lic_errs), sub_lic_errs)

                # Regression: oversized HTTP response aborts before writing unbounded bytes.
                oversized_path = serve_dir / "ios-decision" / "basal.json"
                oversized_path.write_bytes(b"{" + b"x" * 2048 + b"}")
                _, oversize_errs = fetch_bundled_models(
                    repo,
                    lock_path=lock_path,
                    profile="ios-decision",
                    cache_dir=tmp_path / "cache-oversize",
                    out_dir=tmp_path / "out-oversize",
                    allow_loopback_http=True,
                )
                self.assertTrue(any("exceeded locked size" in err for err in oversize_errs), oversize_errs)

                # Regression: release manifest omitting GGUF/provenance from blobs[] MUST FAIL.
                bad_manifest_path = serve_dir / "macos-decision" / "macos-decision.release.json"
                bad_manifest_doc = json.loads(bad_manifest_path.read_text(encoding="utf-8"))
                bad_manifest_doc["blobs"] = [b for b in bad_manifest_doc["blobs"] if b["path"] == "basal.json"]
                bad_manifest_bytes = json.dumps(bad_manifest_doc, sort_keys=True).encode("utf-8")
                bad_manifest_path.write_bytes(bad_manifest_bytes)
                bad_manifest_lock = tmp_path / "bad-manifest.lock.json"
                bm_doc = json.loads(lock_path.read_text(encoding="utf-8"))
                for f_entry in bm_doc["models"][0]["files"]:
                    if f_entry["path"] == "macos-decision.release.json":
                        f_entry["bytes"] = len(bad_manifest_bytes)
                        f_entry["sha256"] = _sha256_bytes(bad_manifest_bytes)
                bad_manifest_lock.write_text(json.dumps(bm_doc), encoding="utf-8")
                _, bm_errs = fetch_bundled_models(
                    repo,
                    lock_path=bad_manifest_lock,
                    profile="macos-decision",
                    cache_dir=tmp_path / "cache-bad-manifest",
                    out_dir=tmp_path / "out-bad-manifest",
                    allow_loopback_http=True,
                )
                self.assertTrue(any("blobs[] missing required entry" in err for err in bm_errs), bm_errs)
            finally:
                server.shutdown()
                server.server_close()

    def test_b2_model_size_built_passes_valid_bundles_and_fails_every_seeded_deviation(self) -> None:
        """@task-071a @REQ-MODEL-ATOMIC @REQ-DEVICE-FLOOR @entry-platform-apple-20261230-01 @entry-platform-apple-ios-20261230-01 @entry-platform-apple-macos-20261230-01 B2: model-size-built enforces single platform default, ITMS-90206 no-nesting, no duplicates, no wrong-platform weights, and 572/858 MiB caps."""
        with tempfile.TemporaryDirectory(prefix="test-071a-b2-") as tmp:
            tmp_path = Path(tmp)
            serve_dir = tmp_path / "www"
            handler = functools.partial(_QuietHandler, directory=str(serve_dir))
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                repo, lock_path = _build_synthetic_fixture_repo(
                    tmp_path,
                    server_url=f"http://127.0.0.1:{port}",
                    serve_dir=serve_dir,
                )
                out_dir = repo / "build" / "bundled-models"
                _, fetch_errs = fetch_bundled_models(
                    repo,
                    lock_path=lock_path,
                    cache_dir=tmp_path / "cache",
                    out_dir=out_dir,
                    allow_loopback_http=True,
                )
                self.assertEqual(fetch_errs, [], fetch_errs)
                lock, lock_errs = load_bundled_models_lock(lock_path, allow_loopback_http=True)
                self.assertEqual(lock_errs, [])
                assert lock is not None

                # Clean iOS and macOS bundles pass MODEL-02.
                ios_app = _build_fake_app_archive(
                    tmp_path / "clean",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                mac_app = _build_fake_app_archive(
                    tmp_path / "clean",
                    platform=BundledModelPlatform.MACOS,
                    staged_profile_dir=out_dir / "macos-decision",
                )
                ios_ok = inspect_built_model_archive(ios_app, platform=BundledModelPlatform.IOS, lock=lock)
                mac_ok = inspect_built_model_archive(mac_app, platform=BundledModelPlatform.MACOS, lock=lock)
                self.assertTrue(ios_ok.ok, ios_ok.errors)
                self.assertTrue(mac_ok.ok, mac_ok.errors)

                # Seeded deviation 1: duplicate weight copy inside iOS app -> MUST FAIL.
                dup_ios = _build_fake_app_archive(
                    tmp_path / "dup",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                shutil.copy2(
                    dup_ios / "Frameworks/UnpolarBundledModel.framework/pico-t-Q8_0.gguf",
                    dup_ios / "PlugIns/UnpolarSafariExtension.appex/pico-t-Q8_0.gguf",
                )
                dup_res = inspect_built_model_archive(dup_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(dup_res.ok)
                self.assertTrue(any("duplicates model weights" in e for e in dup_res.errors), dup_res.errors)

                # Seeded deviation 2: nested framework in .appex/Frameworks (iOS) and .xpc/Contents/Frameworks (macOS) -> ITMS-90206 MUST FAIL.
                nest_ios = _build_fake_app_archive(
                    tmp_path / "nest-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                (nest_ios / "PlugIns/UnpolarSafariExtension.appex/Frameworks/UnpolarBundledModel.framework").mkdir(
                    parents=True
                )
                nest_ios_res = inspect_built_model_archive(nest_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(nest_ios_res.ok)
                self.assertTrue(any("ITMS-90206" in e for e in nest_ios_res.errors), nest_ios_res.errors)

                nest_xpc = _build_fake_app_archive(
                    tmp_path / "nest-xpc",
                    platform=BundledModelPlatform.MACOS,
                    staged_profile_dir=out_dir / "macos-decision",
                )
                (
                    nest_xpc
                    / "Contents/XPCServices/app.unpolar.macos.inference-xpc.xpc/Contents/Frameworks/UnpolarBundledModel.framework"
                ).mkdir(parents=True)
                nest_xpc_res = inspect_built_model_archive(nest_xpc, platform=BundledModelPlatform.MACOS, lock=lock)
                self.assertFalse(nest_xpc_res.ok)
                self.assertTrue(
                    any("ITMS-90206" in e and ".xpc" in e for e in nest_xpc_res.errors), nest_xpc_res.errors
                )

                # Seeded deviation 3: wrong-platform model inside iOS archive -> MUST FAIL.
                wrong_ios = _build_fake_app_archive(
                    tmp_path / "wrong-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                (wrong_ios / "Frameworks/UnpolarBundledModel.framework/pico-t-Q8_0.gguf").unlink()
                shutil.copy2(
                    out_dir / "macos-decision/basal-omni-pico-Q8_0.gguf",
                    wrong_ios / "Frameworks/UnpolarBundledModel.framework/basal-omni-pico-Q8_0.gguf",
                )
                wrong_res = inspect_built_model_archive(wrong_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(wrong_res.ok)
                self.assertTrue(any("wrong-platform model" in e for e in wrong_res.errors), wrong_res.errors)

                # Seeded deviation 4: uppercase .GGUF duplicate -> MUST FAIL (case-insensitive audit).
                upper_dup_ios = _build_fake_app_archive(
                    tmp_path / "upper-dup-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                shutil.copy2(
                    out_dir / "ios-decision/pico-t-Q8_0.gguf",
                    upper_dup_ios / "Frameworks/UnpolarBundledModel.framework/EXTRA.GGUF",
                )
                upper_dup_res = inspect_built_model_archive(upper_dup_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(upper_dup_res.ok)
                self.assertTrue(
                    any("duplicates model weights" in e for e in upper_dup_res.errors), upper_dup_res.errors
                )

                # Seeded deviation 5: symlink inside framework pointing to GGUF placed in .appex -> MUST FAIL.
                symlink_ios = _build_fake_app_archive(
                    tmp_path / "symlink-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                fw_gguf = symlink_ios / "Frameworks/UnpolarBundledModel.framework/pico-t-Q8_0.gguf"
                ext_gguf = symlink_ios / "PlugIns/UnpolarSafariExtension.appex/pico-t-Q8_0.gguf"
                shutil.move(str(fw_gguf), str(ext_gguf))
                fw_gguf.symlink_to("../../PlugIns/UnpolarSafariExtension.appex/pico-t-Q8_0.gguf")
                symlink_res = inspect_built_model_archive(symlink_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(symlink_res.ok)
                self.assertTrue(any("physical file" in e for e in symlink_res.errors), symlink_res.errors)

                # Seeded deviation 6: symlinked framework dir, symlinked manifest, or extra .gguf symlink -> MUST FAIL.
                alias_ios = _build_fake_app_archive(
                    tmp_path / "alias-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                (alias_ios / "Frameworks/UnpolarBundledModel.framework/alias.gguf").symlink_to("pico-t-Q8_0.gguf")
                alias_res = inspect_built_model_archive(alias_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(alias_res.ok)
                self.assertTrue(any("disallowed .gguf entries" in e for e in alias_res.errors), alias_res.errors)

                nested_alias_ios = _build_fake_app_archive(
                    tmp_path / "nested-alias-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                nested_dir = nested_alias_ios / "Frameworks/UnpolarBundledModel.framework/nested"
                nested_dir.mkdir(parents=True)
                (nested_dir / "alias.gguf").symlink_to("../pico-t-Q8_0.gguf")
                nested_res = inspect_built_model_archive(nested_alias_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(nested_res.ok)
                self.assertTrue(any("nested/alias.gguf" in e for e in nested_res.errors), nested_res.errors)

                manifest_link_ios = _build_fake_app_archive(
                    tmp_path / "manifest-link-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                fw_manifest = manifest_link_ios / "Frameworks/UnpolarBundledModel.framework/BundledModelManifest.json"
                ext_manifest = manifest_link_ios / "PlugIns/UnpolarSafariExtension.appex/BundledModelManifest.json"
                shutil.move(str(fw_manifest), str(ext_manifest))
                fw_manifest.symlink_to("../../PlugIns/UnpolarSafariExtension.appex/BundledModelManifest.json")
                ml_res = inspect_built_model_archive(manifest_link_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(ml_res.ok)
                self.assertTrue(any("physical BundledModelManifest.json" in e for e in ml_res.errors), ml_res.errors)

                dir_link_ios = _build_fake_app_archive(
                    tmp_path / "dir-link-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                fw_dir = dir_link_ios / "Frameworks/UnpolarBundledModel.framework"
                moved_dir = dir_link_ios / "MovedFramework"
                shutil.move(str(fw_dir), str(moved_dir))
                fw_dir.symlink_to("../MovedFramework")
                dl_res = inspect_built_model_archive(dir_link_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(dl_res.ok)
                self.assertTrue(any("must be a physical directory" in e for e in dl_res.errors), dl_res.errors)

                # Seeded deviation 7: non-Mach-O or non-MH_DYLIB framework binary -> MUST FAIL.
                text_stub_ios = _build_fake_app_archive(
                    tmp_path / "text-stub-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                (text_stub_ios / "Frameworks/UnpolarBundledModel.framework/UnpolarBundledModel").write_bytes(
                    b"Not a Mach-O dylib"
                )
                text_stub_res = inspect_built_model_archive(text_stub_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(text_stub_res.ok)
                self.assertTrue(any("MH_DYLIB" in e for e in text_stub_res.errors), text_stub_res.errors)

                (text_stub_ios / "Frameworks/UnpolarBundledModel.framework/UnpolarBundledModel").write_bytes(
                    struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 0, 2, 1, 32, 0, 0) + (b"\x00" * 32)
                )
                exec_stub_res = inspect_built_model_archive(text_stub_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(exec_stub_res.ok)
                self.assertTrue(any("MH_DYLIB" in e for e in exec_stub_res.errors), exec_stub_res.errors)

                # Truncated 16-byte header, missing load commands, and impossible ncmds > sizeofcmds/8 -> MUST FAIL.
                for bad_stub in (
                    struct.pack("<IIII", 0xFEEDFACF, 0x0100000C, 0, 6),
                    struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 0, 6, 1, 32, 0, 0),
                    struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 0, 6, 4, 24, 0, 0) + (b"\x00" * 24),
                    # Fat archive with mismatched CPU type in table entry vs slice header:
                    struct.pack(">II", 0xCAFEBABE, 1)
                    + struct.pack(">IIIII", 18, 0, 28, 64, 12)
                    + struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 0, 6, 1, 32, 0, 0)
                    + (b"\x00" * 32),
                    # Fat archive with out-of-bounds slice size:
                    struct.pack(">II", 0xCAFEBABE, 1)
                    + struct.pack(">IIIII", 0x0100000C, 0, 28, 9999, 12)
                    + struct.pack("<IIIIIIII", 0xFEEDFACF, 0x0100000C, 0, 6, 1, 32, 0, 0)
                    + (b"\x00" * 32),
                ):
                    (text_stub_ios / "Frameworks/UnpolarBundledModel.framework/UnpolarBundledModel").write_bytes(
                        bad_stub
                    )
                    bad_stub_res = inspect_built_model_archive(
                        text_stub_ios, platform=BundledModelPlatform.IOS, lock=lock
                    )
                    self.assertFalse(bad_stub_res.ok)
                    self.assertTrue(any("MH_DYLIB" in e for e in bad_stub_res.errors), bad_stub_res.errors)

                # Seeded deviation 5: sparse >572 MiB (iOS) and >858 MiB (macOS) GGUF files -> MUST FAIL cap check.
                over_ios = _build_fake_app_archive(
                    tmp_path / "over-ios",
                    platform=BundledModelPlatform.IOS,
                    staged_profile_dir=out_dir / "ios-decision",
                )
                with (over_ios / "Frameworks/UnpolarBundledModel.framework/pico-t-Q8_0.gguf").open("wb") as fh:
                    fh.truncate((572 * MIB_BYTES) + 4096)
                over_ios_res = inspect_built_model_archive(over_ios, platform=BundledModelPlatform.IOS, lock=lock)
                self.assertFalse(over_ios_res.ok)
                self.assertTrue(any("exceeds 572 MiB cap" in e for e in over_ios_res.errors), over_ios_res.errors)

                over_mac = _build_fake_app_archive(
                    tmp_path / "over-mac",
                    platform=BundledModelPlatform.MACOS,
                    staged_profile_dir=out_dir / "macos-decision",
                )
                with (
                    over_mac
                    / "Contents/Frameworks/UnpolarBundledModel.framework/Versions/A/Resources/basal-omni-pico-Q8_0.gguf"
                ).open("wb") as fh:
                    fh.truncate((858 * MIB_BYTES) + 4096)
                over_mac_res = inspect_built_model_archive(over_mac, platform=BundledModelPlatform.MACOS, lock=lock)
                self.assertFalse(over_mac_res.ok)
                self.assertTrue(any("exceeds 858 MiB cap" in e for e in over_mac_res.errors), over_mac_res.errors)
            finally:
                server.shutdown()
                server.server_close()

    def test_a1_acknowledgements_and_ci_model_size_built_wiring(self) -> None:
        """@task-071a @REQ-COMMERCIAL-USE @REQ-MODEL-CHOICE @entry-platform-apple-20261230-01 A1: packaged Acknowledgements include bundled default model and tokenizer notices, LIC-01 passes, and CI wires make fetch-models and make model-size-built."""
        lic_errs, _ = check_licenses(REPO_ROOT)
        self.assertEqual(lic_errs, [], lic_errs)

        ack_text = (REPO_ROOT / DEFAULT_ACKNOWLEDGEMENTS_REL).read_text(encoding="utf-8")
        for required_marker in (
            "### basal-omni-pico-q8_0",
            "### basal-omni-pico-tokenizer",
            "### pico-t-q8_0",
            "### pico-t-tokenizer",
            "Qwen/Qwen3.5-0.8B-Base",
            "picot-f13a8cd5-e2c70b02ac52-r1",
            "f13a8cd528e446dc705131373371e0755e3ad1cf",
        ):
            self.assertIn(required_marker, ack_text)

        # Verify both UnpolarIOS and UnpolarMacOS package ACKNOWLEDGEMENTS.md as an app resource.
        proj = yaml.safe_load((REPO_ROOT / "project.yml").read_text(encoding="utf-8"))
        for target_name in ("UnpolarIOS", "UnpolarMacOS"):
            sources = proj["targets"][target_name]["sources"]
            ack_sources = [
                src
                for src in sources
                if isinstance(src, dict)
                and src.get("path") == str(DEFAULT_ACKNOWLEDGEMENTS_REL)
                and src.get("buildPhase") == "resources"
            ]
            self.assertEqual(len(ack_sources), 1, f"{target_name} missing packaged ACKNOWLEDGEMENTS.md resource")

        # Verify copy-bundled-model-resources.sh copies profile resources and honors UNPOLAR_SKIP_BUNDLED_WEIGHTS=1.
        copy_script = REPO_ROOT / "platform/apple/shared/BundledModel/copy-bundled-model-resources.sh"
        with tempfile.TemporaryDirectory(prefix="test-071a-copy-") as tmp:
            fake_srcroot = Path(tmp) / "srcroot"
            staged_ios = fake_srcroot / "build/bundled-models/ios-decision"
            staged_ios.mkdir(parents=True)
            for name in (
                "BundledModelManifest.json",
                "CALIBRATION.gguf.json",
                "basal.json",
                "chat_template.jinja",
                "ios-decision.provenance.json",
                "ios-decision.release.json",
                "pico-t-derivation-record.json",
                "pico-t-tokenizer.json",
                "tokenizer_config.json",
                "pico-t-Q8_0.gguf",
            ):
                (staged_ios / name).write_bytes(b"GGUF-test" if name.endswith(".gguf") else b"{}\n")

            dst_full = Path(tmp) / "out-full"
            env_base = {
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "SRCROOT": str(fake_srcroot),
                "UNLOCALIZED_RESOURCES_FOLDER_PATH": "Resources",
                "UNPOLAR_BUNDLED_MODEL_PROFILE": "ios-decision",
            }
            res_full = subprocess.run(
                ["sh", str(copy_script)],
                env={**env_base, "TARGET_BUILD_DIR": str(dst_full), "UNPOLAR_SKIP_BUNDLED_WEIGHTS": "0"},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_full.returncode, 0, res_full.stderr)
            self.assertTrue((dst_full / "Resources/pico-t-Q8_0.gguf").is_file())
            self.assertTrue((dst_full / "Resources/ios-decision.release.json").is_file())

            dst_skip = Path(tmp) / "out-skip"
            res_skip = subprocess.run(
                ["sh", str(copy_script)],
                env={**env_base, "TARGET_BUILD_DIR": str(dst_skip), "UNPOLAR_SKIP_BUNDLED_WEIGHTS": "1"},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res_skip.returncode, 0, res_skip.stderr)
            self.assertFalse((dst_skip / "Resources/pico-t-Q8_0.gguf").exists())
            self.assertTrue((dst_skip / "Resources/BundledModelManifest.json").is_file())

        ci_text = (REPO_ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("make fetch-models", ci_text)
        self.assertIn("make model-size-built", ci_text)
        self.assertIn("actions/cache@", ci_text)


if __name__ == "__main__":
    unittest.main()
