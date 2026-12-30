---
id: "061c"
trail: H
repository: github.com/bajor/unpolar-website
depends_on: ["061a"]
status: Planned
---
# 061c. Add root `AGENTS.md` and `verify-website-sync` verification skill in `github.com/bajor/unpolar-website`

**[design choice, [ADR-0064](../../adr/0064-architecture-review-hardening.md), [ADR-0067](../../adr/0067-live-architecture-orchestrator-and-pre-r1-hardening.md)]**
`github.com/bajor/unpolar-website` is the public project website repository (distinct
from the product monorepo `github.com/bajor/unpolar`) and currently holds no root
`AGENTS.md` or local anti-drift verification skill. Adding both right after
`061a` (and before `061d`, `061b`, and `062`) keeps website agents from drifting away from
packaged legal texts, introducing R2 claims into R1 or claims of data
collection, iCloud sync or paid features, which no release has
([ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)), or adding external
scripts/styles/signup forms before TestFlight beta declarations (`062`) and
website beta invitations (`065`, [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md))
are finalized.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Inline test protocol](../bdd-follow-ups.md)
- [Task 061a](061a-project-website.md) and [Task 061b](061b-shared-house-style.md)
- [Documents and store declarations](../../31-privacy-consent-and-legal-notices.md#316-documents-and-store-declarations)

## Deliver

1. Add root `AGENTS.md` (and `CLAUDE.md` containing `@AGENTS.md`) to
   `github.com/bajor/unpolar-website`:
   - State clearly at the top that `github.com/bajor/unpolar-website` is the **public
     website repository**, never product app code or `github.com/bajor/unpolar`.
   - Record the invariants from `061a`/`061b`: static HTML/CSS only (zero
     external JS scripts, forms, analytics, or embeds), strict R1
     inference-only + primitive imported-sites scope (zero custom model-import
     claims; accurately describing R1 user-pasted declarative site documents
     per [ADR-0098](../../adr/0098-r1-primitive-imported-sites-removable-defaults-and-ai-instructions.md)), the
     statement that unpolar collects no data, syncs nothing and has no paid
     features in any release (zero claims of collection, redaction,
     CloudKit/iCloud sync or Premium as present or coming), single source of legal texts synced
     from `platform/apple/shared/legal/`, and house-style CSS tokens (`STYLE.md`
     / `make check`).
   - Mandate running `.agents/skills/verify-website-sync/SKILL.md` before every
     push.
2. Create `.agents/skills/verify-website-sync/` inside `github.com/bajor/unpolar-website`
   (with `SKILL.md` and stdlib Python `scripts/verify_website_sync.py` supporting
   `doctor`, `legal-parity`, `r1-scope`, `static-hygiene`, and `all`):
   - Remove legacy JavaScript and Playwright files (`site/*.js`,
     `site/vendor/p5.min.js`, `LICENSE-p5.js.txt`, `playwright.config.js`,
     `tests/browser/*`) on `github.com/bajor/unpolar-website` `main` and switch its
     `Makefile`/CI to static hygiene + `verify_website_sync.py` (while leaving
     the first full styled EN+PL site publish to `061b`).
   - Check SHA-256 digest parity between published/staged legal pages (`en` in `061c`
     fixtures, extended to `en` + `pl` and `basal` credits in `061d` and live
     published pages in `061b`) and the pinned source digests emitted by
     `061a`/`061d` from `github.com/bajor/unpolar` (`WEB-01`).
   - Fail on any `<script>` tag, `<form>` (including any beta email waitlist
     form), third-party host resources, legacy JS or Playwright files
     (`site/*.js`, `p5.min.js`), invalid beta invitation links (anything other
     than explicit pre-release notice or `https://testflight.apple.com/join/...`
     from release config/manifest), forbidden claims from a maintained list
     (R2 features, iCloud/CloudKit sync, data collection, paid tier or
     Premium presented as present or coming) in published/staged R1 pages, or
     a home page or data page without the statement that unpolar collects no
     data and has no paid features (`LEGAL-01`, `WEB-01`).
   - Run `make check` (`scripts/check_style.py` and static HTML/CSS checks; no
     legacy `npm test` Playwright runner) on the cleaned repository and staged
     fixtures and fail non-zero on any violation.

## Inline behavioral checks (`@task-061c`)

Implement directly inside `061c`'s PR using native tests (`pytest` / shell
fixtures, no external Gherkin runner):

- **B1.** Clean R1 staged/fixture website state synced with `061a` EN legal digests
  exits `0` (`Overall: PASS (total_errors=0)`).
- **B2.** Seeded negative proofs on disposable fixtures: a mismatched legal
  digest, an external `<script src="https://...">`, a claim that settings
  sync through CloudKit or that a collection feature is coming, or a home
  page without the no-collection statement makes `verify_website_sync.py all`
  exit non-zero (`FAIL`) naming the file and rule.
- **A1.** Given `github.com/bajor/unpolar-website` `main`, when inspected, then legacy JS
  (`site/*.js`, `p5.min.js`) and Playwright browser tests are absent and
  `make check` executes static HTML/CSS + `verify_website_sync.py` checks only.

## Seeded deviations

- Reintroduce `<script>`, a CloudKit sync claim or a coming-collection claim
  on any published page: **B2** fails.
- Re-enable Playwright `npm test` in `Makefile`: **A1** fails.

## Stop conditions

Never edit product architecture or store credentials in `github.com/bajor/unpolar-website`,
never commit un-synced legal rewrites, and never use `--no-verify`.

## Acceptance

- A fresh session in `github.com/bajor/unpolar-website` reads root `AGENTS.md` and
  discovers `.agents/skills/verify-website-sync/SKILL.md`.
- Positive run (`PASS`) and negative drift fixtures (`FAIL`) pass before merge.
