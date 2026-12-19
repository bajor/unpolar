---
type: Architecture View
status: Proposed
---
# 17. Entire provenance and verification evidence

**[design choice, amended by [ADR-0070](adr/0070-github-hosting-and-github-actions-cicd.md)]**
Entire records intent, checkpoints, Trails (`--project gh/bajor`), and review.
It is provenance, not proof of software correctness. Only executed GitHub
Actions checks and recorded observations satisfy verification requirements. An
Entire checkpoint ID or transcript contains development history, not a test
pass.

## Settings to preserve

Capture is enabled for the agent harnesses in use; checkpoint push is manual.
Check the current state with `entire status --json` instead of trusting a copy
here. Do not change capture, push or auth settings without the user. A public
code origin is not a private checkpoint store: before anyone pushes checkpoints,
an owner confirms where they go and who can read them.

## Requirement-to-merge chain

```text
Legend: --> traceable reference, not proof of correctness

[requirement] --> [contract] --> [feature implementation + local map/skill]
                                      |
                          [executed GitHub Actions checks]
                                      |
               [GitHub Actions artifacts: xcresult, perf, traces]
                                      |
              [pre-push independent review; findings from others]
                                      |
                     [current-revision human merge decision]
```

Every feature change links its REQ IDs, the GitHub Actions run for its head
commit, perf or debugging artifacts where applicable, review findings and the
human merge decision. CI uses synthetic fixtures only, so artifacts hold no
user content.

## Working rules

The step-by-step workflow for agents is in each repository's `AGENTS.md`
([this repository](../AGENTS.md), [product template](../agents/unpolar/AGENTS.md)).
The rules below are the ones that concern Entire:

1. **Read before acting.** Inspect `entire agent-help` and
   `entire status --json`, and read the installed help before an unfamiliar
   operation.
2. **Recorded intent.** Retrieve it with scoped search and Graph. Cloud search
   may lack private or unuploaded history; report missing coverage explicitly.
3. **Trails (`--project gh/bajor`).** Reuse the trail that already holds an
   intent. Cross-repository work uses separate branch changes across
   `github.com/bajor/*` repositories. GitHub-backed trails use GitHub Actions
   checks and GitHub Branch Rulesets as merge authority; do not pass
   `--delete-branch` or `--no-delete-branch` to `entire trail merge` (GitHub's
   `delete_branch_on_merge` handles branch cleanup).
4. **Checkpoints.** Commits capture the session automatically. No manual
   checkpoint creation or automatic transcript push is authorized.
5. **Publication.** Publish commits with the host's workflow, update the trail
   description without losing product requirements, and give the full change
   or PR URLs.
6. **Review (runs before step 5).** Review the final local commit independently before every push;
   no review runs after a push. Post machine feedback on a trail as findings,
   not comments. Fix a finding and re-review the fix before pushing it; an iOS
   feasibility finding is not closed by writing a future experiment.
7. **Merge.** Inspect the current host gates and the exact candidate's
   evidence. An authorized merge uses supported host operations, the required
   gates and the repository's policy of no merge commits and no squash merges.
   In R1, `unpolar-pin-bump` (`078c`) runs manually or on a weekly schedule
   ([ADR-0064](adr/0064-architecture-review-hardening.md)), merging only a
   MINOR engine pin bump that PIN-01 accepts once every gate passes
   ([ADR-0052](adr/0052-engine-releases-flow-into-the-app.md)).

## Supplementary evaluations

Architecture, contract, test-quality and security reviewers inspect concrete
changed source and evidence. Suggested questions:

- Can an alias evade ownership?
- Can a changed map redefine expected behavior?
- Were tests or proof bounds weakened?
- Does a model or runtime change invalidate cached classifications?
- Can a green pipeline omit a required job or replay stale results?

An evaluation returns file and line, the violated rule, the concrete failure
and a fix or evidence request. Evaluations are advisory supplements to the
deterministic mandatory gates, not a replacement for them.

GitHub Rulesets and Entire integration details are in
[section 24.7](24-github-actions-automation.md#247-github-rulesets-and-entire-integration-ghbajor).

**Acceptance:** an independent reviewer can follow every required artifact and
verify executed outcomes for the exact candidate. Missing evidence, inaccessible
results, stale findings or disabled mandatory gates prevent readiness. Planned
privacy/gate configuration is clearly distinguished from the observed snapshot.
