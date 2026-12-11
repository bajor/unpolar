---
type: ADR
status: Accepted
amends: "0045 (question count per domain: 3 on iOS/iPadOS, 9 on macOS), 0056 (question bounds in FilterRevision) and 0057 (PERF-10 filter counts)"
---
# ADR-0066: Up to 3 questions per domain on iOS/iPadOS and up to 9 on macOS

## Context

`ADR-0045` (amended 2026-12-05) and `ADR-0056` capped a domain's filter at
**1 question on iPhone and iPad** and **up to 3 questions on the Mac**, based
on pre-measurement assumptions that additional questions would push mobile
latency near the 5 s budget and that Mac CPU questions cost ~170 ms each.

Measurements in
[M-2026-12-09](../measurements/2026-12-09-review-measurements/index.md)
showed substantially faster real-hardware execution with sequence-copy state
reuse (`llama_memory_seq_cp`, `n_seq_max = 2`):

- **Floor iPad Air M3 (`floor-mobile`, real `SafariWebExtensionHandler`, 33.4)
  [measured]:** 10 Polish filters (`s256`, `n_ubatch = 64`) completed in
  **2,924.2 ms** (`prefix 967.1 ms` + `192.5 ms` median per question) at
  `107.89 MiB` (`113.13 MB`) peak (`72.11 MiB` headroom under the 180 MiB
  Jetsam limit). **3 questions** on iPad therefore cost **~1,545 ms**
  (`31%` of the 5,000 ms budget; ~2,271 ms at `s512`, `45%` of budget) with
  zero extra memory. Even on the optional iPhone Air (`M-2026-11-27` + `33.8`),
  3 questions estimate to ~1,860 ms warm / ~2,900 ms sustained (`58%` of 5 s).
- **Floor Mac (`Mac16,12`, M4, Metal `n_gpu_layers = -1`) [measured]:** 10
  Polish filters (`s256`) completed in **659.4–667.2 ms** (`u512`/`u64`,
  `224.6–244.6 MiB` peak vs 730 MB cap), with marginal question cost ~47 ms
  (`46.46–47.30 ms` measured at `u64`/`u512`). **9 questions** on Mac Metal
  therefore cost **~620–720 ms** (`12–14%` of the 5,000 ms budget) with zero
  extra memory.

On 2026-12-10 UTC the owner decided to raise the per-domain question (filter)
allowance to **up to 3 on iOS/iPadOS** and **up to 9 on macOS**.

## Decision

1. **Per-domain question limits raised to 3 (iOS/iPadOS) and 9 (macOS) [owner
   decision, 2026-12-10].**
   - Each `RegistrableDomain` (e.g. `x.com`, `instagram.com`) continues to hold
     at most one `DomainFilter` in `FilterRevision` (preserving
     `ADR-0045`'s domain keying, `ReplaceFilter`, canonical domain aliasing of
     `ADR-0064`, and device-local non-synced storage of `ADR-0056`).
   - Within that domain's filter, the user may configure **1 to 3 questions on
     iOS and iPadOS** (`questions_max_ios: 3`) and **1 to 9 questions on
     macOS** (`questions_max_macos: 9`), in the user's order, using
     `AddQuestion`, `EditQuestion`, `RemoveQuestion` and `MoveQuestion` on all
     platforms.
   - Each question has its own 2 to 5 answers, hiding-answer set (non-empty
     and non-complete per `ADR-0060`), threshold (`0.05`–`0.95`), character
     limits (`ADR-0053`), and exact `pico-t` token-fit check (`ADR-0064`).
   - `FILTER-02` rejects a **4th** question on iOS/iPadOS and a **10th**
     question on macOS without a partial revision.
2. **Evaluation and early exit [unchanged mechanism].**
   - For each post, the runtime prefills the post state once and evaluates the
     domain's questions sequentially via `llama_memory_seq_cp` (`n_seq_max = 2`).
   - Evaluation stops early as soon as any question's hiding probability sum
     exceeds its threshold, and the dimmed post names the filter and the
     covering question.
   - Neither `n_ctx` (1,024 iOS / 2,048 Mac) nor peak footprint grows with the
     number of questions.
3. **Budget and gate updates (`PERF-10`, card `079`).**
   - `perf/budgets.yaml` (`docs/specs/budgets.example.yaml`) records
     `questions_max_ios: 3`, `questions_max_macos: 9`, and
     `item_latency_by_filter_count.filter_counts: [1, 3, 9]` (`1, 3` on
     `floor-mobile`; `1, 3, 9` on `floor-mac`).
   - `PERF-10` and card `079` verify the owner's `5,000 ms` p95 target
     (`ADR-0057`) at **3 questions on `floor-mobile`** and **9 questions on
     `floor-mac`**.
4. **Editor guidance (card `074`).**
   - The information button beside the domain's filter explains the platform's
     limit (up to 3 questions on iPhone/iPad; up to 9 on Mac) and that each
     additional question adds latency per post (~190 ms on floor iPad; ~47 ms
     on floor Mac Metal) while evaluation stops early on the first match.

## Consequences

- `docs/02` (section 2.0 and `REQ-USER-FILTERS`), `docs/06`, `docs/07`,
  `docs/09`, `docs/10`, `docs/18`, `docs/20` (`PERF-10`, `FILTER-01`,
  `FILTER-02`), `docs/25`, `docs/27`, `docs/29`, `docs/30`, `docs/34`,
  `docs/specs/budgets.example.yaml`, and cards `072a`, `073`, `073-bdd`,
  `074`, `074-bdd`, `079`, `O14` are updated to 3 (iOS/iPadOS) and 9 (macOS).
- The June 2027 schedule and task ordering in `docs/34` and
  `docs/optimization-delivery/` are unchanged.
