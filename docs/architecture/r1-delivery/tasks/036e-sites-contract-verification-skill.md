---
id: "036e"
trail: E
repository: github.com/bajor/unpolar-sites
depends_on: ["036a"]
status: Done
completed_at: 2026-12-19
completed_commit: "924ead42f0311a6eb33f0488dced1a3dcbe4abce"
completed_ref: "https://entire.com/gh/bajor/-/trails/118/changes/unpolar-sites/4"
---
# 036e. Pre-push contract, manifest, purity, and R1-scope verification skill (`verify-sites-contract`) for the sites repository

**[design choice, [ADR-0038](../../adr/0038-site-plugins-repository.md), [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)]**
`github.com/bajor/unpolar-sites` owns the versioned `SitePlugin` contract
(`packages/contract/`), plugin manifests (`plugins/**/plugin.json`), and strict
R1-only plugin scope (`x` and `instagram`). Adding a local verification skill
mandated in root `AGENTS.md` catches unbumped `packages/contract/VERSION`,
unsafe `plugin.json` permissions, browser/messaging/storage purity leaks,
R2-deferred `SITE-02` / `documents/` / YouTube leakage, `LINT-01` suppressions,
and consumer coupling before changes leave the developer's machine. Runs right
after `036a` alongside `036b`, `036d`, and `036f`, gating `036g` and `045`.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Inline test protocol](../bdd-follow-ups.md)
- [Task 036a](036a-sites-repository.md) and
  [Task 036d](036d-sites-performance-sync-skill.md)
- [The sites repository](../../20-enforcement.md#209-the-sites-repository)
- `agents/unpolar-sites/AGENTS.md` in `unpolar-architecture`

## Deliver

1. Create `.agents/skills/verify-sites-contract/` inside
   `github.com/bajor/unpolar-sites` (following `create-verification-skill` with
   `SKILL.md` sections `Launch`, `Doctor`, `Drive`, `Evidence`, `Cleanup`,
   `Helpers`; 4-H2 `features/*.md`; and stdlib Python
   `scripts/verify_sites_contract.py` supporting `doctor`, `contract-version`,
   `plugin-schema`, `purity`, `r1-scope`, `isolation`, `all`, and
   `--self-test`, gracefully handling pre-`045` missing `plugins/x` /
   `plugins/instagram` directories as `not-yet-initialized` with exit `0`):
   - **Contract version parity (`contract-version`, `REL-02`):** verify any
     diff under `packages/contract/**` (excluding docs/test-only edits) vs.
     `origin/main` also bumps `packages/contract/VERSION`.
   - **Plugin manifest schema (`plugin-schema`, `SITE-01`):** verify every
     `plugins/*/plugin.json` declares `SiteId`, name, literal `https` match
     patterns (zero `<all_urls>`, zero wildcard hosts, zero
     `optional_host_permissions`), valid `canonicalDomainAliases` between
     distinct registrable domains, and declared `reads`.
   - **Plugin purity (`purity`, `PURE-01`, `DEP-01`):** verify plugins import
     only `@unpolar/sites-contract` (no cross-plugin imports) and contain zero
     `browser.*`, `chrome.*`, `localStorage`, `sessionStorage`, `indexedDB`,
     `fetch`, `XMLHttpRequest`, `eval`, `new Function`, `Blob` / `data:` script
     URLs, or dynamic imports.
   - **R1 scope & hygiene (`r1-scope`, `ADR-0055`, `ADR-0068`, `LINT-01`, `HYG-01`):**
     reject any R2-deferred surfaces (`documents/`, `SiteDocument` validator/engine,
     `plugins/youtube`, minus/collection controls), reject inline lint/type
     suppressions (`eslint-disable`, `@ts-ignore`, `@ts-expect-error`), and
     verify fixtures contain synthetic DOM only.
   - **Consumer isolation (`isolation`, `ADR-0038`):** verify zero references to
     `github.com/bajor/unpolar`, `github.com/bajor/unpolar-inference`, or
     `github.com/bajor/unpolar-training` in source, manifests, or build config.
2. Verify `.agents/skills/verify-sites-contract/**` is registered in the
   protected-paths policy (`SKL-02` / `POL-01`) and root `AGENTS.md` in
   `github.com/bajor/unpolar-sites` mandates running `verify-sites-contract` before
   every push.

## Inline behavioral checks (`@task-036e`)

Implement directly inside `036e`'s PR using native Vitest / Python unit tests
(no external Gherkin runner):

- **B1.** Clean state matching `origin/main` (including `not-yet-initialized`
  pre-`045` state when `plugins/x` and `plugins/instagram` do not yet exist)
  returns exit `0` and `Overall: PASS (total_errors=0)`.
- **B2.** Seeded negative proofs on disposable fixtures: an unbumped
  `packages/contract/` diff vs. base, `<all_urls>` or wildcard host in a
  fixture `plugin.json`, `browser.runtime.sendMessage` or `eval` inside a
  plugin fixture, a `documents/` or `plugins/youtube` directory, an
  `eslint-disable` comment, or a consumer repo URL each cause
  `verify_sites_contract.py all` to exit non-zero (`FAIL`) naming file and rule.

## Architecture checks

- **A1.** Every invariant listed under `## Hard R1 Guardrails (NEVER VIOLATE)`
  in `agents/unpolar-sites/AGENTS.md` maps 1:1 to a deterministic check function
  in `verify_sites_contract.py` verified by
  `verify_sites_contract.py --self-test` without mutating repository state.

## Seeded deviations

On disposable branches:

- Accept `<all_urls>` in `plugin-schema`: B2 fails.
- Skip checking `packages/contract/VERSION` diffs in `contract-version`: B2 fails.
- Skip `browser.*` / `eval` checks in `purity`: A1 fails.

## Stop conditions

Never bypass `verify-sites-contract` with `--no-verify`, never add consumer
repository URLs or product types, and keep the checker stdlib-only.

## Acceptance

- A fresh session in `github.com/bajor/unpolar-sites` discovers `verify-sites-contract`
  and sees it required before every push in root `AGENTS.md`.
- Positive run (`PASS`), `--self-test`, and disposable negative proofs (`FAIL`
  on seeded contract/schema/purity/scope violations) pass before merge.
