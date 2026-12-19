---
id: "036a"
trail: E
repository: github.com/bajor/unpolar-sites
depends_on: ["M06"]
owner_gate: true
status: Done
completed_at: 2026-12-18
completed_commit: "a206834074e822920935b5f7c82680277621e5d9"
completed_ref: "https://entire.com/gh/bajor/-/trails/95/changes/unpolar-sites/1"
---
# 036a. Create the sites repository, SitePlugin contract, plugin.json schema, and GitHub Actions CI

**[user requirement + design choice, 2026-12-10 UTC, [ADR-0038](../../adr/0038-site-plugins-repository.md), [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)]**
From the start of R1, bundled site plugins (`x` and `instagram`) live in their
own repository `github.com/bajor/unpolar-sites` rather than inside
`github.com/bajor/unpolar`, publishing immutable HTTPS releases to
`github.com/bajor/unpolar-sites`.

## Read first

- [Agent protocol](../agent-protocol.md)
- [ADR-0038](../../adr/0038-site-plugins-repository.md),
  [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 13), and
  [ADR-0068](../../adr/0068-sites-repository-in-r1-and-github-releases.md)
- [SitePlugin contract](../../06-plugin-architecture.md#siteplugin-contract) and
  [site plugins](../../06-plugin-architecture.md#site-plugins)
- [The sites repository](../../20-enforcement.md#209-the-sites-repository)
- Its agent template, `agents/unpolar-sites/AGENTS.md` in `unpolar-architecture`,
  which becomes that repository's root `AGENTS.md`

## Deliver

1. Create/populate `github.com/bajor/unpolar-sites` (`visibility: public`, Apache-2.0,
   preserving existing remotes; authorize repo creation under `owner_gate: true`
   if not yet created) with root `AGENTS.md` and `CLAUDE.md`, strict pnpm
   TypeScript workspace (`strict`, `noUncheckedIndexedAccess`,
   `exactOptionalPropertyTypes`), ESLint strict-type-checked (`noInlineConfig`,
   `LINT-01`), Vitest (`BDD-01`), `fast-check` (`PROP-01`), untracked
   `.git/hooks/` wrappers (`pre-commit` / `pre-push`, installing into
   `pre-push.pre-entire` when Entire's `# Entire CLI hooks` shim is present and
   guarding `entire hooks git pre-push "$1"` with
   `[ -z "${ENTIRE_CHAINING_PRE_PUSH:-}" ]` so `core.hooksPath` stays unset),
   a `Makefile` (`bootstrap`, `check-fast`, `check`, `check-all`, `skills-sync`,
   `check-skills`), its own `licenses.yaml` (`LIC-01`), and initial
   `skills.lock.json` locking the generic skills already published on
   `github.com/bajor/skills` `main` (`blast-radius`, `correct`,
   `test-unit-review`, `typescript-best-practices`, `create-verification-skill`,
   `maintain-verification-skill`, `tdd`; `simplicity-and-reuse` is synced in
   `036f` after `P00` lands) plus `SKL-02` / `POL-01` protection for
   `skills.lock.json` and `.agents/skills/**`.
2. Configure its GitHub Actions workflow `.github/workflows/ci.yml` and
   `.github/CODEOWNERS` on `github.com/bajor/unpolar-sites` (`ubuntu-latest`,
   GitHub Environment `protected-paths` with required reviewer = owner, Branch
   Ruleset requiring `ci-gate` and rebase-only linear history; see
   [sites-ci.example.yml](../../specs/sites-ci.example.yml)), structured
   **fail-fast and diff-scoped on PRs**: a `plan` job computes affected
   packages (`tools/sites affected`), Stage 1 (`check-fast` on changed files on
   PRs, `HYG-01` via SHA-pinned `bajor/github-workflows@v1.0.0` `--base` on
   PRs, `policy-gate` + `policy-approval`, `actionlint`) gates Stage 2
   (`check-full` running Vitest/`tsc` only for affected packages on PRs and
   skipped completely on docs-only PRs; full workspace runs on `main` or
   contract/root changes), enforcing all stage-`S` gates (`FMT-01`, `LINT-01`,
   `PURE-01`, `SIZE-01`, `SITE-01`, `SKL-01`, `SKL-02`, `LIC-01`, `OSS-01`,
   `HYG-01`, `POL-01`, `PKG-01`, `TYPE-01`, `TEST-01`, `PROP-01`, native Vitest
   `BDD-01`); `036g` later adds green-`main` immutable native GitHub Release
   uploads directly on `github.com/bajor/unpolar-sites` via `GITHUB_TOKEN`.
3. Create `packages/contract/` (`@unpolar/sites-contract` with versioned
   `packages/contract/VERSION`) defining the `SitePlugin` contract: page
   matching, item discovery, bounded text-source extraction, explicit
   `EmptyText` vs `Degraded` outcomes (`ADR-0064` decision 13), identity and
   revision, snapshot hook and presentation anchors — with zero messaging,
   storage, network, or presentation capability in plugin code (`DEP-01` /
   `PURE-01`).
4. Add the `plugin.json` schema ([example](../../specs/plugin.example.json)) and
   its `make check-fast` validator: `SiteId`, name, literal `https` match
   patterns with zero `<all_urls>`, zero wildcard hosts, and zero
   `optional_host_permissions`, optional `canonicalDomainAliases` object mapping
   alias `RegistrableDomain` keys to canonical `RegistrableDomain` values (e.g.
   `{"twitter.com": "x.com"}` — never redundant subdomains, `ADR-0062`,
   `ADR-0064` decision 13), and declared `reads`. No live site plugin
   implementation exists yet (`045` adds `plugins/x` and `plugins/instagram`).

## Verification and evidence

Seed a `plugin.json` with `<all_urls>`, one with a wildcard host, a fixture
plugin importing a messaging API (`browser.runtime`), an inline lint suppression
(`LINT-01`), and a 1,001-line file; each fails its gate in `make check-fast` /
`make check` and GitHub Actions (`ci-gate`). (`verify-sites-contract` `036e` and `release-publish`
`036g` later add the `packages/contract/VERSION` bump check.)
Record the first passing GitHub Actions run URL and confirm the repository depends
on no other unpolar repository.

## Stop conditions

Never add `SiteDocument` schemas, validators, engines, `documents/`, or
`plugins/youtube` in R1 (deferred to R2+); never move host behavior
(observation, controls, dimming, messaging, settings) into `@unpolar/sites-contract`;
never create site plugin directories inside `github.com/bajor/unpolar`.

## Acceptance

`github.com/bajor/unpolar-sites` exists with a green GitHub Actions `ci-gate`
merge-authority workflow on `ubuntu-latest`, the versioned `SitePlugin` contract and `plugin.json`
schema/validator, and stage-`S` gates (`SITE-01`, `PURE-01`, `LINT-01`, `HYG-01`,
`LIC-01`, `OSS-01`, `SKL-01`, `POL-01`) enforced from the first merge.
