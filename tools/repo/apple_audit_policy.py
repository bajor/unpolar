"""Authoritative static audit constants for Apple binary, signing, and entitlement verification (Task 018)."""

from __future__ import annotations

import re

FORBIDDEN_SIGNING_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("concrete DEVELOPMENT_TEAM", re.compile(r'DEVELOPMENT_TEAM\s*[:=]\s*"?[A-Z0-9]{10}"?')),
    (
        "private Apple signing identity",
        re.compile(r"Apple (?:Development|Distribution):\s*[^\"'\n]+"),
    ),
    (
        "private iPhone/Mac certificate",
        re.compile(r"(?:iPhone|Mac|3rd Party Mac) (?:Developer|Distribution):\s*[^\"'\n]+"),
    ),
    (
        "provisioning profile specifier",
        re.compile(r'PROVISIONING_PROFILE_SPECIFIER\s*[:=]\s*"?[A-Za-z0-9._-]+"?'),
    ),
)

FORBIDDEN_LINK_MARKERS: tuple[str, ...] = (
    "StoreKit.framework",
    "CloudKit.framework",
    "/Network.framework",
)

FORBIDDEN_SYMBOL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("NSURLSession symbol", re.compile(r"\b_OBJC_CLASS_\$_NSURLSession\b")),
    ("CKContainer symbol", re.compile(r"\b_OBJC_CLASS_\$_CKContainer\b")),
    ("StoreKit symbol", re.compile(r"\bSKPaymentQueue\b|\$s8StoreKit")),
    ("NWConnection symbol", re.compile(r"\bnw_connection_create\b")),
)

MACOS_DEBUG_ALLOWED_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "com.apple.security.app-sandbox",
        "com.apple.security.application-groups",
        "com.apple.security.get-task-allow",
        "com.apple.security.temporary-exception.files.absolute-path.read-only",
        "com.apple.security.temporary-exception.mach-lookup.global-name",
    }
)
MACOS_DEBUG_ALLOWED_MACH_EXCEPTIONS: frozenset[str] = frozenset(
    {
        "com.apple.testmanagerd",
        "com.apple.dt.testmanagerd.runner",
        "com.apple.coresymbolicationd",
    }
)
MACOS_RELEASE_ALLOWED_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "com.apple.security.app-sandbox",
        "com.apple.security.application-groups",
        "com.apple.security.get-task-allow",
    }
)
IOS_MACHO_ALLOWED_ENTITLEMENTS: frozenset[str] = frozenset(
    {
        "application-identifier",
        "com.apple.security.application-groups",
        "keychain-access-groups",
        "get-task-allow",
    }
)
MACOS_SOURCE_PLISTS: tuple[str, ...] = (
    "platform/apple/macos/App/Info.plist",
    "platform/apple/macos/Extension/Info.plist",
    "platform/apple/macos/InferenceXPC/Info.plist",
)
