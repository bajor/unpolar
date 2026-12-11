---
id: "020a-bdd"
trail: C
repository: github.com/bajor/unpolar
depends_on: []
verifies: "020a"
status: Merged
merged_into: "020a"
---
# 020a-bdd. Behavioral spec for 020a: Isolated Safari fixture access

**[inline behavioral spec, 2026-12-10 UTC]** Merged into card `020a` per [ADR-0064](../../adr/0064-architecture-review-hardening.md) (decision 16). Implement the `B*`/`A*` behavioral tests directly inside card `020a`'s PR rather than as a separate blocking PR.

**[user requirement, 2026-11-29 UTC]** Verify with behavioral tests that
[020a](020a-safari-fixture-route.md) gives real Safari a reproducible route to
an isolated fixture host, while the Release build keeps no fixture host, route
or resource, under the [inline test protocol](../bdd-follow-ups.md).

## Read first

- [Inline test protocol](../bdd-follow-ups.md)
- [Task 020a](020a-safari-fixture-route.md) and the sources its Read first
  lists

## Behavior checks

Every behavioral check carries `@task-020a`; B2 to B4 also carry `@REQ-SITE-CHOICE`.

- **B1.** Given the signed test configuration on a supported destination,
  when Safari opens a synthetic page on the isolated fixture host, then the
  inert test content script loads there and reads nothing from the page.
- **B2.** Given a Release candidate with a leaked fixture permission, and
  another with a fixture resource, when the SITE-01 and REL-01 checks run,
  then each fails naming the permission or the resource.
- **B3.** Given the Release build, when its manifest and catalog are read,
  then the production catalog lists no fixture site, and no fixture host or
  test route appears.
- **B4.** Given the test configuration, when its manifest is read, then it
  requests neither `<all_urls>` nor any host beyond the fixture host.
- **B5.** Given a session on the fixture route, when its network traffic is
  observed, then every request goes to the isolated fixture host and carries
  only synthetic content.

## Architecture checks

- **A1.** Given the fixture catalog and manifest, when OWN-01 runs, then they
  are owned as test inputs, and the live site entries do not list them.
- **A2.** Given the route record, when R1 journeys (`021`–`023`, `042`–`044`,
  `075`, and performance runs in `079`) are looked up in it, then each names
  how it uses the route, and the X and Instagram smoke/performance runs carry
  release-compatible qualification
  ([ADR-0062](../../adr/0062-r1-bundles-x-and-instagram.md)).
- **A3.** Given the test and Release configurations, when both are built,
  then they use the same native build tooling, and only the test
  configuration holds the fixture declarations.

## Seeded deviations

On disposable branches:

- Let the SITE-01 check accept a fixture host permission in a Release
  manifest: B2 fails.
- Add a fixture site to the live catalog: B3 fails.
- Request `<all_urls>` in the test configuration: B4 fails.

## Acceptance

The [protocol's acceptance](../bdd-follow-ups.md#acceptance) holds for B1 to
B5, A1 to A3 and the deviations above. The permissions actually granted on
each destination and the teardown are recorded in the handoff.
