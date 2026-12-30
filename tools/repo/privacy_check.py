"""Protected App Group storage privacy gate (PRIV-03, Task 031, B5, A1-A2)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path, PurePosixPath

from .git_ops import list_repo_files, read_staged_blobs_batch
from .source_lexers import lex_swift
from .source_quality import SWIFTLINT_CONFIG

SHIPPED_SWIFT_PREFIXES: tuple[str, ...] = ("features/", "platform/", "shared/")
TEST_SEGMENTS: frozenset[str] = frozenset({"Tests", "UITests", "test", "tests", "__tests__", "fixtures"})
ADAPTER_SWIFT_RE = re.compile(r"^(?:features/[^/]+/swift/Adapters/|platform/apple/shared/store/)")

SENSITIVE_STORAGE_TYPES: tuple[str, ...] = (
    "ConsentRecord",
    "ConsentStoreComposition.Record",
    "UserPreferences",
    "UserPreferencesRecord",
    "FilterSettingsStoreComposition.PreferencesRecord",
    "StoredDomainFilter",
    "FilterSettingsStoreComposition.DomainFilter",
    "FilterRevision",
    "FilterRevisionRecord",
    "FilterSettingsStoreComposition.FilterRecord",
    "ImportedSiteRecord",
    "ImportedSiteRevision",
    "ImportedSiteRevisionRecord",
    "FilterSettingsStoreComposition.ImportedSitesRecord",
    "DecisionSettings",
    "DecisionSettingsRecord",
    "FilterSettingsStoreComposition.DecisionRecord",
    "DeviceSiteState",
    "DeviceSiteStateRecord",
    "FilterSettingsStoreComposition.SiteStateRecord",
    "InferenceRuntimeStats",
    "FilterSettingsStoreComposition.RuntimeStats",
    "PreparationStamp",
    "PreparationStampRecord",
    "ModelManagementStoreComposition.StampRecord",
)
SENSITIVE_TYPE_ALT = "|".join(re.escape(t) for t in SENSITIVE_STORAGE_TYPES)
SENSITIVE_STORE_STEMS: tuple[tuple[str, str], ...] = (
    ("consent-record.v1", "ConsentRecord"),
    ("user-preferences.v1", "UserPreferences"),
    ("filter-revision.v1", "FilterRevision"),
    ("imported-sites.v1", "ImportedSiteRevision"),
    ("decision-settings.v1", "DecisionSettings"),
    ("device-site-state.v1", "DeviceSiteState"),
    ("inference-stats-g", "InferenceRuntimeStats"),
    ("preparation-stamp.v1", "PreparationStamp"),
)

FORBIDDEN_PRINTABLE_PROTOCOLS: tuple[str, ...] = (
    "CustomStringConvertible",
    "CustomDebugStringConvertible",
    "CustomReflectable",
    "TextOutputStreamable",
)
SENSITIVE_DECL_CONFORMANCE_RE = re.compile(
    rf"\b(?:struct|enum|class|actor|extension)\s+(?P<type>{SENSITIVE_TYPE_ALT})\b"
    r"(?:\s*<[^>]*>)?\s*:\s*(?P<protos>[^{]+)\{",
    re.MULTILINE,
)

PRIVATE_CONTAINER_API_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (".documentDirectory", re.compile(r"\.\s*documentDirectory\b")),
    (".applicationSupportDirectory", re.compile(r"\.\s*applicationSupportDirectory\b")),
    (".cachesDirectory", re.compile(r"\.\s*cachesDirectory\b")),
    (".libraryDirectory", re.compile(r"\.\s*libraryDirectory\b")),
    ("temporaryDirectory", re.compile(r"\.\s*temporaryDirectory\b")),
    ("NSTemporaryDirectory", re.compile(r"\bNSTemporaryDirectory\s*\(")),
    ("NSHomeDirectory", re.compile(r"\bNSHomeDirectory\s*\(")),
    ("UserDefaults", re.compile(r"\bUserDefaults\b")),
    ("NSUbiquitousKeyValueStore", re.compile(r"\bNSUbiquitousKeyValueStore\b")),
)

PROTECTION_BACKUP_API_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("isExcludedFromBackup", re.compile(r"\bisExcludedFromBackup\b")),
    ("FileProtectionType", re.compile(r"\bFileProtectionType\b")),
    ("NSFileProtection", re.compile(r"\bNSFileProtection\w*\b")),
    (".protectionKey", re.compile(r"\.\s*protectionKey\b")),
    ("completeUntilFirstUserAuthentication", re.compile(r"\bcompleteUntilFirstUserAuthentication\b")),
)

TYPED_SENSITIVE_VAR_RE = re.compile(
    rf"\b(?:let|var)\s+(?P<var>[A-Za-z_]\w*)\s*:\s*(?:{SENSITIVE_TYPE_ALT})\b"
    rf"|\b(?P<param>[A-Za-z_]\w*)\s*:\s*(?:{SENSITIVE_TYPE_ALT})\b"
    rf"|\b(?:let|var)\s+(?P<ctor>[A-Za-z_]\w*)\s*=\s*(?:try[!?]?\s+)?(?:{SENSITIVE_TYPE_ALT})\s*\("
)
DIRECT_SENSITIVE_LOG_RE = re.compile(
    r"\b(?:String\s*\(\s*(?:describing|reflecting)\s*:|dump\s*\(|(?:debugPrint|print|os_log|NSLog)\s*\()"
    rf"[^)\n]*\b(?:{SENSITIVE_TYPE_ALT})\b"
)
LOGGER_CALL_RE = re.compile(r"\.\s*(?:log|info|debug|notice|warning|error|fault|critical|trace)\s*\([^)\n]*\)")


def _is_shipped_swift(rel_path: str) -> bool:
    if not rel_path.startswith(SHIPPED_SWIFT_PREFIXES) or not rel_path.endswith(".swift"):
        return False
    return not (set(PurePosixPath(rel_path).parts) & TEST_SEGMENTS)


def _read_bytes(root: Path, rel_path: str, staged_blobs: dict[str, bytes], *, staged: bool) -> bytes | None:
    if staged:
        return staged_blobs.get(rel_path)
    target = root / rel_path
    return target.read_bytes() if target.is_file() and not target.is_symlink() else None


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _check_sensitive_non_printable(rel_path: str, code: str, code_with_strings: str) -> list[str]:
    errors: list[str] = []
    for match in SENSITIVE_DECL_CONFORMANCE_RE.finditer(code):
        type_name = match.group("type")
        protos = match.group("protos")
        lineno = _line_of(code, match.start("type"))
        for proto in FORBIDDEN_PRINTABLE_PROTOCOLS:
            if re.search(rf"\b{proto}\b", protos):
                errors.append(
                    f"PRIV-03 (B5): {rel_path}:{lineno}: sensitive storage type '{type_name}' "
                    f"must not conform to '{proto}'"
                )

    for match in DIRECT_SENSITIVE_LOG_RE.finditer(code):
        lineno = _line_of(code, match.start())
        errors.append(
            f"PRIV-03 (B5): {rel_path}:{lineno}: direct logging/stringification of sensitive storage type is forbidden"
        )

    sensitive_vars: set[str] = set()
    for match in TYPED_SENSITIVE_VAR_RE.finditer(code):
        name = match.group("var") or match.group("param") or match.group("ctor")
        if name and name != "_":
            sensitive_vars.add(name)

    if sensitive_vars:
        var_alt = "|".join(sorted(re.escape(v) for v in sensitive_vars))
        interp_re = re.compile(rf"\\\(\s*(?:{var_alt})\s*\)")
        stringify_re = re.compile(
            rf"\b(?:String\s*\(\s*(?:describing|reflecting)\s*:|dump\s*\(|(?:debugPrint|print|os_log|NSLog)\s*\()"
            rf"\s*(?:{var_alt})\b"
        )
        for match in interp_re.finditer(code_with_strings):
            lineno = _line_of(code_with_strings, match.start())
            errors.append(
                f"PRIV-03 (B5): {rel_path}:{lineno}: interpolating sensitive storage value "
                f"'{match.group(0)}' into strings/Logger is forbidden"
            )
        for match in stringify_re.finditer(code):
            lineno = _line_of(code, match.start())
            errors.append(
                f"PRIV-03 (B5): {rel_path}:{lineno}: passing sensitive storage value into "
                "String(describing:)/Logger/print is forbidden"
            )
        for call in LOGGER_CALL_RE.finditer(code_with_strings):
            if re.search(rf"\\\(\s*(?:{var_alt})(?:\s*\)|[^)]*)", call.group(0)):
                lineno = _line_of(code_with_strings, call.start())
                errors.append(
                    f"PRIV-03 (B5): {rel_path}:{lineno}: passing sensitive storage value into Logger is forbidden"
                )
    return errors


def _check_shipped_swift_privacy(rel_path: str, raw: bytes) -> list[str]:
    text = raw.decode("utf-8", errors="replace")
    lexed = lex_swift(text)
    if lexed.syntax_error is not None:
        return [f"PRIV-03: {rel_path}: syntax error during privacy scan ({lexed.syntax_error})"]

    errors = _check_sensitive_non_printable(rel_path, lexed.code, lexed.code_with_strings)
    is_adapter = bool(ADAPTER_SWIFT_RE.match(rel_path))

    if is_adapter:
        for label, pattern in PRIVATE_CONTAINER_API_RULES:
            for match in pattern.finditer(lexed.code):
                lineno = _line_of(lexed.code, match.start())
                errors.append(
                    f"PRIV-03 (A1): {rel_path}:{lineno}: store adapter uses forbidden app-private "
                    f"container API '{label}'"
                )
    else:
        for label, pattern in PROTECTION_BACKUP_API_RULES:
            for match in pattern.finditer(lexed.code):
                lineno = _line_of(lexed.code, match.start())
                errors.append(
                    f"PRIV-03 (A2): {rel_path}:{lineno}: file protection/backup API '{label}' "
                    "is allowed only in adapter targets"
                )
    return errors


def audit_private_container(private_container: Path) -> list[str]:
    """Fail naming any sensitive store file or Sensitive/ directory placed in an app private container (A1)."""
    if not private_container.exists():
        return [f"PRIV-03 (A1): private container path does not exist: '{private_container}'"]
    errors: list[str] = []
    for path in sorted(private_container.rglob("*")):
        rel = path.relative_to(private_container).as_posix()
        name = path.name
        if path.is_dir() and name == "Sensitive":
            errors.append(f"PRIV-03 (A1): forbidden sensitive store directory 'Sensitive' in private container ({rel})")
            continue
        if path.is_file():
            for stem, entity in SENSITIVE_STORE_STEMS:
                if stem in name:
                    errors.append(
                        f"PRIV-03 (A1): sensitive store '{name}' ({entity}) placed in app private container ({rel})"
                    )
                    break
    return errors


def _check_canonical_registry_sync(
    root: Path,
    staged_blobs: dict[str, bytes],
    *,
    staged: bool,
) -> list[str]:
    """Ensure AppGroupStore.swift stems and SwiftLint sensitive types match PRIV-03's single registry."""
    errors: list[str] = []
    app_group_rel = "platform/apple/shared/store/AppGroupStore.swift"
    app_group_raw = _read_bytes(root, app_group_rel, staged_blobs, staged=staged)
    if app_group_raw is not None:
        text = app_group_raw.decode("utf-8", errors="replace")
        m = re.search(r"sensitiveStoreFileStems\s*:\s*\[String\]\s*=\s*\[([^\]]+)\]", text, re.DOTALL)
        if m is None:
            errors.append(f"PRIV-03: {app_group_rel}: missing sensitiveStoreFileStems registry")
        else:
            found_stems = tuple(re.findall(r'"([^"]+)"', m.group(1)))
            expected_stems = tuple(stem for stem, _ in SENSITIVE_STORE_STEMS)
            if set(found_stems) != set(expected_stems):
                errors.append(
                    f"PRIV-03: {app_group_rel}: sensitiveStoreFileStems drift "
                    f"(found={sorted(found_stems)}, expected={sorted(expected_stems)})"
                )

    swiftlint_raw = _read_bytes(root, SWIFTLINT_CONFIG, staged_blobs, staged=staged)
    if swiftlint_raw is not None:
        sl_text = swiftlint_raw.decode("utf-8", errors="replace")
        m = re.search(
            r"priv03_no_sensitive_printable_conformance:.*?regex:\s*\"([^\"]+)\"",
            sl_text,
            re.DOTALL,
        )
        if m is None:
            errors.append(f"PRIV-03: {SWIFTLINT_CONFIG}: missing priv03_no_sensitive_printable_conformance rule")
        else:
            rule_regex = m.group(1)
            missing_types = [
                t
                for t in SENSITIVE_STORAGE_TYPES
                if not re.search(rf"\b{re.escape(t.replace('.', r'\\.'))}\b", rule_regex)
            ]
            if missing_types:
                errors.append(
                    f"PRIV-03: {SWIFTLINT_CONFIG}: priv03_no_sensitive_printable_conformance missing types: {missing_types}"
                )
    return errors


def _check_temp_file_attributes_before_write(rel_path: str, code: str) -> list[str]:
    """Verify atomic temp-file writers apply protection + backup exclusion before writing payload bytes."""
    fn_match = re.search(
        r"\bfunc\s+(?:writeTempFileAndSync|writeProtectedTempFile)\s*\([^{]*\{",
        code,
    )
    if fn_match is None:
        return []
    body = code[fn_match.end() :]
    attr_pos = re.search(r"\b(?:applyFileAttributes|applyProtectionAndBackupAttributes)\s*\(", body)
    write_pos = re.search(r"\bDarwin\s*\.\s*write\s*\(", body)
    if attr_pos is None or write_pos is None:
        return [
            f"PRIV-03 (B2/B3): {rel_path}: atomic temp writer must call protection/backup attributes and Darwin.write"
        ]
    if attr_pos.start() > write_pos.start():
        return [
            f"PRIV-03 (B2/B3): {rel_path}: atomic temp writer must apply protection and isExcludedFromBackup "
            "BEFORE writing payload bytes"
        ]
    return []


def check_privacy(
    root: Path,
    *,
    staged: bool = False,
    private_container: Path | None = None,
) -> tuple[list[str], dict[str, int]]:
    """Run the PRIV-03 static source and optional private-container audit."""
    all_paths = list_repo_files(root, staged=staged)
    if not all_paths and not staged:
        all_paths = sorted(
            p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and ".git" not in p.parts
        )
    swift_paths = [p for p in all_paths if _is_shipped_swift(p)]
    extra_paths = [p for p in (SWIFTLINT_CONFIG,) if p in all_paths or (root / p).is_file()]
    staged_blobs = read_staged_blobs_batch(root, [*swift_paths, *extra_paths]) if staged else {}

    errors: list[str] = []
    for rel_path in swift_paths:
        raw = _read_bytes(root, rel_path, staged_blobs, staged=staged)
        if raw is not None:
            errors.extend(_check_shipped_swift_privacy(rel_path, raw))
            if ADAPTER_SWIFT_RE.match(rel_path):
                lexed = lex_swift(raw.decode("utf-8", errors="replace"))
                if lexed.syntax_error is None:
                    errors.extend(_check_temp_file_attributes_before_write(rel_path, lexed.code))

    errors.extend(_check_canonical_registry_sync(root, staged_blobs, staged=staged))

    if private_container is not None:
        errors.extend(audit_private_container(private_container))

    return errors, {
        "swift_sources": len(swift_paths),
        "sensitive_types": len(SENSITIVE_STORAGE_TYPES),
    }


def configure_check_privacy_parser(parser: argparse.ArgumentParser) -> None:
    """Attach CLI arguments for tools/repo check-privacy (PRIV-03)."""
    parser.add_argument("--staged", action="store_true", help="Validate staged git index blobs")
    parser.add_argument(
        "--private-container",
        type=Path,
        default=None,
        help="Optional app-private container directory to audit for leaked sensitive stores",
    )


def run_check_privacy_cli(root: Path, args: argparse.Namespace) -> int:
    """Execute tools/repo check-privacy (PRIV-03)."""
    private_dir = (
        None
        if args.private_container is None
        else (args.private_container if args.private_container.is_absolute() else root / args.private_container)
    )
    errors, stats = check_privacy(root, staged=args.staged, private_container=private_dir)
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    print(f"PRIV-03: OK (swift_sources={stats['swift_sources']}, sensitive_types={stats['sensitive_types']})")
    return 0
