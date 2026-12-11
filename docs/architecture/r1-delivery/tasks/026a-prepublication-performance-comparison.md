---
id: "026a"
trail: C
repository: github.com/bajor/unpolar
depends_on: ["023", "017b"]
status: Planned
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
   pinned main/candidate builds across the required physical rows (run on
   `main`, nightly, release and explicit perf branches — not blocking docs-only
   commits or local `pre-push`, [ADR-0064](../../adr/0064-architecture-review-hardening.md)).
   Qualify delivered launch/idle, inert extension and synthetic bridge/workload
   cases now; group I adds real inference workloads before qualification.
2. Measure noise/repeatability and protect applicable absolute/regression budgets.
   Keep synthetic fixtures, workload, OS/tool, power and build/source identities
   explicit. Initial new-workload baselines do not substitute for existing comparisons.
3. Extend the PERF-09 GitHub Actions `device-lab` runs (task P15/017b, on `main`,
   nightly, release and explicit perf branches — never blocking local
   `pre-push` or docs-only commits, ADR-0064), and verify that P09's `docs-only`
   / `pre-app` scope check uses `tools/repo affected` (`009`) rather than a
   temporary `docs/` filter. Validate outcome, the two required floor rows
   (`floor-mobile` + `floor-mac`, ADR-0065), comparison identities and
   exploratory evidence; reject app-affecting missing or inconclusive inputs. No
   custom evidence service.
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

The existing native runner enforces PERF-09 on `main`, nightly, release and
perf branches in CI (and on demand via `perf-check`), with comparable 2-device
physical evidence and reproducible failures on the named defects.
