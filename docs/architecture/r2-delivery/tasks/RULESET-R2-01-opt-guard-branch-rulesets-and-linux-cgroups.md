---
type: Issue
id: "RULESET-R2-01"
trail: R2
release: R2
repository: github.com/bajor/unpolar-architecture
depends_on: ["OPT-GUARD-R2-01"]
owner_gate: true
status: Deferred
---
# RULESET-R2-01. Configure GitHub Branch Rulesets for `OPT-GUARD-01` on `unpolar-inference`, add automated ruleset drift audit, and verify Linux cgroups v2 delegation

**[user requirement, 2026-12-28 UTC; Deferred to R2 after `OPT-GUARD-R2-01`, gating `REL-R2-01` and `R3-00a`; [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)]**
Operationalize the external GitHub repository settings and Linux host cgroups
controls that repository commits in `OPT-GUARD-R2-01` cannot enforce on their
own, preventing candidate `opt/*` branches from bypassing
`verify-opt-trial-guard`, force-pushing/deleting pre-run prediction manifests,
or exhausting host RAM during parallel formal verification.

## Read first

- [ADR-0094](../../adr/0094-r2-autonomous-perf-hillclimbing-guardrails-and-r4-linux-multitrack-factory.md)
  and [ADR-0095](../../adr/0095-swap-r3-r4-apple-first-opt-rulesets-and-device-reachability.md)
- [Task OPT-GUARD-R2-01](OPT-GUARD-R2-01-autonomous-perf-hillclimbing-guardrails.md)
- [`opt-trial-guard.example.yaml`](../../specs/opt-trial-guard.example.yaml)
- [`inference-ci.example.yml`](../../specs/inference-ci.example.yml)
- [Gate `OPT-GUARD-01` in section 20.3](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **GitHub Branch Rulesets on `github.com/bajor/unpolar-inference` (owner action):**
   - **`main` ruleset:**
     - require pull request before merging (no direct pushes bypassing CI);
     - require status checks by exact name: `ci-gate`,
       `verify-opt-trial-guard`, and `policy-approval` (via GitHub Environment
       `protected-paths` for `POL-01`);
     - require strict up-to-date branch before merge;
     - configure required workflow / ruleset pinning to trusted `main` (where
       supported on the owner's GitHub tier; otherwise record the exact
       supported enforcement level and verify trusted-base checkout in
       `verify-opt-trial-guard`);
     - block force-push and branch deletion on `main`.
   - **`opt/**` ruleset:**
     - block **force-push** (`non_fast_forward`) AND **restrict branch
       deletions** on `opt/**` (including `opt/linux-frontier`,
       `opt/rejected-trials`, and `opt/<trial-id>`) so pre-Tier-4 prediction
       manifests pushed to `origin/opt/<trial-id>` form an immutable git
       witness;
     - do NOT require PR status checks on direct pushes to `opt/<trial-id>` so
       agents can push the pre-Tier-4 prediction manifest before running
       Tier 4 benchmarks.
   - **`promote/**` ruleset (owner-only promotion branches):**
     - restrict branch creation and push on `promote/**` strictly to the
       repository owner / maintainers (so autonomous agents cannot forge a
       `promote/r3-*` or `promote/r4-*` branch name to obtain
       `--allow-pol01-profile-scoping`);
     - block **force-push** (`non_fast_forward`) AND **restrict branch
       deletions** on `promote/**`.
2. **Automated ruleset drift auditor (`tools/check_rulesets.py`):**
   - Implement a read-only `gh api` audit script verifying live GitHub
     rulesets on `github.com/bajor/unpolar-inference` against
     `perf/opt-trial-guard.yaml` (`require_ci_job_in_main_branch_ruleset`,
     `forbid_force_push_on_opt_branches_in_ruleset`,
     `forbid_branch_deletion_on_opt_branches_in_ruleset`,
     `restrict_promote_branches_to_owner_in_ruleset`, and
     `forbid_force_push_and_deletion_on_promote_branches_in_ruleset`), failing
     closed with an explicit diff if any required check, owner-only promotion
     restriction, or non-force-push/deletion rule is missing or weakened.
   - Wire `tools/check_rulesets.py` into `REL-R2-01` release sign-off and
     `next-ticket-r3 --doctor` (`R3-00a`).
3. **Linux user-session cgroups v2 delegation verification (`MemoryMax=10G`):**
   - Verify (or document the exact reproducible provisioning command and
     doctor check for `R3-00a` if `linux-opt-host` is brought online after R2)
     that `systemd-run --user --scope -p MemoryMax=10G -- true` succeeds on
     `linux-opt-host` with cgroups v2 memory controller delegated to the
     unprivileged agent user (`Delegate=cpu cpuset io memory pids`), proving
     `tools/formal-lock` (`2` slots × `10 GiB <= 20 GiB`) cannot be silently
     bypassed on the `32 GiB` Ryzen server.

## Verification and acceptance

- Live `tools/check_rulesets.py --repo bajor/unpolar-inference --json` passes
  with `status: ok`, confirming `main` (`verify-opt-trial-guard`, `ci-gate`,
  `protected-paths`), `opt/**` (block force-push + restrict deletions), and
  `promote/**` (owner-only creation/push + block force-push + restrict
  deletions) rulesets are active.
- Negative test: a seeded force-push attempt to a disposable `opt/ruleset-canary`
  branch and a seeded branch deletion attempt are both rejected by GitHub
  server-side rulesets (after which the owner cleans up the canary via
  maintainer bypass or leaves it documented).
- Linux cgroups v2 `MemoryMax=10G` delegation check is either verified live on
  `linux-opt-host` or wired as a hard blocking check in `R3-00a`'s
  `next-ticket-r3 --doctor`.

## Stop conditions

Do not start before `OPT-GUARD-R2-01` is `Done`. Never relax
`verify-opt-trial-guard`, non-force-push on `opt/**`, or branch-deletion
protection on `opt/**`.
