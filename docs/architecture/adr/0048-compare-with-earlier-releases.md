---
type: ADR
status: Proposed
amends: "0027, 0047 (decision 7, the reading of 'metrics', and one rejected option)"
amended_by: "0055 (deferred until after DSS 2027), 0058 (Premium-only in R2+), 0064 (HateCheck prediction cache), 0081 (compares a release with the project's earlier releases)"
---
# ADR-0048: Compare a trained model with the user's earlier releases

**Amended on 2026-12-06–09 by [ADR-0055](0055-inference-only-until-dss-2027.md), [ADR-0058](0058-premium-collection-and-training.md), and [ADR-0064](0064-architecture-review-hardening.md):**
training, model comparison, and Premium model history are deferred to R2+ Premium after DSS 2027.

## Context

[ADR-0047](0047-measured-training-and-premium-model-history.md) measures
every trained model against its original, the starting model the run trained
from, and releases it only when the measurement shows it is no worse. It
chose that reading of "the original one" over "the personal model delivered
before", and it decided that the app shows each record and ranks nothing,
because the records of two runs are measured on different test pairs.

**[user requirement, 2026-11-30]** After reading that result the product
owner said: "We need some metrics to test whether the fine-tuned model
performs better than the previous one or the best one."

ADR-0047 does not answer that question, for three reasons:

- Every run trains from the starting model again
  ([section 8.8](../08-ml-architecture.md#88-personal-training-from-clustered-marks)
  step 7), so the original is never the model trained before.
- Its rule tests "no worse within a margin", not "better".
- Its records cannot be compared across runs, and it rejected measuring kept
  releases again on newer test pairs.

One property of ADR-0047 makes the comparison possible without a new split.
A pair is a test pair by a hash of the `group_id` of its own marked row, so
a test pair of one snapshot is a test pair of every later one to the same
destination, and no earlier model trained from such a snapshot trained on a
pair that is a test pair today.

The owner was offered two ways to use the comparison: report it, or release
a retrained model only when it is shown to be better than the previous one.
The owner chose to report it.

## Decision

**[user requirement, 2026-11-30; design choice where marked]** The design is
in [section 8.9](../08-ml-architecture.md#89-measurement-against-the-original).
This record keeps the decisions and their reasons.

1. **`measure` also measures the user's earlier releases.** A run is given
   zero or more earlier releases that the same framework trained for the
   same user: in Premium every delivered release it still keeps, in a
   self-hosted run the release files the user passes. Each one that
   qualifies answers the test decisions and the retention suite of this
   run, as the tuple a device would run, on the same items as the new
   model. One that does not qualify, or cannot be served, is listed as not
   compared with a reason from a fixed set, and never fails the run: the
   verdict is computed first.
2. **Each statistic gets one of three labels.** For each gated statistic the
   framework takes the difference, new model minus earlier release, on the
   bootstrap draws of the verdict. The label is `better` when the 5th
   percentile of the differences is above zero, `worse` when the 95th is
   below zero, and `cannotTell` otherwise. There is no margin.
3. **The previous and the best are named.** The previous release is the
   compared release created last. The best earlier release is the compared
   release with the highest separation on this run's test pairs. Both are
   decided for each profile, because the user chooses a model on each
   device.
4. **The comparison is reported and decides nothing.** It is written into
   the measurement record and the run report. The verdict, the release rule
   and `package` are unchanged, and they are the same for any set of earlier
   releases, including none. A model labelled `worse` than its previous
   release is still released when it is no worse than its original.
5. **The app shows the comparison and never acts on it.** The model screen
   shows the labels and the two marks. Premium's model history also shows
   how each kept release measured on the newest run's test pairs. Premium
   and the app never activate, preselect, hide, remove or withhold a
   delivered release by a measurement or a comparison. The history stays
   ordered by date.
6. **One rule for every producer.** The comparison is part of the open
   framework's `measure` command, so a self-hosted user gets the same
   labels as a Premium user (REQ-PREMIUM-SAME-TOOLS).

### What the owner approved, and what this record adds

| Point | Status |
|---|---|
| Measure the previous and every kept release on the current test pairs, next to the new model | Approved by the owner on 2026-11-30 |
| A three-way result for each statistic: better, worse or cannot tell, at 95% confidence | Approved by the owner on 2026-11-30 |
| "Best" means the highest separation on the user's own marks | Approved by the owner on 2026-11-30 |
| The app shows the comparison and never activates a model by it; the release rule stays the comparison with the original | Approved by the owner on 2026-11-30 |
| Each direction is tested one-sided at 95%, with the percentile the verdict already uses, so two equal models get some label on one statistic in about 10 runs in 100, and on one of the three statistics more often | **[design choice]**, for the owner to confirm |
| No margin: a model that is better by any amount the test can show is `better` | **[design choice]**, for the owner to confirm |
| On a tie the newer release is the best | **[design choice]** |
| A release is compared only when its record names the split rule of this run; any other is listed as not compared | **[design choice]** |
| A self-hosted user passes the earlier release files by hand, and the framework cannot check whose data they were trained on | **[design choice]** |
| Earlier releases are asked the filters of today's snapshot | **[design choice]**, for the owner to confirm |
| A release that cannot be read or served is listed as not compared, and the run goes on | **[design choice]** |

### Options rejected

- **Release a retrained model only when it is shown to be better than the
  previous one.** Offered to the owner and not chosen. On a small test set
  "better" can rarely be shown, so most retrained models would be withheld
  **[assumption]**.
  The history could also never hold a model that measured lower than an
  earlier one, which the owner asked to keep available.
- **Release only when no worse than the previous one, within the margin.**
  Each release could then lose up to one margin against the last, so a
  series of releases could lose several margins against the first while
  every step passed.
- **Compare the numbers in the records of earlier runs.** They were measured
  on other test pairs, with other filters, so the difference between two
  such numbers mixes the models with the data.
- **One score or one ranking over the three statistics.** It needs weights
  that nobody has a basis for. The record keeps the three labels apart, and
  "best" uses one named statistic.
- **A two-sided 95% interval for the label.** It gives a wrong label less
  often and `cannotTell` more often. The one-sided percentiles were chosen
  because the verdict already computes them and because a wrong label
  blocks nothing. The owner can ask for the stricter rule.
- **A label between every two kept releases.** The number of tests grows
  with the square of the history, and the owner asked about the new model.
- **Compare with the model a device runs.** The pipeline does not hold it.
  A self-hosted user can pass that release to `measure` when it is one of
  their own.

## Consequences

- Section 2 adds REQ-MODEL-COMPARISON and extends
  REQ-PREMIUM-MODEL-HISTORY. Rule 1 of this repository's `AGENTS.md` changes
  with them.
- In ADR-0047, "never rank, recommend" in decision 7 becomes "never
  activate, preselect, hide, remove or withhold" a delivered release,
  "without ranking" in its Verification goes with it, the reading of
  "metrics" as "ranks nothing" is replaced, and the rejected option
  "measuring every kept release again on the newest test pairs" is adopted.
  Its reading of "the original one" stands for the release rule, by the
  owner's choice.
- The measurement record gains a Comparisons part and the digest of the
  split rule. The release schema does not change: a release still lists
  the record by one digest.
- `measure` gains one input, the earlier releases. It is not a setting: no
  statistic of the verdict depends on it (MEAS-03).
- The comparison has limits, listed in section 8.9 and accepted in
  [section 18](../18-risks-and-unknowns.md). Labels can be wrong by chance,
  and more often with a longer history. An earlier release may have trained
  on a row linked to a newer test pair, which usually raises its values and
  can lower them. The best of several measured values overstates, which
  leans against the new model. With few test pairs most labels are
  `cannotTell` **[assumption]**.
- The comparison rests on `group_id` values that stay stable across exports
  to one destination, as the split already does. Section 32.3 states that
  stability and still has to define what one group holds. A release trained
  from an export to another destination has other `group_id` values and may
  have trained on today's test pairs. `measure` cannot detect it until a
  snapshot carries an identifier of its destination scope, which section 18
  asks the export owner to add.
- A Premium job pins the digests of the releases it compares with, because
  they enter the record and so the release digest. Removing one release
  leaves its digest and measured values in the records of later releases
  and runs until those are removed too.
- Every compared release is served again in every run, so the cost of
  `measure` grows with the number of kept releases
  **[assumption: unmeasured]**.
- A record still holds numbers and digests only. The comparison names an
  earlier release by its digest and creation time. Premium serves the kept
  releases again on data it already keeps: no new data and no new
  recipient. Its DPIA has to cover that processing
  ([section 31.1](../31-privacy-consent-and-legal-notices.md#311-what-the-developer-receives)).

## Verification

MEAS-03 and MEAS-02 in [section 20](../20-enforcement.md#203-gate-catalog).
MEAS-03 runs in the training repository: property tests that the verdict
and the gated statistics are the same for any set of earlier releases, that
each label follows its percentile rule, that the previous and the best are
chosen by their rules, and that a release with another split rule is not
served; a command test in which an earlier release fails to serve and the
run ends with the same verdict; and the guide's example, run a second time
with the first run's release. MEAS-02 covers the app: it shows the labels and the marks, keeps
the history ordered by date and never activates by them. TRACE-01 requires
tagged tests for REQ-MODEL-COMPARISON.
