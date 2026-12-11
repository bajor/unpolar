---
id: "P05"
trail: P
repository: github.com/bajor/unpolar
depends_on: []
status: Withdrawn
---
# P05. Add architecture-drift skills to the platform and performance components

**[withdrawn, 2026-12-10 UTC]** Withdrawn by [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16): retired from the R1 backlog. Do not execute this card.

**[user requirement, 2026-11-18]** Complete the per-component drift checks
started in task P04 for `platform-apple`, `platform-apple-ios`,
`platform-apple-macos`, `platform-web-extension` and `perf`.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Layout and composition rule](../../05-monorepo.md#53-layout)
- [Allowed dependencies](../../05-monorepo.md#56-allowed-dependencies)
- [Device coverage](../../29-device-performance.md#295-device-coverage)
- [Gate catalog](../../20-enforcement.md#203-gate-catalog)

## Dependencies

- P04: the drift-skill shape and the root `AGENTS.md` rules it added.

## Deliver

1. Generate the five skills the same way as task P04, at
   `<component path>/.agents/skills/<module ID>-architecture-drift/SKILL.md`.
2. Link the component rules: `platform/*` holds composition only and no
   decisions; the apps carry no in-app device check (DEV-01), no export
   or training dependency in R1 and no model asset other than a scheduled
   prebuilt default (REL-01); the web extension is
   a thin adapter with no decisions and no `<all_urls>` (SITE-01); `perf`
   imports only feature `Composition` entry points and `shared/*`.
3. Run the existing mechanical gates and review the rest, with the report shape
   of task P04.
4. Add each skill's path to `verification_skills` (SKL-02, task P03a).

## Verification and evidence

On disposable branches, seed: a business decision in a `platform/apple/ios/`
file, a device-model check in the macOS app, `<all_urls>` in the extension
manifest, and a `perf` import of a feature `Application` target. Run each skill
in a fresh session and inspect the commands it ran.

## Stop conditions

As in task P04. A rule that differs between the iOS and macOS apps is stated in
each app's skill with its source, never merged into one guess.

## Acceptance

- Each of the five folders holds one drift skill, discovered by a fresh session
  working in that folder.
- Each seeded drift is reported with file, rule and architecture link, and the
  same skill reports pass on the unchanged component.
- Together with task P04, every module in `modules.yaml` except `docs` has a
  drift skill, and every drift skill path is in `verification_skills`.
