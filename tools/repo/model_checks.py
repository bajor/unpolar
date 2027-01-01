"""Pinned DecisionKit model, artifact, and DEC-01 conformance verification (Task 072a, MODEL-04/05/08, DEC-01/02, TOK-01)."""

from __future__ import annotations

import argparse
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .behavioral_coverage import _resolve_pinned_repo_dir
from .bundled_models import (
    BUNDLED_MODELS_LOCK_REL,
    DEFAULT_STAGED_DIR_REL,
    BundledModelProfileSpec,
    BundledModelsLock,
    fetch_bundled_models,
    load_bundled_models_lock,
)
from .perf_validators import BUDGETS_REL, LEDGER_REL
from .pins import DECISIONKIT_IDENTITY, DecisionKitPinSpec, check_pins

VALID_PROFILES: tuple[str, ...] = ("ios-decision", "macos-decision")


@dataclass(frozen=True)
class ModelCheckResult:
    """Structured outcome for check-models, check-artifact, or check-conformance."""

    gate: str
    errors: tuple[str, ...]
    profiles_checked: tuple[str, ...]
    summary: str

    @property
    def ok(self) -> bool:
        return not self.errors


@dataclass(frozen=True)
class PinnedDecisionTools:
    """Resolved pinned DecisionKit CLI binaries and contract directory for the pinned revision."""

    decisions_bin: Path
    reference_bin: Path | None
    contract_dir: Path


def _resolve_pinned_checkout(
    root: Path,
    dk_pin: DecisionKitPinSpec,
    override: Path | None = None,
) -> tuple[Path | None, list[str]]:
    overrides = {DECISIONKIT_IDENTITY: override} if override is not None else {}
    repo_dir = _resolve_pinned_repo_dir(
        root,
        DECISIONKIT_IDENTITY,
        dk_pin.location,
        overrides,
        revision=dk_pin.revision,
    )
    if repo_dir is None:
        return None, [
            f"MODEL-08: pinned DecisionKit repository '{DECISIONKIT_IDENTITY}' at {dk_pin.tag} "
            f"({dk_pin.revision[:12]}) is not available locally"
        ]
    chk = subprocess.run(
        ["git", "-C", str(repo_dir), "cat-file", "-e", f"{dk_pin.revision}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if chk.returncode != 0:
        return None, [
            f"MODEL-08: repository '{repo_dir}' does not contain pinned DecisionKit commit '{dk_pin.revision}'"
        ]
    return repo_dir, []


def _materialize_pinned_worktree(repo_dir: Path, revision: str) -> tuple[Path | None, list[str]]:
    """Materialize a read-only checkout of the exact pinned DecisionKit commit in a cache directory."""
    cache_root = Path(
        os.environ.get(
            "UNPOLAR_DECISIONKIT_TOOLS_CACHE",
            str(Path.home() / ".cache" / "unpolar" / "decisionkit-tools"),
        )
    )
    checkout_dir = cache_root / f"rev-{revision[:16]}"
    stamp = checkout_dir / ".pinned-commit"
    if stamp.is_file() and stamp.read_text(encoding="utf-8").strip() == revision:
        return checkout_dir, []
    cache_root.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix=f".rev-{revision[:12]}-", dir=cache_root))
    try:
        archive = subprocess.run(
            ["git", "-C", str(repo_dir), "archive", "--format=tar", revision],
            capture_output=True,
            check=False,
        )
        if archive.returncode != 0:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            detail = archive.stderr.decode("utf-8", errors="replace").strip()
            return None, [f"MODEL-08: git archive failed for DecisionKit {revision[:12]}: {detail}"]
        extract = subprocess.run(
            ["tar", "-xf", "-", "-C", str(tmp_dir)],
            input=archive.stdout,
            capture_output=True,
            check=False,
        )
        if extract.returncode != 0:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            detail = extract.stderr.decode("utf-8", errors="replace").strip()
            return None, [f"MODEL-08: tar extract failed for DecisionKit {revision[:12]}: {detail}"]
        (tmp_dir / ".pinned-commit").write_text(f"{revision}\n", encoding="utf-8")
        if checkout_dir.exists():
            shutil.rmtree(checkout_dir, ignore_errors=True)
        os.replace(tmp_dir, checkout_dir)
        return checkout_dir, []
    except OSError as exc:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return None, [f"MODEL-08: failed to materialize pinned DecisionKit checkout: {exc}"]


def _build_pinned_decision_tools(
    root: Path,
    dk_pin: DecisionKitPinSpec,
    *,
    inference_repo: Path | None = None,
    decisions_bin: Path | None = None,
    reference_bin: Path | None = None,
    contract_dir: Path | None = None,
) -> tuple[PinnedDecisionTools | None, list[str]]:
    if decisions_bin is not None and contract_dir is not None:
        if not decisions_bin.is_file():
            return None, [f"MODEL-08: missing --decisions-bin '{decisions_bin}'"]
        if not contract_dir.is_dir():
            return None, [f"MODEL-08: missing --contract-dir '{contract_dir}'"]
        return PinnedDecisionTools(decisions_bin, reference_bin, contract_dir), []

    repo_dir, repo_errs = _resolve_pinned_checkout(root, dk_pin, override=inference_repo)
    if repo_errs or repo_dir is None:
        return None, repo_errs

    checkout_dir, mat_errs = _materialize_pinned_worktree(repo_dir, dk_pin.revision)
    if mat_errs or checkout_dir is None:
        return None, mat_errs

    resolved_contract = contract_dir if contract_dir is not None else (checkout_dir / "contract")
    if not resolved_contract.is_dir():
        return None, [f"MODEL-08: pinned DecisionKit checkout missing contract/ at '{resolved_contract}'"]
    if decisions_bin is not None:
        return PinnedDecisionTools(decisions_bin, reference_bin, resolved_contract), []

    if sys.platform != "darwin" or shutil.which("swift") is None:
        return None, ["MODEL-08: building pinned DecisionKit 'decisions' CLI requires macOS with Swift toolchain"]

    for product in ("decisions", "decisions-reference"):
        build_proc = subprocess.run(
            ["swift", "build", "--disable-keychain", "--product", product],
            cwd=checkout_dir,
            capture_output=True,
            text=True,
            check=False,
        )
        if build_proc.returncode != 0:
            detail = (build_proc.stderr or build_proc.stdout).strip()[-600:]
            return None, [f"MODEL-08: failed building pinned DecisionKit '{product}': {detail}"]

    bin_proc = subprocess.run(
        ["swift", "build", "--disable-keychain", "--show-bin-path"],
        cwd=checkout_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    if bin_proc.returncode != 0:
        return None, ["MODEL-08: failed locating pinned DecisionKit build bin path"]
    bin_dir = Path(bin_proc.stdout.strip())
    dec_path = bin_dir / "decisions"
    ref_path = reference_bin if reference_bin is not None else (bin_dir / "decisions-reference")
    if not dec_path.is_file():
        return None, [f"MODEL-08: pinned DecisionKit binary missing at '{dec_path}'"]
    return PinnedDecisionTools(dec_path, ref_path if ref_path.is_file() else None, resolved_contract), []


def _check_budget_04_parity(root: Path, contract_dir: Path) -> list[str]:
    """Verify product budgets YAML BUDGET-04 bounds match pinned DecisionKit contract/profiles.yaml."""
    budgets_path = root / BUDGETS_REL
    profiles_path = contract_dir / "profiles.yaml"
    if not budgets_path.is_file() or not profiles_path.is_file():
        return []
    try:
        budgets = yaml.safe_load(budgets_path.read_text(encoding="utf-8"))
        profiles_doc = yaml.safe_load(profiles_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        return [f"BUDGET-04: failed parsing budgets/profiles YAML ({exc})"]
    if not isinstance(budgets, dict) or not isinstance(profiles_doc, dict):
        return ["BUDGET-04: budgets.yaml and contract/profiles.yaml must be YAML mappings"]

    errors: list[str] = []
    prod_min_post = budgets.get("filter_limits", {}).get("min_post_token_allowance")
    profiles = profiles_doc.get("profiles", {})
    ledger_path = root / LEDGER_REL
    ledger_doc: dict[str, Any] | None = None
    if ledger_path.is_file():
        try:
            loaded_ledger = yaml.safe_load(ledger_path.read_text(encoding="utf-8"))
            if isinstance(loaded_ledger, dict):
                ledger_doc = loaded_ledger
        except (OSError, yaml.YAMLError) as exc:
            errors.append(f"PERF-03: failed parsing {LEDGER_REL.as_posix()} ({exc})")
    ledger_profiles = ledger_doc.get("profiles", {}) if isinstance(ledger_doc, dict) else {}

    for profile_id in VALID_PROFILES:
        prof = profiles.get(profile_id, {}) if isinstance(profiles, dict) else {}
        eng_min_post = prof.get("min_post_token_allowance")
        if isinstance(prod_min_post, int) and isinstance(eng_min_post, int) and prod_min_post != eng_min_post:
            errors.append(
                f"BUDGET-04: {BUDGETS_REL.as_posix()} filter_limits.min_post_token_allowance ({prod_min_post}) "
                f"differs from pinned contract/profiles.yaml {profile_id} ({eng_min_post})"
            )
        errors.extend(_check_profile_ledger_contract_parity(profile_id, prof, ledger_profiles))
    return errors


def _check_profile_ledger_contract_parity(
    profile_id: str,
    contract_profile: Any,
    ledger_profiles: Any,
) -> list[str]:
    """Verify memory ledger decision-engine charge matches pinned contract/profiles.yaml (PERF-03)."""
    if not isinstance(contract_profile, dict) or not isinstance(ledger_profiles, dict):
        return []
    lprof = ledger_profiles.get(profile_id)
    if not isinstance(lprof, dict):
        return []
    entries = lprof.get("entries")
    if not isinstance(entries, list):
        return []
    eng_entry = next(
        (e for e in entries if isinstance(e, dict) and str(e.get("id", "")).strip() == "decision-engine"),
        None,
    )
    if eng_entry is None:
        return [f"PERF-03: {LEDGER_REL.as_posix()} profiles.{profile_id} missing 'decision-engine' entry"]
    errors: list[str] = []
    peak_spec = contract_profile.get("engine_peak_mib")
    if isinstance(peak_spec, dict):
        peak_val = peak_spec.get("value")
        ledger_sum_mib = peak_spec.get("ledger_sum_mib")
        expected_mib = peak_val if isinstance(peak_val, (int, float)) else ledger_sum_mib
        if isinstance(expected_mib, (int, float)):
            expected_bytes = int(round(float(expected_mib) * 1_048_576))
            actual_bytes = eng_entry.get("max_bytes")
            if actual_bytes is None:
                actual_bytes = eng_entry.get("ledger_sum_bytes")
            if actual_bytes != expected_bytes:
                errors.append(
                    f"PERF-03: {LEDGER_REL.as_posix()} {profile_id}.decision-engine bytes ({actual_bytes}) "
                    f"differ from pinned contract/profiles.yaml ({expected_bytes} B = {expected_mib} MiB)"
                )
    inc_spec = contract_profile.get("engine_load_increment_bytes")
    if isinstance(inc_spec, dict) and isinstance(inc_spec.get("value"), int):
        expected_inc = int(inc_spec["value"])
        actual_inc = eng_entry.get("incremental_load_reservation_bytes")
        if actual_inc != expected_inc:
            errors.append(
                f"PERF-03: {LEDGER_REL.as_posix()} {profile_id}.decision-engine.incremental_load_reservation_bytes "
                f"({actual_inc}) differs from pinned contract/profiles.yaml ({expected_inc})"
            )
    return errors


def _validate_contained_rel_path(base_dir: Path, rel: str, *, label: str) -> tuple[Path | None, list[str]]:
    """Reject absolute paths, parent traversals, and symlinks escaping base_dir before touching disk."""
    if not rel or rel.startswith("/") or "\\" in rel:
        return None, [f"MODEL-04: unsafe {label} path '{rel}' (must be relative POSIX path)"]
    parts = Path(rel).parts
    if not parts or any(part in ("", ".", "..") for part in parts):
        return None, [f"MODEL-04: unsafe {label} path '{rel}' (forbidden traversal segment)"]
    base_resolved = base_dir.resolve()
    candidate = base_dir / rel
    try:
        resolved = candidate.resolve()
    except OSError as exc:
        return None, [f"MODEL-04: cannot resolve {label} path '{rel}': {exc}"]
    if not resolved.is_relative_to(base_resolved):
        return None, [f"MODEL-04: {label} path '{rel}' escapes candidate root"]
    return candidate, []


def _stage_clean_manifest_dir(manifest_path: Path, tmp_dir: Path) -> tuple[Path, list[str]]:
    """Stage manifest + its declared blobs into a clean dir using zero-copy hardlinks after containment checks."""
    try:
        doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return manifest_path, [f"MODEL-04: failed parsing release manifest '{manifest_path}': {exc}"]
    blobs = doc.get("blobs") if isinstance(doc, dict) else None
    if not isinstance(blobs, list):
        return manifest_path, []

    src_dir = manifest_path.parent
    tmp_resolved = tmp_dir.resolve()
    planned_copies: list[tuple[Path, Path]] = []
    errors: list[str] = []

    for blob in blobs:
        if not isinstance(blob, dict) or not isinstance(blob.get("path"), str):
            continue
        rel = blob["path"]
        src_blob, path_errs = _validate_contained_rel_path(src_dir, rel, label="blob")
        if path_errs or src_blob is None:
            errors.extend(path_errs)
            continue
        dst_blob = tmp_dir / rel
        if not dst_blob.resolve().is_relative_to(tmp_resolved):
            errors.append(f"MODEL-04: blob destination '{rel}' escapes staging root")
            continue
        if src_blob.is_file():
            planned_copies.append((src_blob, dst_blob))
    if errors:
        return manifest_path, errors

    staged_manifest = tmp_dir / manifest_path.name
    try:
        os.link(manifest_path, staged_manifest)
    except OSError:
        shutil.copy2(manifest_path, staged_manifest)

    for src_blob, dst_blob in planned_copies:
        dst_blob.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(src_blob, dst_blob)
        except OSError:
            shutil.copy2(src_blob, dst_blob)
    return staged_manifest, []


def _run_decisions_check_for_profile(
    tools: PinnedDecisionTools,
    *,
    profile: str,
    manifest_path: Path,
    derivation_record_path: Path | None = None,
    manifest_only: bool = False,
) -> list[str]:
    if not manifest_path.is_file():
        return [f"MODEL-04: missing release manifest '{manifest_path}' for profile '{profile}'"]

    with tempfile.TemporaryDirectory(prefix=f"unpolar-check-{profile}-") as td:
        effective_manifest = manifest_path
        if (manifest_path.parent / "BundledModelManifest.json").is_file():
            effective_manifest, stage_errs = _stage_clean_manifest_dir(manifest_path, Path(td))
            if stage_errs:
                return stage_errs

        cmd = [
            str(tools.decisions_bin),
            "check",
            "--manifest",
            str(effective_manifest),
            "--profile",
            profile,
            "--contract-dir",
            str(tools.contract_dir),
        ]
        if tools.reference_bin is not None:
            cmd.extend(["--reference-bin", str(tools.reference_bin)])
        if derivation_record_path is not None and derivation_record_path.is_file():
            cmd.extend(["--derivation-record", str(derivation_record_path)])
        if manifest_only:
            cmd.append("--manifest-only")

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()[-800:]
            return [
                f"MODEL-04/DEC-02: pinned 'decisions check' failed for '{profile}' (exit {proc.returncode}): {detail}"
            ]
        return []


def _resolve_profile_manifest(
    spec: BundledModelProfileSpec,
    *,
    staged_root: Path,
    payload_dir: Path | None = None,
) -> tuple[Path, Path | None]:
    base_dir = payload_dir if payload_dir is not None else (staged_root / spec.profile)
    manifest_path = base_dir / spec.manifest_filename
    if not manifest_path.is_file() and payload_dir is not None:
        candidates = sorted(payload_dir.glob("*.release.json"))
        if len(candidates) == 1:
            manifest_path = candidates[0]
    deriv_path = (base_dir / spec.derivation_record_filename) if spec.derivation_record_filename else None
    return manifest_path, deriv_path


def _prepare_lock_and_pin(
    root: Path,
    *,
    lock_path: Path | None = None,
    inference_repo: Path | None = None,
) -> tuple[BundledModelsLock | None, DecisionKitPinSpec | None, list[str]]:
    pin_res = check_pins(root, inference_repo=inference_repo)
    if not pin_res.ok:
        return None, None, list(pin_res.errors)
    if pin_res.decision_kit_pin is None:
        return None, None, ["MODEL-08: DecisionKit is not pinned in the SwiftPM resolved pin file"]
    resolved_lock = lock_path or (root / BUNDLED_MODELS_LOCK_REL)
    lock, lock_errs = load_bundled_models_lock(resolved_lock)
    if lock_errs or lock is None:
        return None, pin_res.decision_kit_pin, lock_errs
    if lock.contract_version != pin_res.decision_kit_pin.contract_version:
        return (
            None,
            pin_res.decision_kit_pin,
            [
                f"MODEL-08: bundled-models.lock.json contract_version ({lock.contract_version}) differs from "
                f"pinned DecisionKit {pin_res.decision_kit_pin.tag} "
                f"(contract_version={pin_res.decision_kit_pin.contract_version})"
            ],
        )
    return lock, pin_res.decision_kit_pin, []


def check_models(
    root: Path,
    *,
    profile: str = "all",
    staged_dir: Path | None = None,
    lock_path: Path | None = None,
    inference_repo: Path | None = None,
    decisions_bin: Path | None = None,
    reference_bin: Path | None = None,
    contract_dir: Path | None = None,
    manifest_only: bool = False,
    skip_fetch: bool = False,
) -> ModelCheckResult:
    """Run pinned DecisionKit `decisions check` on bundled defaults (MODEL-04, MODEL-08, DEC-02, BUDGET-04)."""
    lock, dk_pin, prep_errs = _prepare_lock_and_pin(root, lock_path=lock_path, inference_repo=inference_repo)
    if prep_errs or lock is None or dk_pin is None:
        return ModelCheckResult("MODEL-04/MODEL-08", tuple(prep_errs), (), "")

    selected = lock.profiles if profile == "all" else tuple(p for p in lock.profiles if p.profile == profile)
    if not selected:
        return ModelCheckResult("MODEL-04/MODEL-08", (f"MODEL-04: unknown profile '{profile}'",), (), "")

    resolved_staged = (staged_dir or (root / DEFAULT_STAGED_DIR_REL)).resolve()
    if not skip_fetch:
        _, fetch_errs = fetch_bundled_models(
            root,
            lock_path=lock_path,
            profile=profile,
            out_dir=resolved_staged,
        )
        if fetch_errs:
            return ModelCheckResult("MODEL-04/MODEL-08", tuple(fetch_errs), (), "")

    tools, tool_errs = _build_pinned_decision_tools(
        root,
        dk_pin,
        inference_repo=inference_repo,
        decisions_bin=decisions_bin,
        reference_bin=reference_bin,
        contract_dir=contract_dir,
    )
    if tool_errs or tools is None:
        return ModelCheckResult("MODEL-04/MODEL-08", tuple(tool_errs), (), "")

    errors = _check_budget_04_parity(root, tools.contract_dir)
    checked_profiles: list[str] = []
    for spec in selected:
        manifest_path, deriv_path = _resolve_profile_manifest(spec, staged_root=resolved_staged)
        prof_errs = _run_decisions_check_for_profile(
            tools,
            profile=spec.profile,
            manifest_path=manifest_path,
            derivation_record_path=deriv_path,
            manifest_only=manifest_only,
        )
        errors.extend(prof_errs)
        checked_profiles.append(spec.profile)

    if errors:
        return ModelCheckResult("MODEL-04/MODEL-08", tuple(errors), tuple(checked_profiles), "")
    return ModelCheckResult(
        gate="MODEL-04/MODEL-08",
        errors=(),
        profiles_checked=tuple(checked_profiles),
        summary=(f"MODEL-04/MODEL-08/DEC-02: OK (DecisionKit={dk_pin.tag}, profiles={','.join(checked_profiles)})"),
    )


def check_artifact(
    root: Path,
    *,
    profile: str,
    payload: Path | None = None,
    staged_dir: Path | None = None,
    lock_path: Path | None = None,
    inference_repo: Path | None = None,
    decisions_bin: Path | None = None,
    reference_bin: Path | None = None,
    contract_dir: Path | None = None,
    manifest_only: bool = False,
) -> ModelCheckResult:
    """Validate one profile artifact via pinned DecisionKit `decisions check` (MODEL-05, TOK-01)."""
    if profile not in VALID_PROFILES:
        return ModelCheckResult(
            "MODEL-05/TOK-01",
            (f"MODEL-05: PROFILE must be one of {list(VALID_PROFILES)} (got '{profile}')",),
            (),
            "",
        )
    lock, dk_pin, prep_errs = _prepare_lock_and_pin(root, lock_path=lock_path, inference_repo=inference_repo)
    if prep_errs or lock is None or dk_pin is None:
        return ModelCheckResult("MODEL-05/TOK-01", tuple(prep_errs), (), "")

    spec = lock.by_profile()[profile]
    resolved_staged = (staged_dir or (root / DEFAULT_STAGED_DIR_REL)).resolve()
    if payload is None:
        _, fetch_errs = fetch_bundled_models(
            root,
            lock_path=lock_path,
            profile=profile,
            out_dir=resolved_staged,
        )
        if fetch_errs:
            return ModelCheckResult("MODEL-05/TOK-01", tuple(fetch_errs), (), "")

    tools, tool_errs = _build_pinned_decision_tools(
        root,
        dk_pin,
        inference_repo=inference_repo,
        decisions_bin=decisions_bin,
        reference_bin=reference_bin,
        contract_dir=contract_dir,
    )
    if tool_errs or tools is None:
        return ModelCheckResult("MODEL-05/TOK-01", tuple(tool_errs), (), "")

    manifest_path, deriv_path = _resolve_profile_manifest(spec, staged_root=resolved_staged, payload_dir=payload)
    # Keep `decisions check` as the driver on both interactive and headless macOS CI (`MODEL-05`, `TOK-01`),
    # passing Metal-free `decisions-reference` via `--reference-bin` so tokenizer & forward-pass checks always run.
    if profile == "ios-decision" and os.environ.get("CI", "").lower() == "true" and tools.reference_bin is None:
        return ModelCheckResult(
            "MODEL-05/TOK-01",
            (
                "MODEL-05/TOK-01: headless ios-decision check requires Metal-free 'decisions-reference' (--reference-bin)",
            ),
            (profile,),
            "",
        )
    errors = _run_decisions_check_for_profile(
        tools,
        profile=profile,
        manifest_path=manifest_path,
        derivation_record_path=deriv_path,
        manifest_only=manifest_only,
    )
    if errors:
        return ModelCheckResult("MODEL-05/TOK-01", tuple(errors), (profile,), "")
    return ModelCheckResult(
        gate="MODEL-05/TOK-01",
        errors=(),
        profiles_checked=(profile,),
        summary=f"MODEL-05/TOK-01: OK (profile={profile}, DecisionKit={dk_pin.tag})",
    )


def _find_free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _probe_serve_conformance(
    port: int,
    *,
    proc: subprocess.Popen[str] | None = None,
    timeout_seconds: float = 60.0,
) -> list[str]:
    deadline = time.monotonic() + timeout_seconds
    models_body: dict[str, Any] | None = None
    while time.monotonic() < deadline:
        if proc is not None and proc.poll() is not None:
            _, stderr_out = proc.communicate(timeout=5)
            detail = (stderr_out or "").strip()[-400:]
            return [f"DEC-01: pinned 'decisions serve' exited early (code {proc.returncode}): {detail}"]
        conn: http.client.HTTPConnection | None = None
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("GET", "/v1/models")
            resp = conn.getresponse()
            raw = resp.read()
            if resp.status == 200:
                models_body = json.loads(raw.decode("utf-8"))
                break
        except (OSError, http.client.HTTPException, json.JSONDecodeError):
            time.sleep(0.25)
        finally:
            if conn is not None:
                conn.close()
    if models_body is None or not isinstance(models_body.get("models"), list) or not models_body["models"]:
        return ["DEC-01: pinned 'decisions serve' did not expose /v1/models on 127.0.0.1"]

    probe_req = json.dumps(
        {
            "state": "The city council published its annual transit budget schedule today.",
            "questions": {
                "q": {
                    "type": "choice",
                    "instructions": "Is this post neutral news reporting or polarizing rhetoric?",
                    "criteria": {"a": "Neutral reporting", "b": "Polarizing rhetoric"},
                }
            },
        }
    ).encode("utf-8")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        conn.request("POST", "/v1/systemone", body=probe_req, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        raw = resp.read()
        if resp.status != 200:
            return [f"DEC-01: /v1/systemone returned HTTP {resp.status}: {raw.decode('utf-8', errors='replace')[:300]}"]
        parsed = json.loads(raw.decode("utf-8"))
        probs = parsed.get("answers", {}).get("q", {}).get("probabilities", {})
        if not isinstance(probs, dict) or len(probs) != 2:
            return [f"DEC-01: /v1/systemone returned invalid probability map: {parsed}"]
    except (OSError, http.client.HTTPException, json.JSONDecodeError) as exc:
        return [f"DEC-01: /v1/systemone conformance probe failed: {exc}"]
    finally:
        conn.close()
    return []


def check_conformance(
    root: Path,
    *,
    staged_dir: Path | None = None,
    lock_path: Path | None = None,
    inference_repo: Path | None = None,
    decisions_bin: Path | None = None,
    reference_bin: Path | None = None,
    contract_dir: Path | None = None,
    allow_smoke_only: bool = False,
    macos_reference: Path | None = None,
    ios_reference: Path | None = None,
    skip_fetch: bool = False,
) -> ModelCheckResult:
    """Run DEC-01 conformance (`decisions serve` + required `basal-selfcheck --reference`; optional `--allow-smoke-only`)."""
    lock, dk_pin, prep_errs = _prepare_lock_and_pin(root, lock_path=lock_path, inference_repo=inference_repo)
    if prep_errs or lock is None or dk_pin is None:
        return ModelCheckResult("DEC-01", tuple(prep_errs), (), "")

    resolved_staged = (staged_dir or (root / DEFAULT_STAGED_DIR_REL)).resolve()
    if not skip_fetch:
        _, fetch_errs = fetch_bundled_models(root, lock_path=lock_path, profile="all", out_dir=resolved_staged)
        if fetch_errs:
            return ModelCheckResult("DEC-01", tuple(fetch_errs), (), "")

    tools, tool_errs = _build_pinned_decision_tools(
        root,
        dk_pin,
        inference_repo=inference_repo,
        decisions_bin=decisions_bin,
        reference_bin=reference_bin,
        contract_dir=contract_dir,
    )
    if tool_errs or tools is None:
        return ModelCheckResult("DEC-01", tuple(tool_errs), (), "")

    by_profile = lock.by_profile()
    ref_overrides: dict[str, Path | None] = {
        "macos-decision": macos_reference
        or (Path(os.environ["BASAL_SELFCHECK_MACOS_REF"]) if os.environ.get("BASAL_SELFCHECK_MACOS_REF") else None),
        "ios-decision": ios_reference
        or (Path(os.environ["BASAL_SELFCHECK_IOS_REF"]) if os.environ.get("BASAL_SELFCHECK_IOS_REF") else None),
    }
    errors: list[str] = []
    all_selfcheck_passed = True
    checked_profiles: list[str] = []
    for profile_id in ("macos-decision", "ios-decision"):
        spec = by_profile.get(profile_id)
        if spec is None:
            errors.append(f"DEC-01: bundled model lock missing required profile '{profile_id}'")
            all_selfcheck_passed = False
            continue
        p_errs, p_mode = _run_conformance_for_profile(
            profile_id=profile_id,
            spec=spec,
            resolved_staged=resolved_staged,
            tools=tools,
            allow_smoke_only=allow_smoke_only,
            selfcheck_reference=ref_overrides[profile_id],
        )
        errors.extend(p_errs)
        if p_mode != "basal-selfcheck":
            all_selfcheck_passed = False
        checked_profiles.append(profile_id)

    if errors:
        return ModelCheckResult("DEC-01", tuple(errors), tuple(checked_profiles), "")
    is_complete = all_selfcheck_passed and len(checked_profiles) == 2
    selfcheck_mode = "basal-selfcheck" if is_complete else "smoke-probe"
    status_label = "OK" if is_complete else "INCOMPLETE (smoke-probe only)"
    profiles_csv = ",".join(checked_profiles)
    return ModelCheckResult(
        gate="DEC-01",
        errors=(),
        profiles_checked=tuple(checked_profiles),
        summary=f"DEC-01: {status_label} (DecisionKit={dk_pin.tag}, serve={selfcheck_mode}, profiles={profiles_csv})",
    )


def _stage_serve_dir(model_dir: Path, manifest_path: Path, tmp_root: Path) -> Path:
    """Prepare a read-only hardlink/symlink view exposing tokenizer.json for trimmed profiles like pico-t."""
    if (model_dir / "tokenizer.json").is_file():
        return model_dir
    serve_dir = tmp_root / "serve-model"
    serve_dir.mkdir(parents=True, exist_ok=True)
    for item in model_dir.iterdir():
        dst = serve_dir / item.name
        if not dst.exists():
            os.symlink(item.resolve(), dst)
    try:
        doc = json.loads(manifest_path.read_text(encoding="utf-8"))
        for prof in doc.get("profiles", []):
            tok = prof.get("tokenizer_path") if isinstance(prof, dict) else None
            if isinstance(tok, str) and (model_dir / tok).is_file() and not (serve_dir / "tokenizer.json").exists():
                os.symlink((model_dir / tok).resolve(), serve_dir / "tokenizer.json")
                break
    except (OSError, json.JSONDecodeError):
        pass
    return serve_dir


def _run_conformance_for_profile(
    *,
    profile_id: str,
    spec: BundledModelProfileSpec,
    resolved_staged: Path,
    tools: PinnedDecisionTools,
    allow_smoke_only: bool,
    selfcheck_reference: Path | None,
) -> tuple[list[str], str]:
    model_dir = resolved_staged / profile_id
    manifest_path, _ = _resolve_profile_manifest(spec, staged_root=resolved_staged)
    if not manifest_path.is_file():
        return [f"DEC-01 ({profile_id}): missing release manifest '{manifest_path}'"], "smoke-probe"
    port = _find_free_loopback_port()
    errors: list[str] = []
    selfcheck_mode = "smoke-probe"
    with tempfile.TemporaryDirectory(prefix=f"unpolar-serve-{profile_id}-") as td:
        serve_model_dir = _stage_serve_dir(model_dir, manifest_path, Path(td))
        stderr_log = Path(td) / "serve.stderr.log"
        ready_file = Path(td) / "serve.ready.json"
        serve_cmd = [
            str(tools.decisions_bin),
            "serve",
            "--model-dir",
            str(serve_model_dir),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--ready-file",
            str(ready_file),
            "--no-calibration",
        ]
        with stderr_log.open("w", encoding="utf-8") as err_fh:
            proc = subprocess.Popen(
                serve_cmd,
                stdout=subprocess.DEVNULL,
                stderr=err_fh,
                text=True,
            )
            try:
                errors.extend(_probe_serve_conformance(port, proc=proc))
                if errors:
                    stderr_tail = stderr_log.read_text(encoding="utf-8", errors="replace").strip()[-400:]
                    if stderr_tail:
                        errors.append(f"DEC-01 ({profile_id}): decisions serve stderr tail: {stderr_tail}")
                selfcheck_bin = os.environ.get("BASAL_SELFCHECK_BIN") or shutil.which("basal-selfcheck")
                if not errors and selfcheck_bin:
                    if selfcheck_reference is None or not selfcheck_reference.is_file():
                        env_var = (
                            "BASAL_SELFCHECK_MACOS_REF" if profile_id == "macos-decision" else "BASAL_SELFCHECK_IOS_REF"
                        )
                        if not allow_smoke_only:
                            errors.append(
                                f"DEC-01 ({profile_id}): basal-selfcheck requires --reference file "
                                f"(set {env_var} or pass --{'macos' if profile_id == 'macos-decision' else 'ios'}-reference; "
                                "for trimmed ios-decision pico-t generate it independently via basal-selfcheck --make-reference)"
                            )
                    else:
                        selfcheck_mode = "basal-selfcheck"
                        sc_proc = subprocess.run(
                            [
                                selfcheck_bin,
                                "--url",
                                f"http://127.0.0.1:{port}",
                                "--reference",
                                str(selfcheck_reference),
                            ],
                            capture_output=True,
                            text=True,
                            timeout=300,
                            check=False,
                        )
                        if sc_proc.returncode != 0:
                            detail = (sc_proc.stderr or sc_proc.stdout).strip()[-600:]
                            errors.append(
                                f"DEC-01 ({profile_id}): basal-selfcheck failed (exit {sc_proc.returncode}): {detail}"
                            )
                elif not errors and not allow_smoke_only:
                    errors.append(
                        f"DEC-01 ({profile_id}): basal-selfcheck is not installed (set BASAL_SELFCHECK_BIN or pass "
                        "--allow-smoke-only for incomplete smoke-probe verification)"
                    )
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

    if not errors:
        manifest_path, _ = _resolve_profile_manifest(spec, staged_root=resolved_staged)
        errors.extend(
            _run_decisions_check_for_profile(
                tools,
                profile=profile_id,
                manifest_path=manifest_path,
            )
        )
    return errors, selfcheck_mode


def _add_common_model_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--staged-dir", type=Path, default=None, help="Override staged bundled-models directory")
    parser.add_argument("--inference-repo", type=Path, default=None, help="Override pinned unpolar-inference checkout")
    parser.add_argument("--decisions-bin", type=Path, default=None, help="Override pinned decisions CLI binary")
    parser.add_argument("--reference-bin", type=Path, default=None, help="Override Metal-free decisions-reference CLI")
    parser.add_argument("--contract-dir", type=Path, default=None, help="Override pinned contract/ directory")
    parser.add_argument("--manifest-only", action="store_true", help="Run static manifest admission only")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")


def configure_check_models_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-models`."""
    parser.add_argument("--profile", choices=["all", *VALID_PROFILES], default="all")
    parser.add_argument("--skip-fetch", action="store_true", help="Skip fetching models before running check")
    _add_common_model_flags(parser)


def configure_check_artifact_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-artifact`."""
    parser.add_argument("--profile", choices=list(VALID_PROFILES), required=True)
    parser.add_argument("--payload", type=Path, default=None, help="Optional candidate artifact directory")
    _add_common_model_flags(parser)


def configure_check_conformance_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo check-conformance`."""
    parser.add_argument("--skip-fetch", action="store_true", help="Skip fetching models before running conformance")
    parser.add_argument(
        "--allow-smoke-only",
        action="store_true",
        help="Allow incomplete smoke-probe run when basal-selfcheck is not installed",
    )
    parser.add_argument(
        "--macos-reference",
        type=Path,
        default=None,
        help="Path to stock pico basal-selfcheck --reference JSON for macos-decision",
    )
    parser.add_argument(
        "--ios-reference",
        type=Path,
        default=None,
        help="Path to pico-t basal-selfcheck --reference JSON for ios-decision",
    )
    _add_common_model_flags(parser)


def _opt_path(root: Path, raw: Path | None) -> Path | None:
    if raw is None:
        return None
    return raw if raw.is_absolute() else (root / raw)


def _emit_model_result(res: ModelCheckResult, *, as_json: bool) -> int:
    if as_json:
        print(
            json.dumps(
                {
                    "gate": res.gate,
                    "ok": res.ok,
                    "profiles_checked": list(res.profiles_checked),
                    "summary": res.summary,
                    "errors": list(res.errors),
                },
                indent=2,
            )
        )
    elif res.errors:
        for err in res.errors:
            print(err, file=sys.stderr)
    else:
        print(res.summary)
    return 0 if res.ok else 1


def run_check_models_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-models`."""
    res = check_models(
        root,
        profile=args.profile,
        staged_dir=_opt_path(root, args.staged_dir),
        inference_repo=_opt_path(root, args.inference_repo),
        decisions_bin=_opt_path(root, args.decisions_bin),
        reference_bin=_opt_path(root, args.reference_bin),
        contract_dir=_opt_path(root, args.contract_dir),
        manifest_only=args.manifest_only,
        skip_fetch=args.skip_fetch,
    )
    return _emit_model_result(res, as_json=args.json)


def run_check_artifact_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-artifact`."""
    res = check_artifact(
        root,
        profile=args.profile,
        payload=_opt_path(root, args.payload),
        staged_dir=_opt_path(root, args.staged_dir),
        inference_repo=_opt_path(root, args.inference_repo),
        decisions_bin=_opt_path(root, args.decisions_bin),
        reference_bin=_opt_path(root, args.reference_bin),
        contract_dir=_opt_path(root, args.contract_dir),
        manifest_only=args.manifest_only,
    )
    return _emit_model_result(res, as_json=args.json)


def run_check_conformance_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute `tools/repo check-conformance`."""
    res = check_conformance(
        root,
        staged_dir=_opt_path(root, args.staged_dir),
        inference_repo=_opt_path(root, args.inference_repo),
        decisions_bin=_opt_path(root, args.decisions_bin),
        reference_bin=_opt_path(root, args.reference_bin),
        contract_dir=_opt_path(root, args.contract_dir),
        allow_smoke_only=args.allow_smoke_only,
        macos_reference=_opt_path(root, args.macos_reference),
        ios_reference=_opt_path(root, args.ios_reference),
        skip_fetch=args.skip_fetch,
    )
    return _emit_model_result(res, as_json=args.json)
