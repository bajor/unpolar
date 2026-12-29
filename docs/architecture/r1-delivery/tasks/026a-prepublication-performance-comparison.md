---
id: "026a"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["023", "P09"]
status: Done
completed_at: 2026-12-27
completed_commit: "30077bcabd980e3238763942c96a9109a4f0d91b"
completed_ref: "https://entire.com/gh/bajor/-/trails/240/changes/unpolar/45"
---
# 026a. Qualify R1 pre-publication performance comparisons

**[design choice]** Extend the first-app measurements into repeatable R1 inference checks.

## Read first

- [Agent protocol](../agent-protocol.md)
- [Pre-publication procedure](../../29-device-performance.md#2981-r1-pre-publication-regression-check)
- [Required devices](../../29-device-performance.md#295-device-coverage)
- [PERF-09](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. Extend task 018's native commands and task P09's history to compare
   pinned main/candidate builds across the required physical rows locally under
   `tools/device-lock` ([ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md);
   enforced via local verification skill `device-perf` and `.githooks/pre-push`
   on `perf/*`, `bump/*`, release tags, and perf-closure pushes — never blocking
   docs-only commits and never using self-hosted GitHub Actions runners).
   Qualify delivered launch/idle, inert extension and synthetic bridge/workload
   cases now; group I adds real inference workloads before qualification.
2. Measure noise/repeatability and protect applicable absolute/regression budgets.
   Keep synthetic fixtures, workload, OS/tool, power and build/source identities
   explicit. Initial new-workload baselines do not substitute for existing comparisons.
3. Wire PERF-09 enforcement into the local `.githooks/pre-push` gate (for
   `perf/*`, `bump/*`, release tags, and perf-closure changes; skipping
   docs-only commits via `tools/repo affected` from `009`) and into portable
   GitHub-hosted CI evidence verification (`ubuntu-latest` verifying committed
   measurement JSON schemas, commit/tree freshness, and threshold verdicts with
   zero self-hosted runners, [ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)).
   Validate outcome, the required floor rows (`floor-mobile` mandatory in R1,
   plus `floor-mac` from R2 `PERF-R2-01`, ADR-0065 / ADR-0073), comparison
   identities and exploratory evidence; reject app-affecting missing or
   inconclusive inputs. No custom evidence service.
4. Exercise an indirect-risk scenario beyond a named timing benchmark, such as
   repeated lifecycle transitions causing retained memory or extra messages.
   Use real measured observations, not a claim to detect every unknown regression.
5. Copy, adapt, and register `.agents/skills/device-perf/SKILL.md` in
   `skills.lock.json` (`local_skills`) from the
   `agents/unpolar/.agents/skills/device-perf/SKILL.md` draft for the physical
   `floor-mobile` + `floor-mac` qualification flow (`079` extends it for
   `PERF-01`/`PERF-02`), and register `.agents/skills/device-perf/**` in
   `tools/repo/protected-paths.yaml` under `verification_skills` (`SKL-02` /
   `POL-01`).

## Verification and evidence

Run baseline/candidate comparisons on every required device under section 29.8.1.
Seed a slowdown, stale baseline, omitted device and missing exploratory record;
each makes the maintained command nonpassing. Demonstrate that being under a hard
cap does not excuse a reproduced relative regression. Validate generated CI YAML
officially. Record all missing measurements as blocked, never zero-cost results.

## Stop conditions

Do not widen tolerances to pass, substitute simulators or reset baseline to
candidate. Missing hardware/access stays an explicit owner blocker.

## Acceptance

The existing native runner enforces PERF-09 locally via `.githooks/pre-push`
and the protected `device-perf` verification skill (plus GitHub-hosted
validation of committed measurement evidence, with zero self-hosted runners per
[ADR-0092](../../adr/0092-local-only-device-testing-and-withdraw-self-hosted-runners.md)),
with comparable physical evidence and reproducible failures on the named defects.
