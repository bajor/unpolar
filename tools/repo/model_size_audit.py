"""MODEL-02 built iOS/macOS archive auditor and CLI (`make model-size-built`, Task 071a)."""

from __future__ import annotations

import argparse
import json
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .bundled_models import (
    BUNDLED_MODELS_LOCK_REL,
    BundledModelPlatform,
    BundledModelsLock,
    load_bundled_models_lock,
    sha256_file,
)
from .perf_validators import MIB_BYTES


@dataclass(frozen=True)
class BuiltArchiveModelReport:
    """Structured MODEL-02 built-archive inspection summary for one platform app bundle."""

    platform: str
    profile: str
    app_path: str
    model_filename: str | None
    model_bytes: int
    model_mib: float
    cap_mib: int
    headroom_mib: float
    errors: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "profile": self.profile,
            "app_path": self.app_path,
            "ok": self.ok,
            "model_filename": self.model_filename,
            "model_bytes": self.model_bytes,
            "model_mib": round(self.model_mib, 2),
            "cap_mib": self.cap_mib,
            "headroom_mib": round(self.headroom_mib, 2),
            "errors": list(self.errors),
        }


MH_DYLIB = 6
_THIN_MACHO_SPECS: dict[bytes, tuple[str, int]] = {
    b"\xfe\xed\xfa\xce": (">IIIIIII", 28),
    b"\xce\xfa\xed\xfe": ("<IIIIIII", 28),
    b"\xfe\xed\xfa\xcf": (">IIIIIIII", 32),
    b"\xcf\xfa\xed\xfe": ("<IIIIIIII", 32),
}


def _parse_thin_macho_dylib_cputype(header: bytes, slice_size: int) -> int | None:
    if len(header) < 4:
        return None
    spec = _THIN_MACHO_SPECS.get(header[:4])
    if spec is None:
        return None
    fmt, header_size = spec
    if len(header) < header_size or slice_size < header_size:
        return None
    fields = struct.unpack(fmt, header[:header_size])
    cputype, filetype, ncmds, sizeofcmds = fields[1], fields[3], fields[4], fields[5]
    if filetype != MH_DYLIB or ncmds == 0 or sizeofcmds == 0 or ncmds * 8 > sizeofcmds:
        return None
    if header_size + sizeofcmds > slice_size:
        return None
    return cputype


def _is_macho_dylib(binary: Path) -> bool:
    """Verify binary is a non-truncated Mach-O MH_DYLIB (thin or universal fat archive)."""
    try:
        with binary.open("rb") as fh:
            file_size = fh.seek(0, 2)
            fh.seek(0)
            head = fh.read(32)
            if _parse_thin_macho_dylib_cputype(head, file_size) is not None:
                return True
            if len(head) < 8 or head[:4] not in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
                return False
            is_fat64 = head[:4] == b"\xca\xfe\xba\xbf"
            (nfat_arch,) = struct.unpack(">I", head[4:8])
            entry_size = 32 if is_fat64 else 20
            table_end = 8 + nfat_arch * entry_size
            if nfat_arch == 0 or nfat_arch > 16 or table_end > file_size:
                return False
            fh.seek(8)
            table = fh.read(nfat_arch * entry_size)
            if len(table) != nfat_arch * entry_size:
                return False
            for idx in range(nfat_arch):
                entry = table[idx * entry_size : (idx + 1) * entry_size]
                if is_fat64:
                    entry_cpu, _, slice_off, slice_size, _, _ = struct.unpack(">IIQQII", entry)
                else:
                    entry_cpu, _, slice_off, slice_size, _ = struct.unpack(">IIIII", entry)
                if slice_off < table_end or slice_size < 28 or slice_off + slice_size > file_size:
                    return False
                fh.seek(slice_off)
                slice_head = fh.read(min(32, slice_size))
                slice_cpu = _parse_thin_macho_dylib_cputype(slice_head, slice_size)
                if slice_cpu != entry_cpu:
                    return False
            return True
    except (OSError, OverflowError, ValueError, struct.error):
        return False


def _unique_gguf_files(app_path: Path) -> list[Path]:
    """Return non-symlink .gguf files (case-insensitive) anywhere under app_path."""
    return [
        p for p in sorted(app_path.rglob("*")) if not p.is_symlink() and p.is_file() and p.suffix.lower() == ".gguf"
    ]


def _check_nested_frameworks(container: Path, label: str) -> list[str]:
    errors: list[str] = []
    for bad_dir in (container / "Frameworks", container / "Contents" / "Frameworks"):
        if bad_dir.exists():
            errors.append(f"MODEL-02 / ITMS-90206: {label} must not contain nested Frameworks/ ({bad_dir.name})")
    for nested_fw in sorted(container.rglob("*.framework")):
        errors.append(
            f"MODEL-02 / ITMS-90206: {label} contains nested framework '{nested_fw.relative_to(container).as_posix()}'"
        )
    return errors


def inspect_built_model_archive(
    app_path: Path,
    *,
    platform: BundledModelPlatform,
    lock: BundledModelsLock,
    verify_sha256: bool = True,
) -> BuiltArchiveModelReport:
    """Inspect a built iOS or macOS .app archive against MODEL-02 and ITMS-90206."""
    spec = lock.by_platform()[platform]
    other_platform = BundledModelPlatform.MACOS if platform is BundledModelPlatform.IOS else BundledModelPlatform.IOS
    other_spec = lock.by_platform()[other_platform]
    other_exclusive_names = {item.path for item in other_spec.files} - {item.path for item in spec.files}

    if not app_path.is_dir():
        return BuiltArchiveModelReport(
            platform=platform.value,
            profile=spec.profile,
            app_path=str(app_path),
            model_filename=None,
            model_bytes=0,
            model_mib=0.0,
            cap_mib=spec.cap_mib,
            headroom_mib=float(spec.cap_mib),
            errors=(f"MODEL-02: missing built {platform.value} app bundle at '{app_path}'",),
        )

    if platform is BundledModelPlatform.IOS:
        ext = app_path / "PlugIns" / "UnpolarSafariExtension.appex"
        fw = app_path / "Frameworks" / "UnpolarBundledModel.framework"
        fw_res, fw_bin, xpc = fw, fw / "UnpolarBundledModel", None
    else:
        ext = app_path / "Contents" / "PlugIns" / "UnpolarSafariExtension.appex"
        xpc = app_path / "Contents" / "XPCServices" / "app.unpolar.macos.inference-xpc.xpc"
        fw = app_path / "Contents" / "Frameworks" / "UnpolarBundledModel.framework"
        fw_res = fw / "Versions" / "A" / "Resources"
        fw_bin = fw / "Versions" / "A" / "UnpolarBundledModel"

    errors: list[str] = []
    req_bundles: list[tuple[str, Path]] = [(".appex", ext), ("UnpolarBundledModel.framework", fw)]
    if xpc is not None:
        req_bundles.append((".xpc", xpc))
    for req_label, req_path in req_bundles:
        if not req_path.is_dir():
            errors.append(f"MODEL-02: {platform.value} app missing required bundle {req_label} at '{req_path}'")

    if ext.is_dir():
        errors.extend(_check_nested_frameworks(ext, f"{platform.value} .appex"))
    if xpc is not None and xpc.is_dir():
        errors.extend(_check_nested_frameworks(xpc, "macOS .xpc"))

    if fw.is_dir():
        fw_dir_chain: tuple[Path, ...] = (
            (app_path / "Frameworks", fw)
            if platform is BundledModelPlatform.IOS
            else (
                app_path / "Contents",
                app_path / "Contents" / "Frameworks",
                fw,
                fw / "Versions",
                fw / "Versions" / "A",
                fw_res,
            )
        )
        for dir_node in fw_dir_chain:
            if dir_node.is_symlink() or not dir_node.is_dir():
                errors.append(
                    f"MODEL-02: {platform.value} framework directory '{dir_node.relative_to(app_path).as_posix()}' "
                    "must be a physical directory (not a symlink)"
                )
        if fw_bin.is_symlink() or not fw_bin.is_file():
            errors.append(
                f"MODEL-02: {platform.value} UnpolarBundledModel.framework missing compiled Mach-O stub '{fw_bin.name}'"
            )
        elif not _is_macho_dylib(fw_bin):
            errors.append(
                f"MODEL-02: {platform.value} UnpolarBundledModel.framework binary '{fw_bin.name}' "
                "must be a compiled Mach-O dylib (MH_DYLIB)"
            )
        if platform is BundledModelPlatform.MACOS:
            for symlink_rel in ("Versions/Current", "Resources", "UnpolarBundledModel"):
                if not (fw / symlink_rel).is_symlink():
                    errors.append(
                        f"MODEL-02: macOS UnpolarBundledModel.framework missing versioned symlink '{symlink_rel}'"
                    )
        manifest_entry = fw_res / "BundledModelManifest.json"
        if manifest_entry.is_symlink() or not manifest_entry.is_file():
            errors.append(
                f"MODEL-02: {platform.value} UnpolarBundledModel.framework missing physical BundledModelManifest.json"
            )
        if fw_res.is_dir() and not fw_res.is_symlink():
            extra_gguf_entries = [
                entry.relative_to(fw_res).as_posix()
                for entry in sorted(fw_res.rglob("*"))
                if entry.suffix.lower() == ".gguf"
                and (entry.relative_to(fw_res).as_posix() != spec.model_filename or entry.is_symlink())
            ]
            if extra_gguf_entries:
                errors.append(
                    f"MODEL-02: {platform.value} UnpolarBundledModel.framework contains disallowed .gguf entries: "
                    f"{extra_gguf_entries}"
                )

    physical_ggufs = _unique_gguf_files(app_path)
    total_gguf_bytes = sum(p.stat().st_size for p in physical_ggufs)
    primary_filename: str | None = None

    if not physical_ggufs:
        errors.append(
            f"MODEL-02: {platform.value} archive contains 0 .gguf model files (expected '{spec.model_filename}')"
        )
    elif len(physical_ggufs) > 1:
        rels = [p.relative_to(app_path).as_posix() for p in physical_ggufs]
        errors.append(
            f"MODEL-02: {platform.value} archive duplicates model weights ({len(physical_ggufs)} .gguf files): {rels}"
        )
        primary_filename = physical_ggufs[0].name
    else:
        only_gguf = physical_ggufs[0]
        primary_filename = only_gguf.name
        expected_gguf = (fw_res.resolve() / spec.model_filename) if fw_res.is_dir() else None
        fw_gguf_entry = (fw_res / spec.model_filename) if fw_res.is_dir() else None
        if only_gguf.name != spec.model_filename:
            errors.append(
                f"MODEL-02: {platform.value} archive embeds wrong-platform model '{only_gguf.name}' "
                f"(expected '{spec.model_filename}')"
            )
        elif (
            expected_gguf is None
            or fw_gguf_entry is None
            or fw_gguf_entry.is_symlink()
            or only_gguf.resolve() != expected_gguf
        ):
            errors.append(
                f"MODEL-02: {platform.value} model weight '{only_gguf.relative_to(app_path).as_posix()}' "
                "must reside solely as a physical file inside UnpolarBundledModel.framework resources"
            )

    for gguf in physical_ggufs:
        if gguf.name == other_spec.model_filename:
            errors.append(f"MODEL-02: {platform.value} archive embeds wrong-platform model '{gguf.name}'")

    if total_gguf_bytes > spec.cap_bytes:
        errors.append(
            f"MODEL-02: {platform.value} bundled model bytes ({total_gguf_bytes} B = "
            f"{total_gguf_bytes / MIB_BYTES:.2f} MiB) exceeds {spec.cap_mib} MiB cap ({spec.cap_bytes} B)"
        )

    if fw_res.is_dir():
        for bad_name in sorted(other_exclusive_names):
            if (fw_res / bad_name).exists():
                errors.append(
                    f"MODEL-02: {platform.value} UnpolarBundledModel.framework contains wrong-platform file '{bad_name}'"
                )
        for file_spec in spec.files:
            bundled_file = fw_res / file_spec.path
            if bundled_file.is_symlink() or not bundled_file.is_file():
                errors.append(
                    f"MODEL-02: {platform.value} UnpolarBundledModel.framework missing physical file '{file_spec.path}'"
                )
                continue
            actual_size = bundled_file.stat().st_size
            if actual_size != file_spec.bytes:
                errors.append(
                    f"MODEL-02: {platform.value} bundled '{file_spec.path}' size {actual_size} B "
                    f"!= locked {file_spec.bytes} B"
                )
                continue
            if verify_sha256:
                _, actual_sha = sha256_file(bundled_file)
                if actual_sha != file_spec.sha256:
                    errors.append(
                        f"MODEL-02: {platform.value} bundled '{file_spec.path}' SHA-256 '{actual_sha}' "
                        f"!= locked '{file_spec.sha256}'"
                    )

    model_mib = total_gguf_bytes / MIB_BYTES
    return BuiltArchiveModelReport(
        platform=platform.value,
        profile=spec.profile,
        app_path=str(app_path),
        model_filename=primary_filename,
        model_bytes=total_gguf_bytes,
        model_mib=model_mib,
        cap_mib=spec.cap_mib,
        headroom_mib=spec.cap_mib - model_mib,
        errors=tuple(errors),
    )


def _discover_built_app(derived_data: Path, *, platform: BundledModelPlatform, configuration: str) -> Path:
    products = derived_data / "Build" / "Products"
    if platform is BundledModelPlatform.MACOS:
        return products / configuration / "Unpolar.app"
    device_app = products / f"{configuration}-iphoneos" / "Unpolar.app"
    if device_app.is_dir():
        return device_app
    return products / f"{configuration}-iphonesimulator" / "Unpolar.app"


def check_model_size_built(
    root: Path,
    *,
    lock_path: Path | None = None,
    ios_app: Path | None = None,
    macos_app: Path | None = None,
    derived_data: Path | None = None,
    configuration: str = "Release",
    platform: str = "all",
    verify_sha256: bool = True,
) -> tuple[tuple[BuiltArchiveModelReport, ...], list[str]]:
    """Run MODEL-02 inspection across built iOS and/or macOS app archives."""
    from .apple_verify import resolve_apple_build_root

    resolved_lock = lock_path or (root / BUNDLED_MODELS_LOCK_REL)
    lock, lock_errors = load_bundled_models_lock(resolved_lock)
    if lock_errors or lock is None:
        return (), lock_errors

    dd = derived_data or resolve_apple_build_root(root)
    targets: list[tuple[BundledModelPlatform, Path]] = []
    if platform in ("all", "ios"):
        targets.append(
            (
                BundledModelPlatform.IOS,
                ios_app or _discover_built_app(dd, platform=BundledModelPlatform.IOS, configuration=configuration),
            )
        )
    if platform in ("all", "macos"):
        targets.append(
            (
                BundledModelPlatform.MACOS,
                macos_app or _discover_built_app(dd, platform=BundledModelPlatform.MACOS, configuration=configuration),
            )
        )

    reports: list[BuiltArchiveModelReport] = []
    errors: list[str] = []
    for plat, app_dir in targets:
        report = inspect_built_model_archive(app_dir, platform=plat, lock=lock, verify_sha256=verify_sha256)
        reports.append(report)
        errors.extend(report.errors)
    return tuple(reports), errors


def configure_model_size_built_parser(parser: argparse.ArgumentParser) -> None:
    """Register CLI flags for `tools/repo model-size-built`."""
    parser.add_argument("--lock", type=Path, default=None, help="Override bundled-models lockfile path")
    parser.add_argument("--ios-app", type=Path, default=None, help="Explicit built iOS Unpolar.app path")
    parser.add_argument("--macos-app", type=Path, default=None, help="Explicit built macOS Unpolar.app path")
    parser.add_argument("--derived-data", type=Path, default=None, help="Override DerivedData path")
    parser.add_argument("--configuration", default="Release", help="Xcode build configuration (default: Release)")
    parser.add_argument(
        "--platform",
        choices=["all", "ios", "macos"],
        default="all",
        help="Target platform(s) to inspect (default: all)",
    )
    parser.add_argument("--no-sha256", action="store_true", help="Skip full SHA-256 verification (sizes/layout only)")
    parser.add_argument("--json", action="store_true", help="Print structured JSON summary")


def run_model_size_built_cli(root: Path, args: argparse.Namespace) -> int:
    """CLI handler for `tools/repo model-size-built` (MODEL-02)."""
    lock_path = None
    if args.lock is not None:
        lock_path = args.lock if args.lock.is_absolute() else (root / args.lock)
    reports, errors = check_model_size_built(
        root,
        lock_path=lock_path,
        ios_app=args.ios_app,
        macos_app=args.macos_app,
        derived_data=args.derived_data,
        configuration=args.configuration,
        platform=args.platform,
        verify_sha256=not args.no_sha256,
    )
    if args.json:
        print(json.dumps({"ok": not errors, "reports": [r.to_dict() for r in reports], "errors": errors}, indent=2))
    elif errors:
        for err in errors:
            print(err, file=sys.stderr)
    else:
        parts = [
            f"{r.platform}[{r.model_filename}={r.model_mib:.2f}/{r.cap_mib} MiB, headroom={r.headroom_mib:.2f} MiB]"
            for r in reports
        ]
        print(f"MODEL-02: OK ({', '.join(parts)})")
    return 1 if errors else 0
