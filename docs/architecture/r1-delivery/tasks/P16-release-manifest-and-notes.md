---
id: "P16"
trail: P
repository: github.com/bajor/unpolar
depends_on: ["P15"]
status: Done
completed_at: 2026-12-12
completed_commit: "884ca967865fc649d64f3571e4484e4cbbe05c46"
completed_ref: "https://entire.com/gh/bajor/-/trails/51/changes/unpolar/12"
---
# P16. Assemble each release from component versions and changelogs

**[user requirement, 2026-11-18; amended 2026-12-06 by ADR-0055, 2026-12-09 by ADR-0064, and 2026-12-10 by ADR-0068]**
Assemble each R1 release from all changed components in `github.com/bajor/unpolar`,
the pinned `@unpolar/sites` release (`github.com/bajor/unpolar-sites`)
from `github.com/bajor/unpolar-sites`, and the pinned `DecisionKit` release from
`github.com/bajor/unpolar-inference`. List their versions and artifacts in one
release manifest and combine their changelog entries into the release notes.
(Training pipeline entries enter only in R2+.)

## Read first

- [Agent protocol](../agent-protocol.md)
- [Release payload](../../24-github-actions-automation.md#241-workflows)
- [Versions](../../11-versioning-architecture.md)
- [Release evidence](../../22-apple-verification.md#225-release-evidence-and-acceptance)

## Dependencies

- P07: component changelogs and their format.
- P15: passing PR and GitHub Actions evidence gates.

## Deliver

1. Use the component version rule next to the changelog format in
   `github.com/bajor/unpolar-architecture`'s
   [Versions](../../11-versioning-architecture.md) (synced read-only under
   `docs/architecture/11-versioning-architecture.md`; update
   `unpolar-architecture` and `architecture.lock.json` first if any rule needs
   clarification), and implement `tools/repo release-cut` (moving `Unreleased`
   entries under the new SemVer version heading in `CHANGELOG.md`).
2. Extend `release-manifest.json` of section 24.1 to one manifest per release:
   the app and its version and build, every component in the release with its
   version, source commit and whether it changed since that app's previous
   release, and every artifact with its SHA-256. The manifest also records the
   DecisionKit tag and model import contract `VERSION`, the pinned
   `@unpolar/sites` release tag, source commit, `SitePlugin` `VERSION`, and
   tarball SHA-256 (`github.com/bajor/unpolar-sites`), and the source of each
   bundled model artifact: the inference-repository tag that produced R1
   `pico-t` (card 071,
   [ADR-0055](../../adr/0055-inference-only-until-dss-2027.md)), or the
   upstream repository, revision and digest of stock pico
   ([ADR-0037](../../adr/0037-inference-repository.md),
   [ADR-0064](../../adr/0064-architecture-review-hardening.md)).
3. Add `tools/repo release-manifest` and `tools/repo release-notes`. Notes
   combine the new entries of the changed components, grouped by component.
   The same inputs give byte-identical output.
4. Task P17's delivery pipelines call both commands; they build nothing.

## Verification and evidence

Use fixtures: three components with two changed; a second release in which one
component did not change; an artifact without a digest; an artifact whose
pinned tag, contract version or model artifact source is missing.

## Stop conditions

Do not invent version numbers outside the documented rule or edit released
changelog sections to make notes fit.

## Acceptance

- The manifest lists all three fixture components with versions and marks
  exactly the two changed ones; the notes hold exactly their new entries.
- In the second release the unchanged component keeps its version and adds no
  notes.
- A missing artifact digest fails, and two runs on the same inputs give
  identical files.
- An artifact without its contract version or producing tag fails.
