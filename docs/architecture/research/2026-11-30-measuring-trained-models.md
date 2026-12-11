---
type: Research
status: Applied to sections 2, 8, 14, 18, 20 and 32 on 2026-11-30
---
# Research: measuring trained models against their original without annotators (2026-11-30)

**Question (product owner, 2026-11-30).** The plan had no measurement in the
training pipeline or in Premium. Which objective metrics can the pipeline
measure, so that it releases no model that degraded over the original one,
without bringing back annotators?

**Answer.**

1. **The labels already exist.** Every minus stores a marked item and one
   item the user scrolled past. The mark is produced by the user's own
   behaviour before any training, so a statistic computed from it by a fixed
   procedure is objective in the sense the owner asked for: no person and no
   model assigns it for the measurement (section 3).
2. **Two statistics on held-out pairs keep the order of two models although
   the "no" side is only unlabeled:** the area under the ROC curve and
   balanced accuracy (section 3). Precision has no such guarantee.
3. **A third statistic guards what training did not target:** the same
   separation on a public test suite with published labels, HateCheck,
   whose Polish part the license register already approves (section 4).
4. **"Degraded" needs a rule that works on small test sets.** A
   non-inferiority rule with a paired bootstrap puts the burden of proof on
   the trained model, and requiring all three statistics to pass needs no
   correction for testing three times (section 5).
5. **basal's pinned tools already split by group, hold out a quarter, refit
   the temperatures and serve calibrated probabilities** **[verified]**.
   Their own before and after accuracy is not a valid gate (section 2).
6. **Two constants cannot be taken from the literature:** the margins and
   the minimum number of test pairs. A study on approved public data sets
   them before R3 (section 7). No value is invented here.
7. **The same test pairs can compare a new model with the user's earlier
   ones.** The owner asked for that after reading the first six answers.
   The split fixes test pairs by their own identifiers, so no earlier model
   trained from an export to the same destination trained on today's test
   pairs, and each statistic gets one of three labels: better, worse or
   cannot tell (section 9).

Tags: **[verified]** means the source was opened on 2026-11-30 and says
this; **[computed]** shows its formula or the equations it follows from;
**[design choice]** is a proposal; **[assumption]** is unmeasured. Nothing in
this note was measured on a model.

## 1. Sources and pinned revisions

| Source | Used for | How it was checked |
|---|---|---|
| basal engine, tag v2.8.1, commit `50ce7997520b336e214d6f916aa3e0e4ed83cdc7`: `docs/FINETUNE.md`, `docs/CALIBRATION.md`, `basal/finetune.py`, `basal/calibrate.py` | Section 2 | Read in a local checkout of that commit |
| [HateCheck](https://github.com/paul-rottger/hatecheck-data) and [Multilingual HateCheck](https://github.com/rewire-online/multilingual-hatecheck): `README.md`, `LICENSE`, the case files; the papers ([2021](https://aclanthology.org/2021.acl-long.4/), [2022](https://aclanthology.org/2022.woah-1.15/)) | Section 4 | Raw files and paper PDFs opened; case counts recounted from the released CSV files |
| The publications cited in sections 3 to 6 and 8 | Those sections | Each opened at the linked address, some through an Internet Archive capture of the publisher's page. Read as abstract only: DeLong 1988 and Hanley and McNeil 1983. A claim no opened source supports is marked or left out |

## 2. What basal's tools already measure

**[verified, basal at `50ce7997`]**

- `basal-finetune` splits the labelled lines by `group` (or `id`) into a
  training part and a held-out part of 25% (`--holdout`), by a SHA-1 hash of
  the seed and the group, so "no group is on both sides". It writes the
  held-out lines to `heldout.jsonl` (`docs/FINETUNE.md`, step 1;
  `basal/finetune.py`, `in_holdout` and `split`).
- It reports "top-1 accuracy on the held-out decisions before and after, in
  the model's given option order", printed and written to `finetune.json` as
  `top1_before` and `top1_after`, over at most 200 held-out decisions
  (`--eval-max`), scored on the PyTorch model before it is merged and
  exported (`basal/finetune.py`, `accuracy` and `main`).
- It says why the held-out part exists: "Calibrating on lines the model
  trained on makes it over-confident, which is why the split is done for
  you" (`docs/FINETUNE.md`, step 5).
- `basal-calibrate` splits its input again "by a hash of their group into
  FIT (70%) and CERT (30%)", fits one temperature per question type on FIT
  and reports on CERT. Its expected calibration error uses 10 bins and its
  bounds are one-sided at 95% (`docs/CALIBRATION.md`, "Method" and
  "Output"). "50 FIT decisions, about 72 labelled ones, fit it fully"
  ("How many items").
- `basal-calibrate --report-only` prints accuracy and calibration error for
  a model on labelled lines without writing a file, and `--save-rows` writes
  each decision's uncalibrated probabilities (`docs/CALIBRATION.md`,
  "Usage").
- The guide plans on "at least 500 training decisions per question type,
  then 300 or more that the model never trains on", and warns: "A model
  adapted on a narrow set can answer worse outside it: check it on a few
  requests of other kinds before relying on it for those"
  (`docs/FINETUNE.md`, "What you need" and "What to expect").

**What follows [design choice].**

- The framework does not need its own model runner. Both tuples are served
  by `basal-serve --mode gguf` with their calibration files, as the
  distillation step already requires for the Mac model, and the statistics
  are arithmetic over the returned probabilities.
- `basal-finetune`'s before and after accuracy cannot gate a release, for
  three reasons. It is computed on the quarter that then fits the
  temperatures. It scores the weights before export and quantization, not
  the tuple a device runs. And it scores the top answer against a gold
  answer that, in unpolar's examples, the Mac model partly chose itself: the
  hiding answer it found most probable for a marked row
  ([section 8.8](../08-ml-architecture.md#88-personal-training-from-clustered-marks)).
- The measurement therefore needs a third part that neither training nor
  calibration reads: the test pairs.
- basal's own planning figures are larger than many users' data will be
  **[assumption]**. That is a reason to state a minimum and release nothing
  below it, not a reason to measure on the calibration part.

## 3. Which labels exist, and which statistics survive their noise

**The labels.** A marked row is an item the user asked to see less of. Its
OK sample is "a random item the user scrolled past on the same site without
marking it" ([section 2.0](../02-product-business-architecture.md#20-product-intent-and-user-control)).
The first is a positive the user chose. The second is not a chosen negative:
the user may not have read it, and would have marked some of them. In the
literature this is learning from positive and unlabeled data.

**What unlabeled negatives do to common statistics.**

- **[verified]** Menon, van Rooyen, Ong and Williamson
  ([ICML 2015](https://proceedings.mlr.press/v37/menon15.pdf)) study labels
  in which each observed class is a mixture of the true classes, with
  contamination rates alpha and beta whose sum is below 1. Positive and
  unlabeled data is the case alpha = 0, with beta the share of positives
  among the unlabeled items. For any classifier the balanced error on the
  corrupted labels is (1 - alpha - beta) times the clean balanced error plus
  (alpha + beta) / 2 (their proposition 1), and the area under the ROC curve
  obeys the same equation (their corollary 3). They also show that the
  balanced error is the only linear combination of the false positive and
  false negative rates with such a relation in general.
- **[computed, from those two equations]** The slope is positive, so the
  difference between two models on the corrupted labels is their clean
  difference times (1 - alpha - beta): the sign is kept and the size
  shrinks. A margin on the measured scale therefore stands for a larger true
  loss, margin / (1 - alpha - beta), and nobody knows beta for a user.
- **Scope of that result.** It is about populations, with contamination that
  does not depend on the item. On a finite test set both statistics still
  vary by chance, which section 5 handles, and a user who skips some kinds
  of posts unread breaks the second condition **[assumption]**.
- **[verified]** Elkan and Noto
  ([KDD 2008](https://cseweb.ucsd.edu/~elkan/posonly.pdf)) show that a
  classifier trained on positive against unlabeled examples gives
  probabilities that differ from the true ones by a constant factor, when
  the labelled positives are selected completely at random from all
  positives, and that it can be used unchanged to rank examples.
- **[verified]** Jain, White and Radivojac
  ([AAAI 2017](https://arxiv.org/abs/1702.00518)) give the corrections that
  turn the area under the curve and the precision measured against unlabeled
  data into their true values. Both need the share of positives among the
  unlabeled items; recall can be estimated directly.
- **[verified]** Measuring a ranking on held-out implicit feedback, with the
  area under the curve over pairs of one held-out positive and one unobserved
  item, is established practice in recommender systems (Rendle,
  Freudenthaler, Gantner and Schmidt-Thieme,
  [UAI 2009](https://arxiv.org/abs/1205.2618)), who note that unobserved
  items "are a mixture of real negative feedback" and missing values.

**The two personal statistics [design choice].**

- *Separation.* **[verified]** The area under the ROC curve "represents the
  probability that a randomly chosen diseased subject is (correctly) rated
  or ranked with greater suspicion than a randomly chosen non-diseased
  subject" (Hanley and McNeil,
  [Radiology 1982](https://pubmed.ncbi.nlm.nih.gov/7063747/)). Here: the
  chance that a marked row gets a higher hide probability than an OK sample
  of the same filter. It needs no threshold, so it does not change when the
  user moves the threshold without training again.
- *Decision at the user's settings.* Balanced accuracy, one minus the
  balanced error: the mean of the share of marked rows covered and the share
  of OK samples left visible, at the filter's exported hiding answers and
  threshold. It is what the user would see. Because every test pair holds
  one row of each kind, plain accuracy on the pairs is the same number
  **[computed]**; the statistic is defined as the balanced one so that it
  keeps the property above if the two kinds ever differ in count.

Precision is not used: no result protects it, and correcting it needs the
share of positives among the unlabeled items, which nobody knows.

**Why calibration statistics only inform.**

- **[verified]** The logarithmic and the quadratic (Brier) scores are
  strictly proper (Gneiting and Raftery,
  [JASA 2007](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf),
  section 3.1).
- **[verified]** Temperature scaling "uses a single scalar parameter",
  fitted on a validation set, and expected calibration error partitions
  predictions into equally spaced confidence bins (Guo, Pleiss, Sun and
  Weinberger, [ICML 2017](https://proceedings.mlr.press/v70/guo17a/guo17a.pdf)).
  The binned estimate is biased, more so "when the number of samples n is
  small or the number of bins B is large" (Kumar, Liang and Ma,
  [NeurIPS 2019](https://arxiv.org/abs/1909.10155)), and can over- or
  underestimate the true error (Roelofs, Cain, Shlens and Mozer,
  [AISTATS 2022](https://proceedings.mlr.press/v151/roelofs22a/roelofs22a.pdf)).
- With unlabeled negatives the probability a model should report is itself
  scaled by an unknown factor (Elkan and Noto, above), so a calibration
  score against these labels can prefer the wrong model. The Brier score and
  the calibration error are therefore recorded as diagnostics and gate
  nothing **[design choice]**.

## 4. The retention suite

**Why one is needed.**

- **[verified]** Fine-tuning can lower performance outside what was trained.
  Biderman and others ([TMLR 2024](https://arxiv.org/abs/2405.09673)) find
  that "LoRA better maintains the base model's performance on tasks outside
  the target domain" than full fine-tuning, and that in one of their
  settings a high-rank LoRA "forgets nearly as much as full finetuning".
  They measure forgetting as the accuracy on three benchmarks outside the
  fine-tuning data. Luo and others
  ([2023](https://arxiv.org/abs/2308.08747)) define forgetting as the average
  decrease from the initial model across such benchmarks, for models tuned
  on one task after another without LoRA.
- basal's own guide gives the same warning (section 2).
- The product promises that a personal model "can still be asked new ones"
  ([section 8.8](../08-ml-architecture.md#88-personal-training-from-clustered-marks)).
  The test pairs cannot show whether that still holds, because they ask
  only the trained filters.

**What the register already holds [verified, 2026-11-30].**

| Fact | HateCheck (English) | Multilingual HateCheck (Polish) |
|---|---|---|
| Repository | [paul-rottger/hatecheck-data](https://github.com/paul-rottger/hatecheck-data) | [rewire-online/multilingual-hatecheck](https://github.com/rewire-online/multilingual-hatecheck), ten languages, no English |
| Test cases | 3,728, in 29 functional tests | 3,815, in 27 functional tests |
| Labels | `label_gold`: hateful or non-hateful; 2,563 and 1,165 by a count of the released file | `label_gold`: hateful or non-hateful; 2,678 and 1,137 by a count of the released file |
| Who wrote them | The authors, from templates and by hand | "Hand-crafted by native-speaking language experts", one for each language; every case reviewed by three annotators |
| License | CC BY 4.0, in the `LICENSE` file | CC BY 4.0, in the `LICENSE` file |
| Stated use | "An evaluative tool for hate speech detection models" | "Primarily meant to be used as a diagnostic tool"; it "complements model evaluation on held-out test sets of real-world hate speech rather than substituting it" |

The register row named only the multilingual repository and called it
"Polish and English". The English cases are in the first repository, so the
row now names both
([section 14](../14-licensing-strategy.md#commercial-use-register)); the
English source is a new approval for the owner to confirm. Neither README
states the license; only the `LICENSE` files and the repositories' metadata
do. The files were read from the default branches on 2026-11-30 UTC, whose
heads that day were commits `3490854f969111a32c55c05f0d9788b471337fa9` (English) and
`a03f2caf2023a402d85064bda243e46d280408f0` (multilingual) **[verified]**.

**Use [design choice].** Each case is asked one fixed yes or no question in
its own language, and the statistic is the separation of section 3 against
the published labels, averaged over the two languages. The cases are test
sentences their authors wrote, so nobody labels anything for unpolar, and
the suite never trains, calibrates or distils a model. **[verified]** Most
cases come from templates (88.6% in the multilingual suite), and both files
name each case's template, so the bootstrap of section 5 draws whole
templates: cases of one template are not independent.

**Limits.** The suite asks one kind of question in templated sentences, in
two languages. A drop shows damage. A pass does not show that the model
answers other questions well, and its authors say as much. No approved
labelled set of real Polish posts exists
([section 18](../18-risks-and-unknowns.md)). A second suite can be added
only from the register, as a new metrics version.

## 5. Deciding "worse" on a small test set

**Compare on the same items.** **[verified]** When two curves come from
"tests performed on the same individuals, statistical analysis on
differences between curves must take into account the correlated nature of
the data" (DeLong, DeLong and Clarke-Pearson,
[Biometrics 1988](https://pubmed.ncbi.nlm.nih.gov/3203132/), abstract), and
the correction for pairing "can produce a considerable increase in the
statistical sensitivity" of the comparison (Hanley and McNeil,
[Radiology 1983](https://pubmed.ncbi.nlm.nih.gov/6878708/), abstract). Both
models therefore answer the same test pairs and the same suite cases.

**Paired bootstrap.** **[verified]** Draw test items with replacement, score
both systems on each draw, and read the interval of the difference from the
resampled differences (Koehn,
[EMNLP 2004](https://aclanthology.org/W04-3250/); Berg-Kirkpatrick, Burkett
and Klein, [EMNLP 2012](https://aclanthology.org/D12-1091/)); the percentile
interval is "the interval between the 100·α and 100·(1 − α) percentiles of
the bootstrap distribution" (Efron and Tibshirani,
[Statistical Science 1986](https://doi.org/10.1214/ss/1177013815)). It
applies to any statistic, with one implementation, and can resample whole
groups so that the pairs of a group, and every filter a pair is asked, stay
together.

**Its limit on small test sets.** **[verified]** The bootstrap "is less
effective for small test sets, as it assumes that the test set distribution
does not deviate too much from the population distribution" (Dror, Baumer,
Shlomov and Reichart, [ACL 2018](https://aclanthology.org/P18-1128/)). For
the difference of two paired proportions Newcombe
([Statistics in Medicine 1998](https://pubmed.ncbi.nlm.nih.gov/9839354/))
advises against the simple normal interval on small samples and recommends
score-based ones. One bootstrap is still chosen for all three statistics
**[design choice]**, because closed forms do not cover a mean over filters
with grouped rows; in return the minimum number of test pairs must be large
enough for its bound to hold, which the study of section 7 checks.

**Small test sets have little power.** **[verified]** "If an experiment's
test set is small, the minimum detectable effect (MDE) size may be large:
only large improvements will yield sufficiently powered comparisons" (Card,
Henderson, Khandelwal, Jia, Mahowald and Jurafsky,
[EMNLP 2020](https://aclanthology.org/2020.emnlp-main.745/)). Their table 2
estimates that a test set of 147 items detects, at 80% power, only a
difference above about 5 accuracy points, for models near 92 to 97%
accuracy; the figure does not transfer directly. For m forced-choice pairs
the standard error of the area is the square root of θ(1 − θ)/m, so "one
would need m = 100 pairs" for a standard error of 0.03 at θ = 0.9 (Hanley
and McNeil 1982, above). A user's test pairs will often be fewer
**[assumption]**.

**Who carries the burden of proof.** **[verified]** A non-inferiority
comparison compares the confidence bound of the difference "with the NI
margin, M, which is specified in advance", and a margin chosen after the
results are known "would not be sufficient" (FDA,
[Non-Inferiority Clinical Trials to Establish Effectiveness, 2016](https://www.fda.gov/media/78504/download)).
"Concluding equivalence or non-inferiority based on observing a
non-significant test result of the null hypothesis that there is no
difference ... is inappropriate"
([ICH E9, section 3.3.2](https://database.ich.org/sites/default/files/E9_Guideline.pdf)),
because that shows only "an absence of evidence of a difference" (Altman and
Bland, [BMJ 1995](https://doi.org/10.1136/bmj.311.7003.485)). The same
guidance requires that the reference itself is known to work. Here it is
not: a model that is no worse than an original which answers the user's
filter badly still passes. The rule compares; it sets no floor.

| Rule | With few test pairs | With many test pairs | Needs |
|---|---|---|---|
| Withhold only when the model is shown to be worse | Releases almost everything, because little can be shown | Withholds any real loss | Nothing |
| Withhold when the measured value is lower | Withholds or releases by chance | Withholds any real loss, however small | Nothing |
| **Withhold unless the model is shown to have lost less than a margin (chosen)** | Withholds unless the model measured clearly better | Releases unless it lost more than the margin | A margin and a minimum |
| Withhold unless the model is shown to be better | Withholds nearly everything | Withholds a model that is exactly as good | Nothing |

The owner asked that a degraded model not ship. Only the third and fourth
rules bound the chance of releasing one, and the fourth also withholds a
model that merely held its ground, which the owner did not ask for.

**Three statistics, one decision.** **[verified]** "If Ri is a level-α test
of H0i, for i = 1, ..., k, then the intersection-union test with rejection
region R = ∩ Ri is a level-α test", and "there is no need for multiplicity
adjustment" (Berger and Hsu,
[Statistical Science 1996](https://doi.org/10.1214/ss/1032280304), theorem
1). A release needs all three statistics to pass, so each is tested at 95%.
The same source gives the price: such a test "can be quite conservative", so
three tests withhold more good models than one **[assumption: size of the
effect unmeasured]**.

**Scale [verified, secondary source; hypothetical inputs].** A published
power table for a non-inferiority test of two paired proportions, with a
margin of 0.05, a one-sided level of 5%, two methods that are both right on
80% of the cases and disagree on 10% of them, gives a pass rate of 0.14 at
20 pairs, 0.42 at 100, 0.68 at 200 and 0.83 at 300
([NCSS PASS documentation](https://www.ncss.com/wp-content/themes/ncss/pdf/Procedures/PASS/Non-Inferiority_Tests_for_the_Difference_Between_Two_Correlated_Proportions.pdf)).
A normal approximation gives nearly the same **[computed: the pass rate is
Φ(0.05 / (0.10 / n)^0.5 − 1.645), which is 0.17, 0.47, 0.72 and 0.86]**. So
a model that is exactly as good as its original is withheld more often than
not below about 100 test pairs at that margin, for one statistic alone. The
margin here is an example, not a proposal.

**Example [computed].** For the decision statistic each test pair scores
0, 0.5 or 1 for each model, so the difference per pair is between -1 and 1.
With 200 pairs, 50 decided better by one row and 10 worse by one row: mean
difference (50 - 10) x 0.5 / 200 = 0.100; variance 60 x 0.25 / 200 - 0.100^2
= 0.065; standard error (0.065 / 200)^0.5 = 0.018; lower bound 0.100 - 1.645
x 0.018 = 0.070. With 15 better and 13 worse: mean 0.005, standard error
0.013, lower bound -0.017. The normal approximation stands in for the
bootstrap in this example only.

**One test for one run.** **[verified]** "Reusing a holdout set adaptively
multiple times can easily lead to overfitting to the holdout set itself"
(Dwork, Feldman, Hardt, Pitassi, Reingold and Roth,
[NeurIPS 2015](https://arxiv.org/abs/1506.02629)). The statistics,
the split, the seed and the margins are therefore fixed constants with no
setting, and Premium runs one job for one snapshot and recipe. A self-hosted
user can still train twice on one snapshot; the bound then holds for each
run and not for the pair of them.

## 6. Splitting without leaks

- **Keep groups together.** basal splits by group so that "twins and one
  customer's lines stay together" (section 2). unpolar's rows carry a
  `pair_id` and a `group_id`
  ([section 32.3](../32-secure-training-model-delivery.md#323-version-1-dataset-and-provider-protocol)).
  A pair is never divided. The split unit is the group of the marked row,
  so a whole group is on one side and nothing is discarded to keep it
  together; only a pair linked to a test pair through its OK sample's group
  is kept out of training, calibration and distillation.
- **Near-duplicates across the split inflate results.** **[verified]** "The
  presence of overlap between the train and test datasets can lead to
  inflated results, inadvertently evaluating the model's ability to
  memorize" (Elangovan, He and Verspoor,
  [EACL 2021](https://aclanthology.org/2021.eacl-main.113/)); Barz and
  Denzler ([Journal of Imaging 2020](https://arxiv.org/abs/1902.00423))
  measure the same on image test sets. The framework removes exact and near
  duplicates among the marked rows it clusters, and keeps out of training
  every pair that holds a copy of a test pair's marked row or OK sample: the
  same popular post can be the OK sample of many pairs.
- **Split before anything reads the rows.** Clustering, the match of a
  cluster to a filter and the wording of a suggestion all read the rows. If
  test rows took part, they would shape the question they are later asked.
  The split needs only identifiers, so it comes first, and a test pair is
  given its cluster afterwards.
- **Calibrate and test on different parts.** Section 2 and the calibration
  source of section 3 both fit the temperature on a held-out part. A
  statistic read from that same part would describe the fit, so the test
  pairs are a third part.
- **A split that does not depend on the run [design choice].** A pair is a
  test pair when a hash of the `group_id` of its own marked row and a fixed
  salt falls below the test share. Nothing else enters the rule, so a
  growing snapshot cannot change it, and grouping keys are stable across
  exports to one destination. The same pairs are therefore test pairs in
  every later run, and no later model of that user trains on a pair an
  earlier model was tested on. It also means the split cannot be drawn again
  to get a better result. Two alternatives were rejected. A rule over every
  row joined by a pair or a group can flip when a new row joins two sets. A
  hash of the `pair_id` with every group mate kept out discards most of the
  data when groups are large: a pair of a group of g pairs would train with
  probability 0.8^g, which is 0.33 for g = 5 **[computed]**.
- **What the rule still depends on.** Section 32.3 defines `group_id` only
  as an opaque grouping key. With a few very large groups the test share is
  uneven, so the export has to say what one group holds before R3.
- **Random or by time.** **[verified]** "Random splits (and standard splits)
  consistently under-estimate error on new samples" (Søgaard, Ebert,
  Bastings and Filippova,
  [EACL 2021](https://aclanthology.org/2021.eacl-main.156/)), who report
  drift over time in an appendix. A split by time, testing on the newest
  pairs, might estimate the future better **[assumption]**, but would keep
  the newest marks out of every training run. The hash split is chosen; its
  optimism is an accepted limit **[design choice]**.
- **Shares.** One fifth of the groups for the test pairs and basal's quarter
  of the rest for the temperatures leave, when groups are alike in size, at
  most 0.8 x 0.75 = 0.6 of the pairs to train and 0.8 x 0.25 = 0.2 to
  calibrate **[computed]**, less the pairs kept out with the test pairs. The
  test share is a first choice that the study of section 7 may change.

## 7. The constants study

**Purpose.** Set the margin of each gated statistic and the minimum number
of test pairs, and confirm the test share, before R3. Until then `measure`
refuses to run. The ML owner runs the study; the product owner approves the
margins, because they define "worse".

**Why a study.** The sources of section 5 say that a margin must be fixed in
advance and justified. None can say what loss matters to an unpolar user, or
how often a good model passes at a given number of pairs. Both depend on
pico, on the training recipe and on the three statistics together.

**Inputs.** Only inputs approved in the register: Civil Comments
(CC0-1.0), whose label columns give, for each comment, the share of
annotators who assigned an attribute, and the retention suite. No user data.

**Procedure [design choice].**

1. Build pairs the way the app does: a positive is a comment above a fixed
   share for one attribute, and its OK sample is a comment drawn at random,
   so some OK samples are positives, as in real collection.
2. Train four kinds of run with the pinned recipe: a run on the real
   pairs, a run on pairs with the two sides swapped, which must be withheld,
   a run that changes nothing, whose candidate equals its original, and two
   runs on two random halves of the real training pairs, which give two
   models of equal expected quality with different answers.
3. For each run, compute the three statistics on many test sets of each
   size in a grid, drawn from a large held-out pool, with each candidate
   margin. Take the difference measured on the whole pool as the true one,
   and count how often the lower bound of a small test set lies below it:
   that is the bound's real coverage at that size, which should be about 95
   in 100.
4. Repeat step 1 with a higher and a lower share of positives among the OK
   samples, to check on real answers that the order of two models does not
   change, as section 3 predicts.

**Outputs.** One measurement record under `docs/measurements/` with the
pass rate of each kind of run and the coverage of the bound at each size and
margin; the smallest test set at which the bound holds and the swapped run
is released at most 5 times in 100; the margins at which the unchanged run
and the real run pass at the rates the owner accepts; how often the
comparison of section 9 gives a label between the two half runs, which
should be about 10 in 100 for one statistic, and how often it labels the
real run `better` against its original, at each size; and the constants
file of the training repository.

**What a failure changes.** If no margin gives an acceptable pass rate for
the real run at the sizes users are expected to have, the owner chooses
between a larger minimum, so that fewer users get a personal model, and
another rule from the table in section 5.

## 8. What production pipelines do

- **[verified]** In TensorFlow Extended, "if the new model's metrics meet
  developer-specified criteria relative to the baseline model (e.g. AUC is
  not lower), the model is 'blessed' (marked as good), indicating to the
  Pusher that it is ok to push the model to production"
  ([Evaluator guide](https://www.tensorflow.org/tfx/guide/evaluator)). The
  change is measured as an absolute or a relative difference from the
  baseline
  ([model validations](https://www.tensorflow.org/tfx/model_analysis/model_validations)).
- **[verified]** Breck, Cai, Nielsen, Salib and Sculley
  ([The ML Test Score, IEEE BigData 2017](https://doi.org/10.1109/BigData.2017.8258038))
  list a validation system that "must either bless the model or veto it",
  with absolute thresholds and incremental ones "compared to the previously
  released model".

None of these sources describes an interval: their thresholds apply to the
measured values. The design of section 8.9 is this practice with two
differences that come from unpolar's data: the baseline is the starting
model rather than the last release, and the decision uses an interval,
because a user's test set is far smaller than a production one.

## 9. Comparing with a user's earlier releases

**Question (product owner, 2026-11-30, after the first result).** "We need
some metrics to test whether the fine-tuned model performs better than the
previous one or the best one."

**What the gate gives and lacks.** The gate compares with the starting
model, and every run trains from it again, so no number says how a new
model stands against the one trained before. The records of two runs cannot
be subtracted: they are measured on different test pairs, and section 5
shows why a comparison has to use the same items.

**What makes the comparison possible.** The split of section 6 reads only a
pair's own identifiers, which stay the same across exports to one
destination. A pair that is a test pair today was a test pair, or did not
exist, when an earlier model was trained from an export to that
destination. Such a release can therefore answer today's test pairs without
having trained on them, and the paired bootstrap of section 5 applies
unchanged to the difference between the new model and each earlier one.
Identifiers differ across destinations, so a release trained from an export
to another destination may have trained on today's test pairs, and a
snapshot carries nothing by which `measure` could tell.

**What is not exact.** An earlier run kept out only the pairs linked to the
test pairs it had. A pair that trained an earlier model can be linked to a
test pair collected later, through its OK sample's group or a copy. That
earlier model then trained on a group mate or a copy of a row it is now
tested on, which the sources of section 6 show inflates a result. The
opposite also happens: a row that trained an earlier model as an OK sample
can be marked by the user later and return as the marked row of a test
pair, which counts against that model. The error usually favours the
earlier model and can go the other way **[assumption: size unmeasured]**.

**Three labels [design choice].** Between two trained models neither side
is a reference that the other must be shown to match, so one bound is not
enough. The design reads both ends of the bootstrap distribution of the
difference: `better` when the 5th percentile is above zero, `worse` when
the 95th is below zero, `cannotTell` otherwise. When two models are equal
on a statistic, each end excludes zero for about 5 test sets in 100, so
some label appears for about 10 **[computed: 0.05 + 0.05]**. When one model
is in truth better, the opposite label appears for fewer than 5. A
two-sided 95% interval would halve these rates and give `cannotTell` more
often. Tests with three outcomes of this kind are attributed to Jones and
Tukey (Psychological Methods 5(4), 2000) and reviewed by Rice and Krakauer
(Annual Review of Statistics and Its Application, 2023). Neither could be
opened on 2026-11-30, so nothing here rests on them **[not verified]**.

**Many labels.** A run makes one test for each earlier release, statistic
and profile: 4 earlier releases give 4 x 3 x 2 = 24 labels **[computed]**.
Nothing corrects for their number. If every model were equal and the tests
independent, which they are not, about 2 of the 24 would carry a label by
chance **[computed: 24 x 0.10]**. The labels are therefore reported and
decide nothing.

**The best of several.** "Best" is the earlier release with the highest
measured separation, and the highest of several noisy values overstates.
For k equally good releases whose measured values are independent with
standard error s, the expected highest lies above the true value by 0.56 s
for k = 2, 0.85 s for 3, 1.16 s for 5 and 1.54 s for 10 **[computed: the
expected maximum of k standard normal values, by numerical integration]**.
Values measured on the same test pairs move together, which makes the
effect smaller **[assumption]**. The comparison with the best therefore
leans against the new model, and more with a longer history.

**Why the comparison does not gate.** The owner was offered both and chose
to report it. A rule that releases only a model shown to be better than the
last one is the fourth row of the table in section 5: with few test pairs
it withholds nearly everything, and it withholds a model that merely held
its ground. It would also leave no model that measured lower than an
earlier one, which the owner asked to keep available in Premium.

**Which statistic names the best [owner's choice, 2026-11-30].**
Separation on the user's own test pairs. It does not depend on the
threshold, which the user can change after training, and it is measured on
the user's data, not on the suite.

## 10. Options rejected

Annotators or a human-labeled holdout, `basal-finetune`'s own accuracy,
comparison with the model a device runs, precision, a closed-form interval
for each statistic, k-fold cross-validation and a gate at import are
rejected in ADR-0047, which records the reasons with the decision. The
options rejected for the comparison of section 9 are in ADR-0048.

## 11. Open items

1. The constants study (section 7).
2. The fixed question texts for the retention suite in English and Polish.
3. Whether a split by time should replace the hash split once drift in real
   data can be observed.
4. The owner's confirmation of the readings listed in ADR-0047 and of the
   design choices listed in ADR-0048.
5. The measurement of dataset-tuned starting models, including a retention
   suite that is independent of their tuning data.
