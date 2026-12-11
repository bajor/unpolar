---
id: "061d"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["061c"]
owner_gate: true
status: Planned
---
# 061d. Add Polish website version (default EN with PL switch) and basal credits

**[user requirement, 2026-12-10 UTC]** The public project website
(`github.com/bajor/unpolar-website`, created in `061a`) serves English by default at `/`
with an option to switch to a full Polish version at `/pl/`, and explicitly
credits **basal** and the `basal-omni-pico` model that powers unpolar's
on-device inference, with direct upstream links.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Inline test protocol](../bdd-follow-ups.md)
- [Task 061a](061a-project-website.md), [Task 061b](061b-shared-house-style.md),
  and [Task 061c](061c-website-agents-and-sync-verification-skill.md)
- [License obligations](../../14-licensing-strategy.md)
- [Documents and store declarations](../../31-privacy-consent-and-legal-notices.md#316-documents-and-store-declarations)
- [WEB-01 and STYLE-01](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Default EN + optional Polish (`/pl/`) static website with zero-JS switcher:**
   - Keep root (`/`) as default English (`<html lang="en">`) and generate the
     complete Polish translation under `/pl/` (`<html lang="pl">`), covering
     every `061a` page (*What unpolar is* / *Czym jest unpolar*, *Code* / *Kod*,
     *How it works* / *Jak to działa*, *Data* / *Dane*, *Licenses & Credits* /
     *Licencje i podziękowania*, and *Beta / Join the beta* (`/beta/`) ↔
     *Beta / Dołącz do testów* (`/pl/beta/`) per
     [ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md),
     preserving the same form-free TestFlight invitation links or explicit
     pre-release status).
   - Render the Polish Privacy Policy, Terms, and AI notice on `/pl/` directly
     from the Polish documents in `platform/apple/shared/legal/` (with zero
     reworded or duplicated legal prose inside `website/`).
   - Add a clean, accessible HTML/CSS language switch (`EN` / `PL`) in the
     header of every page plus `<link rel="alternate" hreflang="en|pl">` links
     pointing between each EN page and its `/pl/` counterpart — using zero
     JavaScript, zero cookies, and zero external requests, and ready for `061b`'s
     unified single house style (`STYLE-01`).
2. **Explicit `basal` credits and links (in both EN and PL):**
   - Add a visible **Credits** (*Podziękowania*) section surfaced on the site
     (*How it works* / *Jak to działa* and *Licenses* / *Licencje*, plus a short
     landing attribution) crediting the **basal** project (Apache-2.0) and the
     `basal-omni-pico` model that runs unpolar's on-device classification (and
     serves as the parent of iOS/iPadOS `pico-t`), preserving Apache-2.0 NOTICE
     and base-model (`Qwen/Qwen3.5-0.8B-Base`) attribution per
     [section 14](../../14-licensing-strategy.md#commercial-use-register).
   - Include direct links to all three canonical upstream locations in both EN
     and PL pages:
     - `https://github.com/rkinas/basal` (the basal project and format-2
       contract),
     - `https://huggingface.co/Remek/basal-omni-pico` (`basal-omni-pico` model
       card and Apache-2.0 attribution),
     - `https://huggingface.co/Remek/basal-omni-pico-GGUF` (Q8_0 GGUF artifact
       used on macOS and parent of `pico-t`).
3. **Update `WEB-01` and `github.com/bajor/unpolar-website` (`061c`) sync checks and republish:**
   - Extend `tools/repo website` and `make check-website` (`WEB-01`) to verify:
     (a) completeness of both `/` (EN) and `/pl/` (PL) page sets (including
     `/beta/` and `/pl/beta/`) plus valid bidirectional `EN` ↔ `PL` switcher
     and `hreflang` links; (b) SHA-256 digest parity for both EN and PL legal
     documents against `platform/apple/shared/legal/`; (c) presence of the
     `basal` credits and exact three URLs above in both EN and PL output;
     (d) zero JavaScript, cookies, forms, embeds, or external resources, and
     valid beta state or `https://testflight.apple.com/join/...` links
     (`WEB-01`, `STYLE-01`).
   - Update `github.com/bajor/unpolar-website`'s `.agents/skills/verify-website-sync/`
     (from `061c`) for EN+PL legal digest parity and `basal` credits, leaving
     the first live publish of the generated static EN+PL site to
     `github.com/bajor/unpolar-website` `main` to `061b` once `P11` house-style tokens
     are applied (while `make check-website` and synced `verify-website-sync`
     fixtures pass here against `website/` build output).

## Inline behavioral checks (`@task-061d`)

Implement directly inside `061d`'s PR using native tests (`pytest` / Vitest /
shell fixtures, no external Gherkin runner):

- **B1 (Default EN and `/pl/` switch):** Building the site serves English by
  default at `/`, serves every corresponding Polish page under `/pl/`, and
  provides working zero-JS `EN` ↔ `PL` links and `hreflang` alternates across
  all pages.
- **B2 (EN + PL legal parity):** The Privacy Policy, Terms, and AI notice on `/`
  match the English documents in `platform/apple/shared/legal/` by SHA-256, and
  those on `/pl/` match the Polish documents in `platform/apple/shared/legal/`
  by SHA-256; tampering with one byte of either language fails `WEB-01`.
- **B3 (`basal` credits and links):** Both the English and Polish pages credit
  `basal` / `basal-omni-pico` and link to `https://github.com/rkinas/basal`,
  `https://huggingface.co/Remek/basal-omni-pico`, and
  `https://huggingface.co/Remek/basal-omni-pico-GGUF`; removing any credit link
  fails `WEB-01`.
- **B4 (Static hygiene & house style):** Scanning both `/` and `/pl/` confirms
  zero `<script>`, zero forms/embeds/cookies, and zero third-party host loads
  (followed by `061b`'s unified `make visual-check` / `STYLE-01` pass across EN, `/pl/`, and `075`).

## Architecture checks

- **A1.** Given the generated `website/` output and the updated
  `.agents/skills/verify-website-sync/` checkout in `github.com/bajor/unpolar-website`,
  when `verify_website_sync.py all` runs against `061d` EN+PL pages and
  `basal` credits, then it passes (`PASS`), and seeded removal of a Polish
  legal digest or a `basal` link fails (`FAIL`).
- **A2.** Given the app release archive, when inspected under `REL-01`, then no
  file from `website/` is bundled inside the app.

## Seeded deviations

- Make `/pl/` the root `/` default or add a JS locale redirect script: **B1**
  and **B4** fail.
- Omit Polish legal digest parity or copy-edit legal text inside `website/`:
  **B2** fails.
- Omit `basal` credits or any of its three upstream links on EN or PL pages:
  **B3** fails.

## Stop conditions

Do not introduce JavaScript language detection, cookies, analytics, or external
fonts. Do not alter `platform/apple/shared/legal/` wording directly inside
`website/` or `github.com/bajor/unpolar-website`.

## Acceptance

The hosted website serves English by default at `/` with a working zero-JS
Polish version at `/pl/`, maintains exact EN and PL legal digest parity with
`platform/apple/shared/legal/`, displays clear `basal` credits and links in both
languages, and passes `WEB-01`, `STYLE-01`, and `verify-website-sync`.
