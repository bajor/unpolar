---
type: ADR
status: Proposed
amends: "0037 (decision 3: what a tag of the inference repository is; decision 4: how the product's pin moves; decision 6: the engine peak is a declared bound that every push is measured against) and 0036 (how the training repository's lock moves)"
amended_by: "0064 (unpolar-pin-bump changed from hourly auto-merge to manual/weekly bumps during R1), 0065 (single mobile floor device), 0067 (HTTPS XCFramework release assets and SwiftPM mirror/fallback), 0068 (unpolar-sites publishes vMAJOR.MINOR.0 releases on github.com/bajor/unpolar-site-releases in R1 while keeping maintainer-gated POL-01 pin bumps)"
---
# ADR-0052: Engine releases flow into the app on their own, inside hard device limits

**Amended on 2026-12-09–10 by [ADR-0064](0064-architecture-review-hardening.md), [ADR-0065](0065-single-mobile-floor-device.md), [ADR-0067](0067-live-architecture-orchestrator-and-pre-r1-hardening.md), and [ADR-0068](0068-sites-repository-in-r1-and-github-releases.md):**
because `Package.resolved` is in the `root` set and triggers a full build
plus device runs, `unpolar-pin-bump` (`078c`) changes from an hourly
auto-merge pipeline to a manual or scheduled weekly bump during R1 (still
validated by `PIN-01`), qualification uses two floor devices (`floor-mobile` +
`floor-mac`), `DecisionKit` release assets mirror via HTTPS to
`github.com/bajor/unpolar-inference-releases`, and `et/unpolar/unpolar-sites`
publishes immutable `vMAJOR.MINOR.0` releases to
`github.com/bajor/unpolar-site-releases` in R1 while keeping `@unpolar/sites`
pin bumps under the `POL-01` maintainer gate. The text below is kept as decided then.

## Context

[ADR-0037](0037-inference-repository.md) made the decision engine its own
repository, `et/unpolar/unpolar-inference`, so that the app plugs in the
Swift package `DecisionKit` by one pin. Three rules still couple the work of
the two repositories **[verified, this repository at commit `7d286c8`]**:

1. A tag exists only when `contract/VERSION` rises
   ([task 066a](../r1-delivery/tasks/066a-published-model-import-contract.md),
   MODEL-08). An engine change that keeps the contract, for example a faster
   decode inside the same envelope, makes no tag, so neither the product nor
   the training repository can take it.
2. The product's DecisionKit pin is a protected lock file
   ([section 20.4](../20-enforcement.md#204-protected-paths)), and nothing
   moves it: a change in the inference repository selects nothing in the
   product until someone moves the tag
   ([section 5.2](../05-monorepo.md#52-why-one-repository)). Every move waits
   for a maintainer.
3. The inference repository measures `bench/` only for the measured paths a
   change touches
   ([task 069a](../r1-delivery/tasks/069a-inference-metrics-history.md)), and
   no check there compares a push with its baseline or with the limits of
   its profile. Only the product's PERF-01, PERF-03 and PERF-09 do, and only
   after a pin moves.

**[user requirement, 2026-12-04]** The owner asked for four things:

1. The engine is a library in its own repository that the extension uses, so
   that each can be worked on independently.
2. CI/CD takes the newest release of that library.
3. The hardware limits and the other limits are enforced strictly, in the
   engine repository too.
4. The inference repository's verification skills measure performance at
   every push and draw, for each performance metric, a chart with the commits
   on the horizontal axis and the metric on the vertical axis.

## Decision

**[user requirement, 2026-12-04; design choice where marked]**

1. **A release from every green `main` [design choice].** The inference
   repository publishes a DecisionKit release, tag `vMAJOR.MINOR.0` (the
   version format Swift Package Manager resolves), from each merge to `main`
   that changes a shipped path (`Sources/**`, `contract/**`, `Package.swift`,
   the pinned llama.cpp source or its build flags) and whose build and device
   tier pass (REL-02). MAJOR rises when the merge raises `contract/VERSION`,
   MINOR otherwise. The contract `VERSION` stays its own number.
   `decisions release-info <tag>` prints a release's facts as `release.json`
   from the tagged commit alone: the tag, the source commit, the contract
   `VERSION`, the binary digests, the history entry of the release commit and
   the chart index. A merge whose device tier fails makes no release; the
   next green merge does. The inference repository does not know who
   consumes its releases.

   Example: `v1.4.0` pins contract `1.2.0`. A merge that speeds up the decode
   and keeps the contract becomes `v1.5.0`. A merge that raises the iOS
   engine peak raises `contract/VERSION` to `1.3.0` and becomes `v2.0.0`.

2. **Every push is measured on the floor devices against declared limits
   [design choice].** From
   [task 078a](../r1-delivery/tasks/078a-measure-every-push.md), the
   `metrics-history` verification skill (HIST-01) runs the full `bench/`
   protocol at every push, inside the harness's Safari extension handler on
   the floor iPhone, the floor iPad and the floor Mac (the Metal build and its
   CPU reference), and appends the results to `docs/measurements/history/`.
   PERF-11 fails the push when a measured value breaks a limit the contract
   declares, or when a value past its noise threshold, either way, has no
   `cause`. The declared limits are each profile's engine peak, its model
   artifact cap, its envelope and its binary digests in
   `contract/profiles.yaml`.
   - The engine peak in the contract is a declared bound. It is set by a
     protected change that cites the measurement behind it (BUDGET-03). A
     push whose measured peak exceeds it fails; raising it raises `VERSION`.
     The product's PERF-03 charges this bound, so every MINOR release fits
     the handler cap by construction.
   - The handler cap, the per-item latency budget and the regression
     tolerance stay the product's
     ([ADR-0037](0037-inference-repository.md) decision 6), and every bump
     checks them (decision 4).
   - An engine experiment is a branch. It is measured and judged like any
     push, a failing run stays on record, and only a merge to `main` can
     become a release.

3. **A chart for each metric [user requirement, 2026-12-04; design choice
   for the form].** `make perf-charts` renders, from the history alone, one
   SVG per performance metric and profile into `docs/measurements/charts/`,
   with an index page:
   - horizontal axis: the measured commits in history order, labelled by
     short SHA, with release tags marked;
   - vertical axis: the metric in its unit;
   - one series per device or build, each point the median of the runs at
     that commit with their minimum and maximum;
   - the noise band around the baseline, the declared limit as a line where
     one applies, and failed runs marked.

   The same history gives byte-identical SVG files. The committed charts must
   equal a fresh render (HIST-02), and each release links them.

4. **The product takes each release on its own [design choice].** The
   product's `unpolar-pin-bump` pipeline looks for a newer release every hour
   and stops at once when there is none
   ([section 24.1](../24-github-actions-automation.md#241-workflows)). When there
   is one, the pipeline:
   1. moves the exact `DecisionKit` tag pin in `Package.swift` and
      `Package.resolved` to the newest release, on the
      one open bump branch `bump/decisionkit`, one commit per release, never
      to an older tag and never by a force push;
   2. runs the full product build: `Package.resolved` is in the root set, so
      every module, `check-models` with the pinned `decisions check` on the
      bundled defaults, PERF-01, PERF-03, PERF-09 and PERF-10 on the floor
      devices, and SMK-01;
   3. merges with `entire trail merge` after `--dry-run --json` passes, only
      when every gate passed and `tools/repo check-pins --bump` proves a
      MINOR bump: the diff touches only the exact `DecisionKit` tag pin in
      `Package.swift` (no Swift settings or other dependency edits) and its
      `Package.resolved` entry, the new tag is
      a release on the inference `main` and newer than the pinned one, and
      `contract/VERSION` is equal at both tags. Only for such a diff does
      `policy-gate` leave out its block for `Package.swift` / `Package.resolved` (PIN-01);
   4. leaves a MAJOR bump to a maintainer: the block step of section 20.4
      holds it, because a new contract changes what a device accepts or what
      the engine may spend;
   5. never merges a red bump and never retries a failed test. The failing
      build stays on the change with a finding, and the next release moves
      the pin again on the same branch.

   The human decisions stay where they were: each change in a release was
   reviewed and merged in the inference repository, a contract change still
   needs a maintainer here, and the app reaches users only through the
   release pipeline's human approval
   ([task 065](../r1-delivery/tasks/065-authorized-release.md)).

5. **The training repository takes releases the same way [design choice].**
   Its pipeline moves `model-import.lock.json` to the newest release under
   the same rule: on its own for a MINOR release whose MODEL-08 and TOOL-01
   checks pass, after a maintainer for a MAJOR one (PIN-01).

Rejected:

- **A version range instead of an exact pin**, such as `from:` in
  `Package.swift`, resolved at build time. The build would stop being
  reproducible, and the sealed release payload
  ([section 24.1](../24-github-actions-automation.md#241-workflows)) could hold an
  engine that no bump measured.
- **Tags only for contract raises**, the rule until now. Engine improvements
  inside the contract would never reach the app.
- **Merging a MAJOR bump on its own.** It would widen what a device accepts
  without a maintainer, against ADR-0037 decision 5.
- **A human merge for every bump.** The owner asked for the newest release to
  be taken. A MINOR bump is judged by the same gates a reviewer would read,
  and the changes inside it were reviewed in the inference repository.
- **Measuring the engine only on `main` in Buildkite.** A regression would be
  found after the merge. The owner asked for a measurement at every push.
- **A latency bound in the contract.** The per-item latency budget is the
  product's (ADR-0037 decision 6); PERF-01, PERF-09 and PERF-10 judge it on
  every bump.
- **Moving the sites pin the same way now.** A plugin change can widen what
  the extension reads on a user's pages, so the sites pin in `pnpm-lock.yaml`
  keeps its maintainer block. The same mechanism fits it once the sites
  repository publishes releases and the conditions that need a maintainer are
  written down.

## Consequences

- The gate catalog gains REL-02, PERF-11 and HIST-02 with stage `I`, and
  PIN-01 with stages `B` and `T`. MODEL-08's tag sentence changes: the
  pipeline publishes a release for each contract raise, as a MAJOR.
- [Section 17](../17-entire-architecture.md#working-rules)'s human merge
  decision gets one exception: a MINOR pin bump that PIN-01 accepts, merged
  by its pipeline.
- Tuning the envelope (`n_ctx`, `n_ubatch`, threads) or upgrading llama.cpp
  changes the contract, so it is a MAJOR and waits for a maintainer in the
  product. Code changes inside the envelope reach the app with no human step
  after their own review.
- Each inference push and each bump uses the floor devices. The per-device
  locks of [section 24.3](../24-github-actions-automation.md#243-runners-and-hardware)
  serialize them. **[assumption]** One lab Mac with three devices is enough
  for R1's pace; queue waits are unmeasured.
- A new release reaches a bump within the hour, plus the bump's own build
  time. The consumers poll instead of being triggered, so a new consumer
  needs no change in the inference repository.
- **[assumption]** A pipeline identity can run `entire trail merge`; the
  installed help says only that the trail's configured gates decide. Task
  078c checks it with one observed merge. If a pipeline cannot merge, the
  bump stops at a green change for a human merge and the task reports the
  blocker.

## Verification

Gates REL-02, PERF-11, HIST-02 and PIN-01, and the changed MODEL-08, HIST-01
and PERF-03, in [section 20](../20-enforcement.md#203-gate-catalog).
Delivery: cards 078a to 078d in group I of the
[R1 backlog](../r1-delivery/README.md).
