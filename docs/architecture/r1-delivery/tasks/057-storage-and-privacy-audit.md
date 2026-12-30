---
id: "057"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["076", "050b"]
status: Planned
---
# 057. Audit storage, diagnostics and privacy lifecycle

**[design choice]** Observe actual persistence and traffic, not configuration intent alone.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Sensitive data boundary](../../31-privacy-consent-and-legal-notices.md#sensitive-by-default)
- [Persistence/egress policy](../../09-data-architecture.md#persistence-and-egress-policy)
- [PRIV-03 and SEC-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Audit actual app/extension files, atomic staging/temp paths, logs,
   diagnostic attachments and backup flags through the R1 inference scope
   ([ADR-0034](../../adr/0034-inference-ships-in-r1.md),
   [ADR-0055](../../adr/0055-inference-only.md),
   [ADR-0064](../../adr/0064-architecture-review-hardening.md) decision 10):
   filter editing and "Try it" on typed text, the preparation and read-only
   mapping of bundled defaults from `UnpolarBundledModel.framework`, the
   preparation stamp, `Sensitive/inference-stats-g<N>.json` (confirming
   `isExcludedFromBackup` on all platforms, `NSFileProtectionComplete` on
   iOS/iPadOS, zero wall-clock timestamps / browsing text / domains / filter
   names, best-effort lock-error-257 exemption from `Paused(locked)`, and
   keeping `RuntimeState/` strictly for the crash marker,
   [ADR-0097](../../adr/0097-r1-advanced-inference-settings-and-local-tuning-stats.md)),
   the probability cache and the in-flight marker. Verify
   zero SQLite WAL/lock files exist in the R1 extension container. Filters are
   sensitive data (PRIV-03).
2. Exercise locked/unavailable protected storage and failure paths. Verify no
   fallback location or crash/error description contains selected or candidate
   text, a filter question or a probability.
3. Observe product-originated network traffic separately from normal website loading.
   Include agreement, settings and the filter editor. No release downloads a
   model or syncs through iCloud ([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)), so the audit expects no
   product-originated traffic, and any it observes fails (`SEC-01`, `REL-01`,
   `PRIV-03`). Check that the archive's entitlements name no iCloud or
   CloudKit container.

## Verification and evidence

Use recognizable synthetic text and approved privacy-safe observation tools on
required platforms (`@task-057`, `@REQ-CONFIG-SYNC` proving zero CloudKit/iCloud
paths or entitlements in R1, `@REQ-SENSITIVE-BY-DEFAULT`, `@REQ-NO-COLLECTION`). Report
what was inspected and any unavailable backup/crash observations; setting a flag
is not proof of a full backup exclusion experiment. Fix concrete leaks in their
owner and rerun the affected full checks.

## Stop conditions

Do not upload traces containing text or private identifiers, label redacted text
anonymous, or infer no egress from the absence of a particular HTTP client API.

## Acceptance

Observed R1 storage, diagnostics and traffic respect the approved local
protected boundary for device-local filters, settings, consent and preparation
stamps, with zero browsing-data persistence, zero iCloud/CloudKit entitlements
or traffic and zero product-originated network requests.
