"""macOS @e2e-dev/desktop qualification, hardened-runtime verification, and spec runner (SMK-02, task 041c)."""

from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import sys
import uuid
from collections.abc import Callable
from pathlib import Path

from .apple_verify import resolve_apple_build_root
from .perf_runner import _resolve_development_team

MACOS_CONTAINER_TMP_REL = Path("Library/Containers/app.unpolar.macos/Data/tmp")
MACOS_SANDBOX_PREFIX = "unpolar-e2e-macos-"
MACOS_DEBUG_FIXTURE_MARKER_REL = Path(
    "Contents/PlugIns/UnpolarSafariExtension.appex/Contents/Resources/fixture-canary.js"
)
E2E_CONFIG_REL = "e2e.config.ts"
DEFAULT_CACHE_DIR = ".e2e/cache"
E2E_DOCTOR_TIMEOUT_SECS = 120
E2E_RUN_TIMEOUT_SECS = 900


def _macos_gui_session_state(
    root: Path,
    run_subprocess: Callable[..., subprocess.CompletedProcess[str]],
) -> str:
    """Return 'unlocked', 'locked', or 'unknown' for the local macOS GUI console session."""
    proc = run_subprocess(["ioreg", "-n", "Root", "-d1", "-a"], cwd=root, env=dict(os.environ), timeout=10)
    if proc.returncode != 0 or not proc.stdout:
        return "unknown"
    try:
        data = plistlib.loads(proc.stdout.encode("utf-8", errors="ignore"))
    except (plistlib.InvalidFileException, ValueError):
        return "unknown"
    entries = data.get("IOConsoleUsers") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        return "unknown"
    console_entries = [entry for entry in entries if isinstance(entry, dict)]
    on_console = [entry for entry in console_entries if entry.get("kCGSSessionOnConsoleKey") is True]
    if len(on_console) != 1:
        return "unknown"
    active = on_console[0]
    if active.get("CGSSessionScreenIsLocked") is True:
        return "locked"
    if active.get("kCGSessionLoginDoneKey") is False:
        return "locked"
    if active.get("kCGSessionLoginDoneKey") is True or active.get("CGSSessionScreenIsLocked") is False:
        return "unlocked"
    return "unknown"


def _macos_e2e_derived_data(root: Path, *, derived_data: Path | None = None) -> Path:
    if derived_data is not None:
        return derived_data
    return resolve_apple_build_root(root).parent / "e2e-macos-hardened"


def _verify_macos_app_hardened_runtime(
    root: Path,
    app_path: Path,
    run_subprocess: Callable[..., subprocess.CompletedProcess[str]],
) -> tuple[str | None, str | None]:
    """Verify the exact macOS Debug bundle under test is validly signed with Hardened Runtime enabled."""
    verify_proc = run_subprocess(
        ["codesign", "--verify", "--deep", "--strict", str(app_path)],
        cwd=root,
        env=dict(os.environ),
        timeout=60,
    )
    if verify_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (verify_proc.stdout, verify_proc.stderr) if part.strip())
        return (
            None,
            f"SMK-02: UnpolarMacOS bundle signature verification failed (exit {verify_proc.returncode}):\n{detail}",
        )

    display_proc = run_subprocess(
        ["codesign", "-dv", "--verbose=4", str(app_path)],
        cwd=root,
        env=dict(os.environ),
        timeout=30,
    )
    if display_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (display_proc.stdout, display_proc.stderr) if part.strip())
        return (
            None,
            f"SMK-02: codesign metadata inspection failed (exit {display_proc.returncode}):\n{detail}",
        )

    combined = f"{display_proc.stdout}\n{display_proc.stderr}"
    lines = [line.strip() for line in combined.splitlines()]
    flags_line = next((line for line in lines if "CodeDirectory " in line), "")
    sig_line = next((line for line in lines if line.startswith("Signature=")), "")
    sig_value = sig_line.split("=", 1)[1].strip() if "=" in sig_line else ""
    has_authority = any(line.startswith("Authority=") and len(line) > len("Authority=") for line in lines)
    has_sig_size = any(line.startswith("Signature size=") for line in lines)
    has_runtime = "flags=" in flags_line and "runtime" in flags_line.split("flags=", 1)[1].split(" ", 1)[0]
    if not has_runtime:
        return (
            None,
            "SMK-02: UnpolarMacOS Debug bundle lacks the Hardened Runtime flag ('runtime' in CodeDirectory flags); "
            f"observed '{flags_line or 'missing CodeDirectory'}'. Build with ENABLE_HARDENED_RUNTIME=YES rather than "
            "qualifying a non-hardened bundle.",
        )
    if has_authority or has_sig_size:
        sig_label = "signed"
    elif sig_value == "adhoc":
        sig_label = "adhoc"
    else:
        return None, "SMK-02: UnpolarMacOS Debug bundle is missing a valid code signature"
    fixture_marker = app_path / MACOS_DEBUG_FIXTURE_MARKER_REL
    if not fixture_marker.is_file():
        return (
            None,
            "SMK-02: UnpolarMacOS bundle is not a fixture-isolated Debug build "
            f"(missing sealed '{MACOS_DEBUG_FIXTURE_MARKER_REL}'); refusing to drive a Release or "
            "non-fixture app that could read or mutate real user data.",
        )
    macos_bin_dir = app_path / "Contents" / "MacOS"
    host_binaries = (
        [p for p in sorted(macos_bin_dir.iterdir()) if p.is_file() and p.name in {"Unpolar", "Unpolar.debug.dylib"}]
        if macos_bin_dir.is_dir()
        else []
    )
    has_host_fixture_isolation = False
    for bin_path in host_binaries:
        try:
            raw = bin_path.read_bytes()
        except OSError:
            continue
        if b"--unpolar-app-group-sandbox-subdir=" in raw and b"--unpolar-fixture-mode" in raw:
            has_host_fixture_isolation = True
            break
    if not has_host_fixture_isolation:
        return (
            None,
            "SMK-02: UnpolarMacOS host binary lacks compiled #if DEBUG fixture sandbox isolation "
            "('--unpolar-fixture-mode' / '--unpolar-app-group-sandbox-subdir='); refusing to launch.",
        )
    return f"signature={sig_label}, hardened_runtime=yes, fixture_debug=yes", None


def _cleanup_macos_sandbox_subdir(sandbox_subdir: str, *, container_tmp: Path | None = None) -> str | None:
    if not sandbox_subdir.startswith(MACOS_SANDBOX_PREFIX) or "/" in sandbox_subdir or ".." in sandbox_subdir:
        return f"SMK-02: refusing to clean invalid macOS sandbox subdir '{sandbox_subdir}'"
    base_tmp = container_tmp if container_tmp is not None else (Path.home() / MACOS_CONTAINER_TMP_REL)
    target = base_tmp / sandbox_subdir
    try:
        if target.is_symlink():
            return f"SMK-02: refusing to clean unexpected symlink sandbox subdir '{sandbox_subdir}'"
        if not target.exists():
            return None
        shutil.rmtree(target)
    except FileNotFoundError:
        return None
    except OSError as exc:
        return (
            f"SMK-02: failed to inspect or remove macOS E2E fixture sandbox '{sandbox_subdir}' "
            f"in app container tmp ({exc.strerror or exc}); fixture Sensitive/ files may remain"
        )
    return None


def _macos_spec_env(spec_rel: str, base_env: dict[str, str]) -> dict[str, str]:
    env = dict(base_env)
    suffix = uuid.uuid4().hex[:8]
    env["UNPOLAR_E2E_MACOS_LANGUAGE"] = "en"
    if "live-catalog" in Path(spec_rel).name:
        env["UNPOLAR_E2E_MACOS_CATALOG_MODE"] = "live"
        env["UNPOLAR_E2E_MACOS_ACCEPT_CONSENT"] = "1"
        env["UNPOLAR_E2E_MACOS_SAFARI_ACCESS"] = "x:granted,instagram:granted"
        env["UNPOLAR_E2E_MACOS_CLEANUP_ON_DONE"] = "1"
        env["UNPOLAR_E2E_MACOS_SEED_TUNING_STATS"] = "0"
        env.pop("UNPOLAR_E2E_MACOS_SAFARI_STATES", None)
        env["UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR"] = f"{MACOS_SANDBOX_PREFIX}live-{suffix}"
    else:
        env["UNPOLAR_E2E_MACOS_CATALOG_MODE"] = "fixture"
        env["UNPOLAR_E2E_MACOS_ACCEPT_CONSENT"] = "0"
        env.pop("UNPOLAR_E2E_MACOS_SAFARI_ACCESS", None)
        env["UNPOLAR_E2E_MACOS_CLEANUP_ON_DONE"] = "0"
        env["UNPOLAR_E2E_MACOS_SEED_TUNING_STATS"] = "1"
        env["UNPOLAR_E2E_MACOS_SAFARI_STATES"] = "disabled,enabled"
        env["UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR"] = f"{MACOS_SANDBOX_PREFIX}shell-{suffix}"
    return env


def run_e2e_macos_impl(
    root: Path,
    *,
    build_app_fn: Callable[..., tuple[Path | None, list[str]]],
    resolve_e2e_cmd_fn: Callable[[Path], tuple[list[str] | None, str | None]],
    run_subprocess_fn: Callable[..., subprocess.CompletedProcess[str]],
    app_path_override: str | None = None,
    cache_dir: str | None = None,
    skip_build: bool = False,
    doctor_only: bool = False,
    derived_data: Path | None = None,
    spec_paths: list[str] | None = None,
    e2e_cmd_override: list[str] | None = None,
    allow_ambient_app_override: bool = True,
    gui_session_state_check: Callable[[Path], str] | None = None,
    bundle_verify_check: Callable[[Path, Path], tuple[str | None, str | None]] | None = None,
    sandbox_cleanup_fn: Callable[[str], str | None] | None = None,
) -> tuple[int, str]:
    """Run unlocked-GUI + hardened-runtime + AX doctor preflight, build UnpolarMacOS, and run macOS specs."""
    if sys.platform != "darwin":
        return 1, "SMK-02: make check-e2e-macos requires macOS (Darwin) with Xcode and Accessibility permission"
    if not (root / E2E_CONFIG_REL).is_file():
        return 1, f"SMK-02: missing '{E2E_CONFIG_REL}' at repository root"

    e2e_cmd = e2e_cmd_override
    if e2e_cmd is None:
        rex_offload = root / "tools" / "rex-offload"
        if rex_offload.is_file():
            preflight = run_subprocess_fn(
                [sys.executable, str(rex_offload), "--mac-preflight"],
                cwd=root,
                env=dict(os.environ),
                timeout=60,
            )
            if preflight.returncode != 0:
                detail = "\n".join(part.strip() for part in (preflight.stdout, preflight.stderr) if part.strip())
                return preflight.returncode, f"SMK-02: mac-preflight failed:\n{detail}"
        e2e_cmd, bin_err = resolve_e2e_cmd_fn(root)
        if bin_err is not None or e2e_cmd is None:
            return 1, bin_err or "SMK-02: missing e2e CLI"

    gui_state = (
        gui_session_state_check(root)
        if gui_session_state_check is not None
        else _macos_gui_session_state(root, run_subprocess_fn)
    )
    if gui_state == "locked":
        return (
            2,
            "SMK-02: macOS GUI session is screen-locked; @e2e-dev/desktop cannot read windows through "
            "the macOS Accessibility API while locked.\n"
            "Action: unlock the Mac display, confirm System Settings > Privacy & Security > Accessibility "
            "allows the host app starting e2e, and re-run 'make check-e2e-macos'.",
        )
    if gui_state != "unlocked":
        return (
            2,
            f"SMK-02: could not verify an unlocked macOS GUI console session (state={gui_state}); "
            "@e2e-dev/desktop requires a verified unlocked desktop session.\n"
            "Action: run 'make check-e2e-macos' from an unlocked macOS GUI session (not a headless/sandboxed "
            "shell where ioreg console state is unavailable) and allow Accessibility permission.",
        )

    specs = spec_paths or sorted(
        p.relative_to(root).as_posix() for p in (root / "tests" / "e2e" / "macos").glob("*.e2e.ts")
    )
    if not specs:
        return 1, "SMK-02: no macOS E2E specs found under tests/e2e/macos/*.e2e.ts"

    app_path, prep_errs = _resolve_macos_app(
        root,
        build_app_fn=build_app_fn,
        app_path_override=app_path_override,
        skip_build=skip_build,
        derived_data=derived_data,
        allow_ambient_app_override=allow_ambient_app_override,
    )
    if prep_errs or app_path is None:
        return 1, "\n".join(prep_errs or ["SMK-02: failed to prepare UnpolarMacOS target"])

    bundle_qual, bundle_err = (
        bundle_verify_check(root, app_path)
        if bundle_verify_check is not None
        else _verify_macos_app_hardened_runtime(root, app_path, run_subprocess_fn)
    )
    if bundle_err is not None or bundle_qual is None:
        return 2, bundle_err or "SMK-02: failed to verify UnpolarMacOS hardened-runtime bundle"

    effective_cache = (cache_dir or os.environ.get("E2E_CACHE_DIR") or DEFAULT_CACHE_DIR).strip() or DEFAULT_CACHE_DIR
    env = dict(os.environ)
    env["E2E_TELEMETRY_DISABLED"] = "1"
    env["UNPOLAR_E2E_MACOS_APP_PATH"] = str(app_path)
    env["E2E_CACHE_DIR"] = effective_cache

    doctor_proc = run_subprocess_fn(
        [*e2e_cmd, "doctor", "--target", "macos"], cwd=root, env=env, timeout=E2E_DOCTOR_TIMEOUT_SECS
    )
    if doctor_proc.returncode != 0:
        detail = "\n".join(part.strip() for part in (doctor_proc.stdout, doctor_proc.stderr) if part.strip())
        return (
            doctor_proc.returncode or 2,
            f"SMK-02: npx e2e doctor preflight failed for macOS target (exit {doctor_proc.returncode}):\n{detail}\n"
            "Action: unlock the Mac GUI session, allow the host app in System Settings > Privacy & Security > "
            "Accessibility, run 'pnpm install --frozen-lockfile', and re-run 'make check-e2e-macos'.",
        )
    if doctor_only:
        return 0, f"SMK-02: npx e2e doctor OK (target=macos, app={app_path.name}, {bundle_qual})"

    print(f"SMK-02: running macOS npx e2e suite ({len(specs)} spec file(s), cache={effective_cache}, {bundle_qual})")
    cleanup_fn = sandbox_cleanup_fn or _cleanup_macos_sandbox_subdir
    for spec in specs:
        spec_env = _macos_spec_env(spec, env)
        sandbox_subdir = spec_env["UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR"]
        spec_stem = Path(spec).name.removesuffix(".e2e.ts").removesuffix(".ts")
        run_cmd = [
            *e2e_cmd,
            "run",
            "--target",
            "macos",
            "--output",
            f".e2e/macos/{spec_stem}",
            "--cache-dir",
            effective_cache,
            spec,
        ]
        cleanup_err: str | None = None
        try:
            run_proc = run_subprocess_fn(run_cmd, cwd=root, env=spec_env, timeout=E2E_RUN_TIMEOUT_SECS, stream=True)
        finally:
            cleanup_err = cleanup_fn(sandbox_subdir)
        if run_proc.returncode != 0:
            msg = f"SMK-02: macOS npx e2e suite failed on '{spec}' (exit {run_proc.returncode})"
            if cleanup_err:
                msg = f"{msg}\n{cleanup_err}"
            return run_proc.returncode, msg
        if cleanup_err:
            return 1, cleanup_err
    return 0, f"SMK-02: macOS npx e2e suite OK (app={app_path.name}, specs={len(specs)}, {bundle_qual})"


def _resolve_macos_app(
    root: Path,
    *,
    build_app_fn: Callable[..., tuple[Path | None, list[str]]],
    app_path_override: str | None,
    skip_build: bool,
    derived_data: Path | None,
    allow_ambient_app_override: bool = True,
) -> tuple[Path | None, list[str]]:
    ambient_app = (os.environ.get("UNPOLAR_E2E_MACOS_APP_PATH") or "").strip()
    if not allow_ambient_app_override and not (app_path_override or "").strip() and ambient_app:
        return (
            None,
            [
                "SMK-02: ambient UNPOLAR_E2E_MACOS_APP_PATH is rejected in pre-push auto mode so pre-push "
                "always builds the current revision (unset UNPOLAR_E2E_MACOS_APP_PATH or run make check-e2e-macos)"
            ],
        )
    explicit_app = (app_path_override or (ambient_app if allow_ambient_app_override else "")).strip()
    if explicit_app:
        resolved_app = Path(explicit_app) if Path(explicit_app).is_absolute() else (root / explicit_app)
        if not resolved_app.exists():
            return None, [f"SMK-02: UNPOLAR_E2E_MACOS_APP_PATH '{resolved_app}' does not exist"]
        return resolved_app, []

    if skip_build:
        dd = _macos_e2e_derived_data(root, derived_data=derived_data)
        existing = dd / "Build" / "Products" / "Debug" / "Unpolar.app"
        if not existing.is_dir():
            return (
                None,
                [f"SMK-02: --skip-build set but built UnpolarMacOS Unpolar.app not found at '{existing}'"],
            )
        return existing, []

    team = _resolve_development_team(None)
    if team:
        extra_settings: tuple[str, ...] = (
            "-allowProvisioningUpdates",
            "CODE_SIGN_STYLE=Automatic",
            "CODE_SIGN_IDENTITY=Apple Development",
            f"DEVELOPMENT_TEAM={team}",
            "ENABLE_HARDENED_RUNTIME=YES",
        )
    else:
        extra_settings = ("ENABLE_HARDENED_RUNTIME=YES", "OTHER_CODE_SIGN_FLAGS=--options=runtime")

    return build_app_fn(
        root,
        scheme="UnpolarMacOS",
        destination="platform=macOS,arch=arm64",
        product_subdir="Debug",
        app_label="UnpolarMacOS Unpolar.app",
        derived_data=_macos_e2e_derived_data(root, derived_data=derived_data),
        extra_build_settings=extra_settings,
    )
