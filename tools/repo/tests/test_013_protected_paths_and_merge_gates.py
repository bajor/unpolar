"""Native behavioral and architecture tests for task 013 (B1-B4, A1-A2, @task-013)."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from tools.repo.ci_gate import evaluate_ci_gate
from tools.repo.git_ops import list_repo_files, match_glob
from tools.repo.hooks_audit import CI_WORKFLOW_REL, check_hooks_and_ci
from tools.repo.ownership import REGISTRY_FILENAME
from tools.repo.policy import (
    PROTECTED_PATHS_REL,
    load_policy_config,
    match_protected_path_patterns,
    run_policy_gate,
)
from tools.repo.tests.test_p01_foundation import REPO_ROOT, _clean_env, _git
from tools.repo.tests.test_p02_component_layout import _init_p02_fixture_repo
from tools.repo.tests.test_p14_shared_checks_and_hooks import _init_p14_fixture

SECTION_20_4_REL = "docs/architecture/20-enforcement.md"
CODEOWNERS_REL = ".github/CODEOWNERS"
PKG_01_LOCKFILES: tuple[str, ...] = (
    "Package.resolved",
    "pnpm-lock.yaml",
    "uv.lock",
    "skills.lock.json",
    "architecture.lock.json",
    "perf/bundled-models.lock.json",
)
BACKTICK_TOKEN_RE = re.compile(r"`([^`]+)`")


def _sample_path_for_pattern(pattern: str) -> str:
    """Synthesize one concrete repo-relative POSIX path matched by a policy glob pattern."""
    segments = [seg for seg in pattern.split("/") if seg]
    rendered: list[str] = []
    for idx, seg in enumerate(segments):
        is_last = idx == len(segments) - 1
        if seg == "**":
            rendered.append("probe/fixture.txt" if is_last else "nested")
        elif "*" in seg:
            rendered.append(seg.replace("*", "fixture"))
        else:
            rendered.append(seg)
    return "/".join(rendered)


def _run_cli_policy_gate(
    repo: Path,
    *,
    base: str,
    head: str = "HEAD",
    github_output: Path | None = None,
    policy: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, "tools/repo", "policy-gate", "--base", base, "--head", head]
    if github_output is not None:
        cmd.extend(["--github-output", str(github_output)])
    if policy is not None:
        cmd.extend(["--policy", str(policy)])
    return subprocess.run(
        cmd,
        cwd=repo,
        capture_output=True,
        text=True,
        env=_clean_env(),
        check=False,
    )


def _commit_file(repo: Path, rel_path: str, content: str, message: str) -> None:
    target = repo / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    add = _git(repo, "add", rel_path)
    assert add.returncode == 0, add.stderr
    commit = _git(repo, "commit", "-m", message)
    assert commit.returncode == 0, commit.stderr


def _extract_section_20_4_text(repo: Path) -> str:
    doc = (repo / SECTION_20_4_REL).read_text(encoding="utf-8")
    start = doc.index("## 20.4 Protected paths")
    end = doc.index("## 20.5 ", start)
    return doc[start:end]


def _extract_section_20_4_path_patterns(section_text: str) -> list[str]:
    patterns: list[str] = []
    in_bullet = False
    for line in section_text.splitlines():
        if line.startswith("- "):
            in_bullet = True
        elif not line.startswith("  "):
            in_bullet = False
        if not in_bullet:
            continue
        for token in BACKTICK_TOKEN_RE.findall(line):
            if "/" in token or "." in token or token == "Makefile":
                if token.startswith(("@", "github.com/")) or token in ("VERSION", "ci.example.yml"):
                    continue
                patterns.append(token)
    return list(dict.fromkeys(patterns))


def _codeowners_matches(path: str, codeowners_text: str) -> bool:
    for raw in codeowners_text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        pattern = line.split()[0]
        if pattern.startswith("/"):
            pattern = pattern[1:]
        if pattern.endswith("/"):
            pattern = f"{pattern}**"
        if match_glob(path, pattern):
            return True
    return False


def _healthy_ci_needs(*, policy_approval_result: str = "skipped") -> dict[str, dict[str, str]]:
    return {
        "plan": {"result": "success"},
        "check-fast-portable": {"result": "success"},
        "hygiene": {"result": "success"},
        "policy-gate": {"result": "success"},
        "policy-approval": {"result": policy_approval_result},
        "actionlint": {"result": "skipped"},
        "check-changelog": {"result": "success"},
        "check-behavioral-coverage": {"result": "success"},
        "check-traceability": {"result": "success"},
        "check-r1-performance": {"result": "success"},
        "check-behavioral-evidence": {"result": "success"},
    }


class Task013ProtectedPathsAndMergeGatesTests(unittest.TestCase):
    """@task-013 behavioral (B1-B4), architecture (A1-A2), and seeded-deviation verification."""

    def test_b1_every_protected_pattern_matches_and_reports_its_pattern(self) -> None:
        """@task-013 B1: one changed file under each protected-paths.yaml pattern is reported with its pattern (POL-01)."""
        config, errors = load_policy_config(REPO_ROOT)
        self.assertEqual(errors, [])
        assert config is not None
        all_patterns = config.all_protected_patterns
        self.assertGreater(len(all_patterns), 20)

        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            for idx, pattern in enumerate(all_patterns):
                sample_path = _sample_path_for_pattern(pattern)
                self.assertTrue(
                    match_glob(sample_path, pattern),
                    f"Synthesized sample '{sample_path}' did not match pattern '{pattern}'",
                )
                with self.subTest(pattern=pattern, sample=sample_path):
                    _git(fixture, "checkout", "-B", f"b1-case-{idx}", base_sha)
                    _commit_file(fixture, sample_path, f"# probe {idx}\n", f"test: seed {pattern}")
                    code, errs, rendered = run_policy_gate(fixture, base=base_sha, head="HEAD")
                    self.assertEqual((code, errs), (0, []))
                    self.assertIn("needs_maintainer_approval=true", rendered)
                    self.assertIn(f"protected={sample_path}", rendered)
                    self.assertIn(f"protected_match={sample_path} pattern={pattern}", rendered)

    def test_b2_lockfiles_trigger_pkg01_and_removing_uv_lock_deviation_fails_b2(self) -> None:
        """@task-013 B2: every lockfile triggers PKG-01 approval; seeded removal of uv.lock from patterns fails B2."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            for idx, lockfile in enumerate(PKG_01_LOCKFILES):
                with self.subTest(lockfile=lockfile):
                    _git(fixture, "checkout", "-B", f"b2-lock-{idx}", base_sha)
                    _commit_file(fixture, lockfile, f"# lock bump {idx}\n", f"test: change {lockfile}")
                    out_file = Path(tmp) / f"gh-out-{idx}.txt"
                    proc = _run_cli_policy_gate(fixture, base=base_sha, github_output=out_file)
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertIn("needs_maintainer_approval=true", proc.stdout)
                    self.assertIn(f"protected={lockfile}", proc.stdout)
                    self.assertIn(f"protected_match={lockfile} pattern={lockfile}", proc.stdout)
                    self.assertIn("needs_maintainer_approval=true", out_file.read_text(encoding="utf-8"))

            # Seeded deviation 1: removing uv.lock from patterns causes B2's assertion on uv.lock to fail.
            _git(fixture, "checkout", "-B", "b2-deviation-uv-lock", base_sha)
            policy_doc = yaml.safe_load((fixture / PROTECTED_PATHS_REL).read_text(encoding="utf-8"))
            policy_doc["protected_paths"] = [p for p in policy_doc["protected_paths"] if p != "uv.lock"]
            deviated_policy = Path(tmp) / "policy-no-uv-lock.yaml"
            deviated_policy.write_text(yaml.safe_dump(policy_doc, sort_keys=False), encoding="utf-8")
            _commit_file(fixture, "uv.lock", "# unguarded lock bump\n", "test: uv.lock without pattern")
            dev_proc = _run_cli_policy_gate(fixture, base=base_sha, policy=deviated_policy)
            self.assertEqual(dev_proc.returncode, 0, dev_proc.stderr)
            self.assertIn("needs_maintainer_approval=false", dev_proc.stdout)
            self.assertNotIn("protected=uv.lock", dev_proc.stdout)

    def test_b3_protected_registry_fields_and_seeded_target_release_deviation(self) -> None:
        """@task-013 B3: changes to target_release or module requirements report exact fields; dropping target_release fails B3."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()
            base_registry = yaml.safe_load((fixture / REGISTRY_FILENAME).read_text(encoding="utf-8"))

            # Case 1: mutate top-level target_release.
            _git(fixture, "checkout", "-B", "b3-target-release", base_sha)
            mutated_rel = yaml.safe_load(yaml.safe_dump(base_registry, sort_keys=False))
            mutated_rel["target_release"] = "R2"
            _commit_file(
                fixture,
                REGISTRY_FILENAME,
                yaml.safe_dump(mutated_rel, sort_keys=False),
                "test: change target_release",
            )
            rel_proc = _run_cli_policy_gate(fixture, base=base_sha)
            self.assertEqual(rel_proc.returncode, 0, rel_proc.stderr)
            self.assertIn("needs_maintainer_approval=true", rel_proc.stdout)
            self.assertIn(f"protected_field={REGISTRY_FILENAME}:target_release", rel_proc.stdout)

            # Case 2: mutate module requirements.
            _git(fixture, "checkout", "-B", "b3-module-requirements", base_sha)
            mutated_req = yaml.safe_load(yaml.safe_dump(base_registry, sort_keys=False))
            first_mod = mutated_req["modules"][0]
            first_mod_id = first_mod["id"]
            first_mod["requirements"] = ["REQ-AGENCY"]
            _commit_file(
                fixture,
                REGISTRY_FILENAME,
                yaml.safe_dump(mutated_req, sort_keys=False),
                "test: change module requirements",
            )
            req_proc = _run_cli_policy_gate(fixture, base=base_sha)
            self.assertEqual(req_proc.returncode, 0, req_proc.stderr)
            self.assertIn("needs_maintainer_approval=true", req_proc.stdout)
            self.assertIn(
                f"protected_field={REGISTRY_FILENAME}:modules.{first_mod_id}.requirements",
                req_proc.stdout,
            )

            # Seeded deviation 2: stop protecting target_release -> field is no longer reported (B3 fails).
            _git(fixture, "checkout", "b3-target-release")
            policy_doc = yaml.safe_load((fixture / PROTECTED_PATHS_REL).read_text(encoding="utf-8"))
            policy_doc["protected_registry_fields"]["top_level"] = [
                f for f in policy_doc["protected_registry_fields"]["top_level"] if f != "target_release"
            ]
            deviated_policy = Path(tmp) / "policy-no-target-release.yaml"
            deviated_policy.write_text(yaml.safe_dump(policy_doc, sort_keys=False), encoding="utf-8")
            dev_proc = _run_cli_policy_gate(fixture, base=base_sha, policy=deviated_policy)
            self.assertEqual(dev_proc.returncode, 0, dev_proc.stderr)
            self.assertNotIn(f"protected_field={REGISTRY_FILENAME}:target_release", dev_proc.stdout)

    def test_b4_non_protected_change_reports_nothing_and_needs_no_maintainer(self) -> None:
        """@task-013 B4: diff touching no protected path reports nothing and sets needs_maintainer_approval=false."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()
            _commit_file(fixture, "features/consent/plain-note.txt", "safe non-protected edit\n", "test: non-protected")

            out_file = Path(tmp) / "gh-out-b4.txt"
            proc = _run_cli_policy_gate(fixture, base=base_sha, github_output=out_file)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.strip(), "needs_maintainer_approval=false")
            self.assertEqual(out_file.read_text(encoding="utf-8").strip(), "needs_maintainer_approval=false")

    def test_a1_added_pattern_reported_without_pipeline_edit_and_hardcoded_workflow_rejected(self) -> None:
        """@task-013 A1: added pattern in protected-paths.yaml works with zero pipeline edit; hardcoded CI patterns fail."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture, _ = _init_p14_fixture(Path(tmp))
            ci_before = (fixture / CI_WORKFLOW_REL).read_text(encoding="utf-8")
            policy_doc = yaml.safe_load((fixture / PROTECTED_PATHS_REL).read_text(encoding="utf-8"))
            added_pattern = "custom-guard/**"
            policy_doc["protected_paths"].append(added_pattern)
            _commit_file(
                fixture,
                PROTECTED_PATHS_REL.as_posix(),
                yaml.safe_dump(policy_doc, sort_keys=False),
                "chore: add fixture pattern to policy file",
            )
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            _commit_file(fixture, "custom-guard/rule.yaml", "strict: true\n", "test: touch new protected path")
            proc = _run_cli_policy_gate(fixture, base=base_sha)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("needs_maintainer_approval=true", proc.stdout)
            self.assertIn("protected=custom-guard/rule.yaml", proc.stdout)
            self.assertIn(f"protected_match=custom-guard/rule.yaml pattern={added_pattern}", proc.stdout)
            self.assertEqual((fixture / CI_WORKFLOW_REL).read_text(encoding="utf-8"), ci_before)
            self.assertEqual(check_hooks_and_ci(fixture)[0], [])

            # Seeded deviation 3: hard-coding a protected pattern inside ci.yml fails check_hooks_and_ci (A1).
            ci_path = fixture / CI_WORKFLOW_REL
            ci_path.write_text(
                ci_before.replace(
                    'make policy-gate BASE_SHA="$base_ref"',
                    'make policy-gate BASE_SHA="$base_ref" # hardcoded uv.lock',
                ),
                encoding="utf-8",
            )
            hardcoded_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("POL-01" in err and "uv.lock" in err for err in hardcoded_errs),
                f"Expected POL-01 hardcoded pattern failure, got: {hardcoded_errs}",
            )

            # Weakening policy-approval environment or making policy-gate conditional also fails check_hooks_and_ci.
            ci_path.write_text(
                ci_before.replace("environment: protected-paths", "environment: unguarded"),
                encoding="utf-8",
            )
            env_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("POL-01" in err and "protected-paths" in err for err in env_errs),
                f"Expected POL-01 environment failure, got: {env_errs}",
            )

            ci_doc = yaml.safe_load(ci_before)
            ci_doc["jobs"]["policy-gate"]["if"] = "github.event_name == 'workflow_dispatch'"
            ci_path.write_text(yaml.safe_dump(ci_doc, sort_keys=False), encoding="utf-8")
            cond_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("POL-01" in err and "policy-gate" in err and "unconditionally" in err for err in cond_errs),
                f"Expected POL-01 unconditional policy-gate failure, got: {cond_errs}",
            )

            # Hardcoding needs_maintainer_approval='false' or neutering policy-approval's if-expression fails POL-01.
            ci_doc = yaml.safe_load(ci_before)
            ci_doc["jobs"]["policy-gate"]["outputs"]["needs_maintainer_approval"] = "false"
            ci_path.write_text(yaml.safe_dump(ci_doc, sort_keys=False), encoding="utf-8")
            out_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("POL-01" in err and "needs_maintainer_approval" in err for err in out_errs),
                f"Expected POL-01 output-binding failure, got: {out_errs}",
            )

            ci_doc = yaml.safe_load(ci_before)
            ci_doc["jobs"]["policy-approval"]["if"] = (
                "false && needs.policy-gate.outputs.needs_maintainer_approval == 'true'"
            )
            ci_path.write_text(yaml.safe_dump(ci_doc, sort_keys=False), encoding="utf-8")
            neuter_errs, _ = check_hooks_and_ci(fixture)
            self.assertTrue(
                any("POL-01" in err and "policy-approval" in err and "strictly" in err for err in neuter_errs),
                f"Expected POL-01 strict policy-approval if failure, got: {neuter_errs}",
            )

    def test_a2_every_existing_section_20_4_path_matches_policy_and_codeowners(self) -> None:
        """@task-013 A2: every path from section 20.4 existing at HEAD matches protected-paths.yaml and CODEOWNERS."""
        config, errors = load_policy_config(REPO_ROOT)
        self.assertEqual(errors, [])
        assert config is not None

        section_text = _extract_section_20_4_text(REPO_ROOT)
        doc_patterns = _extract_section_20_4_path_patterns(section_text)
        self.assertGreater(len(doc_patterns), 15)

        repo_files = list_repo_files(REPO_ROOT)
        existing_section_paths: set[str] = set()
        for pat in doc_patterns:
            existing_section_paths.update(p for p in repo_files if match_glob(p, pat))

        # Section 20.4 prose also names nested AGENTS.md, privacy/model manifests, harness hooks, and verification skills.
        privacy_manifests = [p for p in repo_files if Path(p).name == "PrivacyInfo.xcprivacy"]
        model_manifests = [p for p in repo_files if Path(p).name == "BundledModelManifest.json"]
        nested_agents = [p for p in repo_files if Path(p).name == "AGENTS.md"]
        harness_hooks = [
            p for p in repo_files if p in (".claude/settings.json", ".codex/hooks.json", ".agents/hooks.json")
        ]
        verification_skill_files = [
            p for p in repo_files if any(match_glob(p, skill_pat) for skill_pat in config.verification_skill_patterns)
        ]

        self.assertIn("pyproject.toml", existing_section_paths)
        self.assertIn("docs/architecture/specs/secure-delivery.schema.json", existing_section_paths)
        self.assertGreaterEqual(len(privacy_manifests), 6, "Expected existing PrivacyInfo.xcprivacy manifests")
        self.assertGreaterEqual(len(model_manifests), 1, "Expected existing BundledModelManifest.json manifests")
        self.assertGreaterEqual(len(nested_agents), 2, "Expected root and nested AGENTS.md files")
        self.assertEqual(len(harness_hooks), 3, "Expected Claude, Codex, and Antigravity hook configs")
        self.assertGreater(len(verification_skill_files), 0)

        existing_section_paths.update(privacy_manifests)
        existing_section_paths.update(model_manifests)
        existing_section_paths.update(nested_agents)
        existing_section_paths.update(harness_hooks)
        existing_section_paths.update(verification_skill_files)

        all_patterns = config.all_protected_patterns
        codeowners_text = (REPO_ROOT / CODEOWNERS_REL).read_text(encoding="utf-8")
        for rel_path in sorted(existing_section_paths):
            with self.subTest(path=rel_path):
                matches = match_protected_path_patterns([rel_path], all_patterns)
                self.assertEqual(
                    len(matches),
                    1,
                    f"Existing section 20.4 path '{rel_path}' is not matched by {PROTECTED_PATHS_REL}",
                )
                self.assertTrue(
                    _codeowners_matches(rel_path, codeowners_text),
                    f"Existing section 20.4 path '{rel_path}' is not mirrored in {CODEOWNERS_REL}",
                )

    def test_self_unprotection_in_head_cannot_bypass_base_policy(self) -> None:
        """@task-013: dropping patterns or registry fields in HEAD while editing them still triggers POL-01 via base."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = _init_p02_fixture_repo(Path(tmp))
            base_sha = _git(fixture, "rev-parse", "HEAD").stdout.strip()

            tampered_policy = {
                "protected_paths": ["Makefile"],
                "verification_skills": [".agents/skills/placeholder/**"],
                "protected_registry_fields": {"top_level": [], "module_level": []},
            }
            (fixture / PROTECTED_PATHS_REL).write_text(
                yaml.safe_dump(tampered_policy, sort_keys=False),
                encoding="utf-8",
            )
            (fixture / "uv.lock").write_text("# tampered lock\n", encoding="utf-8")
            reg_path = fixture / REGISTRY_FILENAME
            reg_path.write_text(
                reg_path.read_text(encoding="utf-8").replace("target_release: R1", "target_release: R2", 1),
                encoding="utf-8",
            )
            _git(fixture, "add", PROTECTED_PATHS_REL.as_posix(), "uv.lock", REGISTRY_FILENAME)
            commit = _git(fixture, "commit", "-m", "test: attempt self-unprotection bypass")
            self.assertEqual(commit.returncode, 0, commit.stderr)

            proc = _run_cli_policy_gate(fixture, base=base_sha)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("needs_maintainer_approval=true", proc.stdout)
            self.assertIn(f"protected={PROTECTED_PATHS_REL.as_posix()}", proc.stdout)
            self.assertIn("protected=uv.lock", proc.stdout)
            self.assertIn(f"protected={REGISTRY_FILENAME}", proc.stdout)
            self.assertIn(f"protected_field={REGISTRY_FILENAME}:target_release", proc.stdout)

    def test_ci_gate_enforces_policy_approval_when_required(self) -> None:
        """@task-013: ci-gate fails if policy-approval is skipped or failed when needs_maintainer_approval=true."""
        plan_outputs = {"run_actionlint": "false", "run_behavioral_evidence": "true", "run_device_lab": "false"}

        # Protected change with approved policy-approval passes.
        self.assertEqual(
            evaluate_ci_gate(
                needs=_healthy_ci_needs(policy_approval_result="success"),
                plan_outputs=plan_outputs,
                policy_outputs={"needs_maintainer_approval": "true"},
            ),
            [],
        )

        # Protected change with skipped/unapproved policy-approval fails.
        skipped_errs = evaluate_ci_gate(
            needs=_healthy_ci_needs(policy_approval_result="skipped"),
            plan_outputs=plan_outputs,
            policy_outputs={"needs_maintainer_approval": "true"},
        )
        self.assertTrue(any("policy-approval" in err for err in skipped_errs), skipped_errs)

        # Non-protected change with skipped policy-approval passes.
        self.assertEqual(
            evaluate_ci_gate(
                needs=_healthy_ci_needs(policy_approval_result="skipped"),
                plan_outputs=plan_outputs,
                policy_outputs={"needs_maintainer_approval": "false"},
            ),
            [],
        )

        # Failed policy-gate always blocks ci-gate.
        failed_needs = _healthy_ci_needs(policy_approval_result="skipped")
        failed_needs["policy-gate"] = {"result": "failure"}
        failed_errs = evaluate_ci_gate(
            needs=failed_needs,
            plan_outputs=plan_outputs,
            policy_outputs={"needs_maintainer_approval": "false"},
        )
        self.assertTrue(any("policy-gate" in err for err in failed_errs), failed_errs)


if __name__ == "__main__":
    unittest.main()
