---
id: "061a-bdd"
trail: H
repository: github.com/bajor/unpolar
depends_on: []
verifies: "061a"
status: Merged
merged_into: "061a"
---
# 061a-bdd. Behavioral spec for 061a: Project website

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `061a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `061a`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-12-01 UTC]** Verify with behavioral tests that the
website the merged task [061a](061a-project-website.md) built says where the
code is, how unpolar works, which licenses apply and how it uses data, from
the release's own files, and loads nothing from another host, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 061a](061a-project-website.md) and the sources its Read first lists

## Behavior checks

Every behavioral check carries `@task-061a`. They read documents only, so none
carries a REQ tag; B7 also carries `@agent`.

- **B1.** Given a release's sources, when `tools/repo website` builds the
  site, then it holds the pages what unpolar is, code, how it works, data,
  licenses and beta (`/beta/`), and a build without one of them fails WEB-01.
- **B2.** Given `platform/apple/shared/legal/` of the release, when the English
  default data page is built, then its Privacy Policy, Terms and AI notice have
  the digests of the packaged English documents, and one changed byte fails
  WEB-01 (Polish site legal parity is verified in task `061d`).
- **B3.** Given the release manifest, when the licenses page is built, then
  it lists every bundled model with its license, source and SHA-256 from the
  manifest, and a model missing from the page fails.
- **B4.** Given the repository set of section 5.1, when the code page is
  built, then it links every public repository with its license, and a link
  to a repository section 5.1 does not list fails.
- **B5.** Given the built site, when WEB-01 scans it, then no page holds a
  script, form or embed or loads a resource from another host, and `/beta/`
  contains only the explicit pre-release state or `https://testflight.apple.com/join/...`
  invitation links matching the release manifest.
- **B6.** Given the built site, when its links are checked, then every
  relative link and anchor resolves.
- **B7.** Given only the built site, when a fresh agent session answers
  where the code is, which licenses apply, what the developer receives, what
  stays on the device and which models ship, then each answer matches the
  source document it came from.

## Architecture checks

- **A1.** Given the `website` module, when OWN-01 and DEP-01 run, then every
  file under `website/` belongs to it and it imports no feature code.
- **A2.** Given the release archive, when its resources are listed, then no
  file of the `website` module is in the app (REL-01).
- **A3.** Given a fixture page under `website/` that restates a sentence of
  the Privacy Policy, when WEB-01 runs, then it fails, so the policy keeps
  one home.

## Seeded deviations

On disposable branches:

- Add an analytics script to the home page: B5 fails.
- Edit the policy text inside `website/` instead of `platform/apple/shared/legal/`:
  B2 and A3 fail.
- Drop `pico-t` from the licenses page: B3 fails.
- Link a repository section 5.1 does not list from the code page: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B7, A1 to A3 and the deviations above. The live site is checked once in the
handoff, with WEB-01's scan run on the fetched pages and their response
headers checked for a cookie, because a plain scenario reaches no host.
