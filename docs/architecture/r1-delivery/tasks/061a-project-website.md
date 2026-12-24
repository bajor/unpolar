---
id: "061a"
trail: H
repository: github.com/bajor/unpolar
depends_on: ["072a", "P16", "041", "045a"]
status: Planned
---
# 061a. Publish a plain project website

**[user requirement, 2026-12-01 UTC]** A basic public website says plainly
where the app's code is, how unpolar works, which licenses apply and how it
uses data. **[design choice]** The site is built from files the repository
already holds for the release, so it cannot state something the app does not.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Documents and store declarations](../../31-privacy-consent-and-legal-notices.md#316-documents-and-store-declarations)
  and [what the developer receives](../../31-privacy-consent-and-legal-notices.md#311-what-the-developer-receives)
- [Repository set](../../05-monorepo.md#51-repository-set) and
  [license obligations](../../14-licensing-strategy.md)
- [Task P16](P16-release-manifest-and-notes.md), the release manifest, and
  [task 061](061-user-guide-and-runbook.md), the user guide (reconciled on
  rebuild in task `062`)
- WEB-01 and PKG-01 in the [gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Add the `website` module (`website/`, kind `docs`) to `modules.yaml`, and
   `tools/repo website`, which builds a static site into a build folder that
   is never committed. Render Markdown with one maintained, pinned renderer
   approved under PKG-01; do not write a partial Markdown parser.
2. Build these pages, in plain, direct sentences:
   - **What unpolar is:** what the app does on the device, that it is free
     with no paid features, account or subscription, and that the developer
     receives no data, in this and every later release (31.1, REQ-FREE,
     REQ-NO-COLLECTION, [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)).
   - **Code:** every public repository of section 5.1 with its URL, license
     and purpose, and each release's manifest (seeded initially from
     `perf/bundled-models.lock.json` and task `P16`'s manifest generator before
     task `063`'s sealed release exists) and notes (task P16), so a reader can
     match a release to its source commits.
   - **How it works:** models run on the device, the user writes their own
     filters, and unpolar stores nothing the user browses and syncs nothing
     through iCloud, in any release ([ADR-0055](../../adr/0055-inference-only-until-dss-2027.md),
     [ADR-0081](../../adr/0081-no-premium-no-collection-open-model-tuning-in-r3.md)), with
     links to `docs/architecture/` (and to task `061`'s user guide once `062`
     rebuilds and republishes the site after `061` lands).
   - **Data:** the English (`en`) Privacy Policy, Terms and AI notice of the
     current release, rendered from `platform/apple/shared/legal/` (task `061d`
     adds the optional Polish `/pl/` site version with its Polish legal texts
     and `EN`↔`PL` switcher, keeping root `/` as default English). No other page
     words a data rule again; it links to the policy section instead.
   - **Licenses:** Apache-2.0 for the code, the generated Acknowledgements,
     and for each bundled model its license, attribution, source (upstream
     repository and revision, or the `github.com/bajor/unpolar-inference` tag that
     derived `pico-t` in R1) and SHA-256, read from `perf/bundled-models.lock.json`
     and task `P16`'s release manifest generator.
   - **Beta / Join the beta (`/beta/` + home-page link):** plain-language R1
     TestFlight external beta testing invitations
     ([ADR-0069](../../adr/0069-r1-testflight-beta-and-website-invitations.md)):
     states that testing is free without an unpolar account, covers local
     filtering on X and Instagram, lists supported Apple silicon Macs and
     gaming-tier iPhones/iPads (`ADR-0026`) plus the Apple TestFlight app
     prerequisite, discloses that following an invitation uses Apple TestFlight
     under Apple's terms, and renders either an explicit "beta in preparation"
     state (before `065` clears Beta App Review) or static
     `<a href="https://testflight.apple.com/join/...">` invitation links read
     from release configuration/manifest (never a `<form>` or email signup).
3. The pages run no script, hold no form or embed, set no cookie and load
   nothing from another host: no analytics, fonts or images. The site says
   so, and states what its host logs: GitHub Pages logs each visitor's IP
   address for security purposes **[verified 2026-12-01 UTC]**
   ([GitHub Pages documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages#data-collection)).
4. **[user requirement, 2026-12-01 UTC]** The live host target is GitHub Pages:
   the public repository `github.com/bajor/unpolar-website`, served at
   <https://bajor.github.io/unpolar-website/> ([section 5.1](../../05-monorepo.md#51-repository-set)).
   In this task, keep the built site inside `github.com/bajor/unpolar` (`tools/repo
   website` and `make check-website`, `WEB-01`), leaving legacy JS/Playwright
   cleanup and sync-guard installation on `github.com/bajor/unpolar-website` to `061c`,
   Polish translations + `basal` credits to `061d`, and the first live push
   of the finished styled site to `github.com/bajor/unpolar-website` `main` to task
   `061b` once `P11`'s generated CSS tokens are included so
   `github.com/bajor/unpolar-website`'s `make check` (`check_style.py`) passes on
   the first published commit. Task 062 uses the site's Privacy Policy page as
   the public privacy-policy URL.

## Verification and evidence

WEB-01 runs `make check-website` on fixtures: a missing page (including `beta`),
a policy that differs from the packaged document, a bundled model missing from
the licenses page, a `<form>` or non-TestFlight beta invite URL, a link to a
private repository, a broken relative link and a page that loads a font from
another host each fail. An independent reader answers from the site alone where
the code is, which licenses apply, what the developer receives, what stays on
the device, which models ship and how TestFlight beta invitations work; record
each missing answer, repair the page and repeat.

## Stop conditions

Do not create a domain, hosting account, DNS record or analytics; the owner
does. Do not reword a legal document on the site. Entire asks for an account
even to clone a public repository (section 5.1): if a reader cannot see the
code without one, the code page says so and the handoff names it for the
owner. Do not create a mirror.

## Acceptance

The hosted site shows where each repository is, how unpolar works, every
license and the shipped Privacy Policy in plain sentences, loads nothing
from another host, and WEB-01 passes on the release candidate.
