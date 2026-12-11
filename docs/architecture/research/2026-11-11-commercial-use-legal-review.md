---
type: Research
status: Applied to sections 8, 14 and 18 on 2026-11-11
---
# Legal review: commercial use of models and training data (2026-11-11)

**Scope.** The open legal items in the
[commercial-use register](../14-licensing-strategy.md#commercial-use-register):
the pico training mix, the Gemma 4 prohibited-use page and the conditional
datasets, plus two items found on the way. Read at the source on 2026-11-11
UTC by an AI agent.

**Limits.** This is an engineering review of published terms and statutes,
not legal advice. Jurisdiction assumed: Poland and the EU, where the developer
is based **[assumption]**. The product owner then decided that unpolar uses
only inputs that are legal without asking anybody, so nothing waits for a
lawyer or a third party; sections 1 to 6 are the findings and section 7 the
decisions applied.

Tags: **[verified]** read at the linked source; **[verified, secondary]** from
law-firm or news commentary; **[assumption]** not checked.

## Summary

| Item | Finding | Final status |
|---|---|---|
| Gemma 4 prohibited-use page | Does not apply to Gemma 4 | Approved |
| pico training mix | Apache-2.0 grant is clear; original text sources are undisclosed | Approved on its license (section 7) |
| Derived iOS weights | Permitted whether or not they are a derivative work of pico | Approved |
| FineWeb-2, Polish subset | Usable only through a conditional statutory exception | Excluded (section 7) |
| Measuring Hate Speech | The CC BY grant cannot cover the platform posts | Excluded |
| Social Bias Frames | Same as above | Excluded |
| Personal data in training text | GDPR applies to Civil Comments | Self-assessed legitimate interest and scrub (section 7) |

## 1. Gemma 4 and Google's Prohibited Use Policy

- **[verified]** The [Gemma Terms of Use](https://ai.google.dev/gemma/terms)
  (last modified 2026-04-01) say: "The terms below apply to Gemma models
  listed in the Appendix at bottom of this page. For Gemma 4 terms, see the
  Gemma 4 license." The Appendix lists Gemma 1 to 3n and the specialist
  models, not Gemma 4.
- **[verified]** The Prohibited Use Policy is "incorporated by reference" into
  those Terms of Use. The [policy page](https://ai.google.dev/gemma/prohibited_use_policy)
  is dated 2024-02-21 and does not mention Gemma 4.
- **[verified]** The [Gemma 4 license](https://ai.google.dev/gemma/docs/gemma_4_license)
  page is the Apache License 2.0 text with no added use policy.

**Conclusion.** The policy binds Gemma 4 only through the Terms of Use, which
exclude Gemma 4. basal-omni-1.1-max (labeler) and basal-omni-1.0-ultra (pico's
teacher) are Apache-2.0 Gemma 4 derivatives with no extra use restriction.

## 2. pico training mix

- **[verified]** pico's [`MANIFEST.md`](https://huggingface.co/Remek/basal-omni-pico/blob/main/MANIFEST.md)
  lists 1,428,543 rows (`train.jsonl` sha256 `46edbd73…`): five rows of
  earlier basal mixes and 100,000 generated edge cases. It names no original
  text source and no license. The distillation targets come from
  basal-omni-1.0-ultra, a Gemma 4 31B model (section 1).
- By their names, 919,028 of the rows (the 1.8 / 2.0 mix, its max-tier
  variant and the 4.5B mix) are the training data of the basal-2.0 models,
  which were built on Bielik v3 **[assumption from the manifest labels]**.
  **[verified]** Bielik's
  [Terms of Use](https://bielik.ai/terms/) (version 1.1, 2025-07-31) cover
  "the base version of the Model and any fine-tuned versions thereof" and
  contain no clause on training data or on using outputs to train other
  models. They do not reach pico or its data.
- **Unknown.** Where the texts in the mixes came from. Polish rhetoric and
  hate-speech corpora are mostly research-only (BAN-PL, POLAR, MIPD), so
  their use cannot be ruled out from the card.

**Conclusion.** The Apache-2.0 grant on the weights is clear, and the
undisclosed training data puts pico in the same position as Qwen3.5 and
Gemma 4, which publish no data licenses either. The difference is a
single-author task mix in a field where research-only data is common.
The first recommendation was a provenance statement from the author before
release; section 7 replaces it: pico is used on its published license.

## 3. FineWeb-2, Polish subset

- **[verified]** The [dataset card](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2)
  releases the compilation under ODC-By 1.0 and adds: "The use of this dataset
  is also subject to CommonCrawl's Terms of Use." It notes that Common Crawl
  respects robots.txt at crawl time and offers an opt-out form.
- **[verified]** Common Crawl's [Terms of Use](https://commoncrawl.org/terms-of-use)
  (2024-03-07): "BY USING THE CRAWLED CONTENT, YOU AGREE TO RESPECT THE
  COPYRIGHTS AND OTHER APPLICABLE RIGHTS OF THIRD PARTIES"; the user bears
  all risk and indemnifies Common Crawl for claims from "use of Crawled
  Content for the purpose of developing, training, or deploying AI Systems".
  There is no ban on commercial use.
- **[verified, secondary]** Polish copyright act art. 26³ ust. 1, in force
  since 2024-09-20: "Wolno zwielokrotniać rozpowszechnione utwory w celu
  eksploracji tekstów i danych, chyba że uprawniony zastrzegł inaczej"
  (published works may be copied for text and data mining unless the
  rightholder reserved otherwise). For works available online, the
  reservation must be machine-readable. The February 2024 draft excluded
  generative AI models; that exclusion was dropped
  ([Wiliński](https://wilinski.legal/wiedza/prawo-autorskie-trening-ai-tdm-opt-out-ai-act),
  [Rzeczpospolita](https://www.rp.pl/internet-i-prawo-autorskie/art40003381-nowelizacja-prawa-autorskiego-sztuczna-inteligencja-wraca-do-lask),
  [Kluwer, draft](https://legalblogs.wolterskluwer.com/copyright-blog/tdm-poland-challenges-the-rule-of-eu-copyright-law/)).
  It implements EU directive 2019/790 article 4, which also limits retention
  of copies to what the mining needs.

**Conclusion.** Commercial training on the Polish subset has a legal basis
in Poland only if all of these conditions hold, and they would need a legal
opinion to rely on. Section 7 therefore excludes FineWeb-2:

1. When the corpus is built, drop every domain that currently reserves text
   and data mining in machine-readable form: robots.txt disallowing CCBot or
   a listed AI-training crawler, or a TDMRep reservation. Record the check
   date and the number of dropped documents in the corpus manifest.
2. Keep raw texts only for the training or derivation run; keep IDs and
   hashes afterwards.
3. Never redistribute the texts, ship them in the app or put them in CI
   fixtures (already required by section 14).
4. Counsel confirms the conditions and the position outside the EU (the US
   fair-use position on training is unsettled).

## 4. Measuring Hate Speech and Social Bias Frames

- **[verified]** Both are CC BY 4.0
  ([MHS](https://huggingface.co/datasets/ucberkeley-dlab/measuring-hate-speech),
  [SBF](https://huggingface.co/datasets/allenai/social_bias_frames)). MHS
  texts are YouTube, Reddit and Twitter comments
  ([Sachdeva et al. 2022](https://aclanthology.org/2022.nlperspectives-1.11)).
  SBF texts come from Twitter, Reddit, Gab and Stormfront (card,
  `dataSource` field).
- The researchers can license their annotations, not posts written by other
  people on platforms whose terms restrict redistribution. This is the same
  reason the Polish Cyberbullying text is already excluded: its authors say
  Twitter's policies stop them from releasing it.

**Conclusion.** Excluded. English training does not need them: Civil Comments
is CC0, released by the platform's operator, and has 1,999,514 comments
(**[verified]** Hugging Face dataset viewer: train 1,804,874, validation
97,320, test 97,320).

## 5. Derived iOS weights

Section 14 asked whether distilled weights are a derivative work of pico.
**Conclusion:** the answer does not change what is allowed. Apache-2.0
section 4 permits distributing derivative works if the license, notices and
attribution travel with them and changes are stated. The derived model card
already carries the pico, Qwen and e5-small (MIT) notices, so both readings
are covered.

## 6. Personal data in training text

**[design choice, correction 2026-11-18]** The historical assessment below is
not complete processing authority. Article 6 legitimate interests does not
establish an Article 9 condition, and a scrub does not prove anonymity.
[Section 31.9](../31-privacy-consent-and-legal-notices.md#319-processing-authority-and-external-admission)
owns current admission rules. The licensing decisions below remain separate.

Web comments name and describe people, so building a training corpus from
FineWeb-2 or Civil Comments processes personal data under the GDPR. The
EDPB's [Opinion 28/2024](https://www.edpb.europa.eu/system/files/2024-12/edpb_opinion_202428_ai-models_en.pdf)
**[verified]** accepts legitimate interest as a possible legal basis for
developing AI models, subject to a three-step test (legitimate interest,
necessity, balancing), and says models trained on personal data are not
automatically anonymous. The controller performs that test itself; no
outside approval is required. Section 7 records the project's assessment and
the minimization steps. Bielik was excluded for a related reason: its terms ban
processing personal data at all.

## 7. Decisions applied on 2026-11-11

The product owner's rule: use only what is legal from the start without asking
anybody (no lawyer, no rights holder, no author), and skip the rest.

- **FineWeb-2 is excluded.** Its pages are usable only through art. 26³,
  which needs per-site opt-out checks and leaves third-party rights risk with
  the user.
- **pico stays approved without a provenance condition.** Its Apache-2.0
  license is the permission; the training-data question applies equally to
  Qwen3.5 and Gemma 4, and no published base model discloses every data
  license. Asking the author is not required by any license.
- **Polish text comes from text the project owns or generates:** synthetic
  text from basal-omni-1.1-max (Apache-2.0, built on Gemma 4, Apache-2.0;
  neither restricts outputs) and text written by contracted annotators who
  assign their rights.
- **Personal data.** Legitimate interest (GDPR art. 6(1)(f)) does not need
  outside approval; the controller assesses it. The project's assessment:
  1. *Interest:* train and evaluate a filter that each user runs on their
     own device for their own browsing.
  2. *Necessity:* real English comments are needed to measure quality on real
     pages, which synthetic text cannot show; only Civil Comments is used, and
     only after removing e-mail addresses, URLs, user handles and phone
     numbers.
  3. *Balancing:* the texts were published openly by the platform's operator
     without usernames; nothing is redistributed or shipped; the models output
     scores, not text.
  Annotators' political leaning is special-category data, collected only with
  their explicit written consent (art. 9(2)(a)).
