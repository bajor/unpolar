# perf-check Feature Map

Verification journeys covered by `.agents/skills/perf-check/SKILL.md` (created via `create-verification-skill`, task `P09`).

| Feature | Scope | File |
|---|---|---|
| Physical Launch & Idle Baseline Capture | `floor-mobile` (`iPhone18,4` first, `iPad15,3` fallback) + `floor-mac` (`Mac16,12`) XCUITest measurement & baseline selection | [launch-idle-baseline.md](launch-idle-baseline.md) |
| Past-Threshold Regression & Cause Investigation | Regression/improvement detection, parent rerun / profiling, `cause` attribution, and sanitized `performance/profiles/` | [regression-and-cause.md](regression-and-cause.md) |
| Scope, Append-Only History & Live CI Modes | `docs-only` exclusion, evidence-only commits, append-only enforcement, and two-mode `make check-r1-performance` | [scope-and-history.md](scope-and-history.md) |
