---
type: Issue
id: "R7-05"
trail: R7-FT
release: R7
repository: github.com/bajor/unpolar-post-training
depends_on: ["R7-01", "L1-05"]
status: Deferred
---
# R7-05. R7 strictly local (off-app) AI pair-to-question labeling pipeline (`ATTR-01`)

**[user requirement, 2026-12-26 UTC; Deferred to R7; [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)]**
Implements the auditable, strictly local offline AI pair-to-question labeling
command (`local-training attribute`) in
`github.com/bajor/unpolar-post-training` (off-app, zero external LLM APIs,
zero pipeline uploads) that maps each exported `(disliked_post,
random_previous_ok_post, active_filters_snapshot)` pair to the specific filter
question(s) available at capture time in its snapshot, producing clean
per-question training pairs and quarantining ambiguous or conflicting items.

## Read first

- [Task R7-01](R7-01-r7-local-collection-attribution-and-generalization-design.md)
  (attribution contract and `r6-local-export.schema.json`)
- [ADR-0087](../../adr/0087-r5-local-opt-in-collection-ai-attribution-and-generalization-guard.md)
- [Section 8.8: Open model tuning](../../08-ml-architecture.md#88-open-model-tuning-on-public-datasets)
- [ATTR-01, TOOL-01 and REL-01 in the gate catalog](../../20-enforcement.md#203-gate-catalog)

## Deliver

1. **Attribution command (`local-training attribute`):**
   - Reads pre-staged, SHA-256-verified `labeling_teacher` weights (downloaded
     separately by `local-training fetch-artifacts` with zero user data read)
     and a validated `r6-local-export.schema.json` bundle, and for every pair
     evaluates the disliked post and paired control post strictly against the
     questions present in that pair's own `active_filters_snapshot` (never
     inventing new questions or suggesting filters).
   - Single-question fast path: when a snapshot contains exactly 1 active
     question, still runs a consistency/sanity check (flagging/quarantining
     obvious contradictions where the control post matches the hiding criterion
     stronger than the disliked post).
   - Multi-question attribution (2–9 active questions): runs a structured,
     auditable AI labeling/attribution prompt/verifier **exclusively on the
     `R7-01`-pinned local on-machine open-weights `labeling_teacher` model**
     (`LIC-01` approved with output-use permission, recording
     `attribution_model` and `attribution_model_digest` in the output report)
     behind a typed `LocalTeacherPort` (allowing CI to inject a lightweight
     deterministic fixture teacher marked `fixture: true`, refused by release
     packaging, without downloading multi-GB weights in CI), with **zero cloud
     attribution backend, zero external LLM API flags or client code, and zero
     outbound network calls** (users may still optionally run `local-training
     scrub` locally beforehand for defense-in-depth), outputting per-question
     matches `(question_id, question, answers, hiding_answers, positive_text,
     negative_text, attribution_confidence, attribution_rationale)`.
2. **Explicit quarantine for ambiguous or conflicting pairs:**
   - Any pair whose attribution confidence falls below the `R7-01` threshold,
     whose disliked and control posts cannot be cleanly separated for a
     question, or whose snapshot has zero matching questions is routed to an
     explicit `quarantined` output with its reason — never silently dropped or
     silently forced into a wrong question.
   - Emits a structured attribution summary report (total pairs, attributed
     per question, quarantined counts by reason, post-dedup split readiness vs
     `M_min`), writing only aggregate counts, codes, digests, and output file
     paths to stdout/stderr — never printing raw post text, filter text,
     `attribution_rationale`, or quarantine item text to the console.
3. **Golden multi-question EN+PL benchmark (`ATTR-01`):**
   - Add synthetic EN and PL multi-question fixture bundles (known ground-truth
     question mapping + seeded ambiguous/conflicting pairs) verifying precision,
     recall, quarantine accuracy, strict schema compliance, and deterministic
     parsing under `make check`.

## Verification and acceptance

- `ATTR-01` passes in `github.com/bajor/unpolar-post-training`:
  - Valid single-question and multi-question EN+PL fixtures attribute each pair
    to its ground-truth question within the `R7-01` precision/recall thresholds.
  - Seeded ambiguous, out-of-snapshot, and inverted-control fixtures are
    quarantined with explicit reasons and excluded from attributed training
    outputs.
  - Offline and console-privacy enforcement checks pass in `make check`:
    (1) CLI option allowlist rejects any cloud/external-LLM-API flag,
    (2) static import & lockfile denylist rejects external LLM SDKs (`openai`,
    `anthropic`, `google-genai`, `litellm`, `cohere`, `mistralai`) and HTTP
    clients in `attribute` (with a seeded forbidden-import fixture that fails),
    (3) a socket-blocking test harness executes `local-training attribute` with
    all outbound `socket.connect`/DNS calls denied (with a seeded
    outbound-socket fixture that fails), and (4) a stdout/stderr leak test
    asserts zero raw post text, filter text, `attribution_rationale`, or
    quarantine item text appears on stdout/stderr (including on validation
    errors, with a seeded leak fixture that fails).
  - No attribution code or dependency enters `github.com/bajor/unpolar`
    (`REL-01`).

## Stop conditions

Do not bundle attribution code in the Apple app (`REL-01`), do not add any
cloud/external LLM API backend or send user data off-machine, do not synthesize
or suggest new user filters, and do not silently coerce low-confidence pairs
into training data.
