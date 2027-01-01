"""Tests for URL-01 in-app AI authoring instruction URL freshness gate (Task 081, B11)."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.repo.ai_instructions_urls import (
    AI_URLS_MANIFEST_REL,
    HttpFetchResponse,
    check_ai_instruction_urls,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


class Test081AiInstructionUrls(unittest.TestCase):
    """@task-081 @REQ-IMPORTED-SITES URL-01 offline and fake-HTTP verification."""

    def test_b11_live_repo_manifest_passes_offline(self) -> None:
        """@task-081 @REQ-IMPORTED-SITES @entry-platform-apple-20261230-04 @entry-platform-apple-20270101-02 B11: repo urls.json passes offline lockfile/schema/target checks."""
        res = check_ai_instruction_urls(REPO_ROOT, live=False)
        self.assertTrue(res.ok, f"Expected URL-01 offline check to pass, got: {res.errors}")
        self.assertGreaterEqual(len(res.checked_urls), 5)

    def test_b11_rejects_mutable_main_branch_and_stale_pins_and_uncataloged_urls(self) -> None:
        """@task-081 @REQ-IMPORTED-SITES B11: rejects /blob/main/, stale lock pins, and uncataloged URLs."""
        with tempfile.TemporaryDirectory(prefix="unpolar-url01-") as tmp:
            root = Path(tmp)
            for rel in ("architecture.lock.json", "package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml"):
                shutil.copy2(REPO_ROOT / rel, root / rel)
            (root / "node_modules/@unpolar").mkdir(parents=True)
            (root / "node_modules/@unpolar/sites").symlink_to(REPO_ROOT / "node_modules/@unpolar/sites")
            (root / "docs").mkdir(parents=True)
            (root / "docs/architecture").symlink_to(REPO_ROOT / "docs/architecture")
            manifest_path = root / AI_URLS_MANIFEST_REL
            manifest_path.parent.mkdir(parents=True, exist_ok=True)

            # 1. Mutable /blob/main/ URL rejected.
            bad_main = {
                "schema_version": 1,
                "entries": [
                    {
                        "id": "bad_main",
                        "feature": "sites",
                        "repo": "unpolar-sites",
                        "ref_kind": "immutable_pin",
                        "url": "https://github.com/bajor/unpolar-sites/blob/main/documents/FORMAT.md",
                    }
                ],
            }
            manifest_path.write_text(json.dumps(bad_main), encoding="utf-8")
            res_main = check_ai_instruction_urls(root, live=False)
            self.assertFalse(res_main.ok)
            self.assertTrue(any("mutable branch" in e for e in res_main.errors))

            # 2. Stale tag pin (v1.0.0 != v2.1.0) rejected.
            bad_pin = {
                "schema_version": 1,
                "entries": [
                    {
                        "id": "stale_pin",
                        "feature": "sites",
                        "repo": "unpolar-sites",
                        "ref_kind": "immutable_pin",
                        "url": "https://github.com/bajor/unpolar-sites/blob/v1.0.0/documents/FORMAT.md",
                    }
                ],
            }
            manifest_path.write_text(json.dumps(bad_pin), encoding="utf-8")
            res_pin = check_ai_instruction_urls(root, live=False)
            self.assertFalse(res_pin.ok)
            self.assertTrue(any("does not match locked pin" in e for e in res_pin.errors))

            # 3. Uncataloged URL embedded in UI source rejected.
            shutil.copy2(REPO_ROOT / AI_URLS_MANIFEST_REL, manifest_path)
            ui_file = root / "platform/apple/shared/UI/RoguePrompt.swift"
            ui_file.parent.mkdir(parents=True, exist_ok=True)
            ui_file.write_text(
                'let rogue = "https://github.com/bajor/unpolar-sites/blob/v2.1.0/README.md"\n',
                encoding="utf-8",
            )
            res_uncat = check_ai_instruction_urls(root, live=False)
            self.assertFalse(res_uncat.ok)
            self.assertTrue(any("uncataloged" in e for e in res_uncat.errors))

    def test_b11_fake_http_live_mode_detects_404_and_broken_anchor(self) -> None:
        """@task-081 @REQ-IMPORTED-SITES B11: --live detects HTTP 404 and missing #anchor deterministically."""

        # Happy fake HTTP fetcher returning 200 and matching heading.
        def ok_fetcher(_url: str) -> HttpFetchResponse:
            return HttpFetchResponse(status=200, body="# Doc\n\n## The site document\n")

        res_ok = check_ai_instruction_urls(REPO_ROOT, live=True, fetcher=ok_fetcher)
        self.assertTrue(res_ok.ok, f"Expected fake-HTTP happy pass, got: {res_ok.errors}")

        # HTTP 404 fails explicitly.
        def not_found_fetcher(url: str) -> HttpFetchResponse:
            if "FORMAT.md" in url:
                return HttpFetchResponse(status=404, body="")
            return HttpFetchResponse(status=200, body="## The site document\n")

        res_404 = check_ai_instruction_urls(REPO_ROOT, live=True, fetcher=not_found_fetcher)
        self.assertFalse(res_404.ok)
        self.assertTrue(any("HTTP 404" in e for e in res_404.errors))

        # Broken #anchor fails explicitly.
        def broken_anchor_fetcher(_url: str) -> HttpFetchResponse:
            return HttpFetchResponse(status=200, body="# Completely Different Heading\n")

        res_anchor = check_ai_instruction_urls(REPO_ROOT, live=True, fetcher=broken_anchor_fetcher)
        self.assertFalse(res_anchor.ok)
        self.assertTrue(any("anchor '#the-site-document' missing" in e for e in res_anchor.errors))


if __name__ == "__main__":
    unittest.main()
