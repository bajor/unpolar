/**
 * Pure observation bounds derived from shared R1 contract limits and `perf/budgets.yaml` (Task 044).
 */

import { type DecisionWaitSettingsDTO, FIXTURE_CONTRACT_LIMITS } from "@unpolar/shared-contracts";

export interface ObservationBounds {
  readonly storageCharLimit: number;
  readonly itemTextByteCap: number;
  readonly maxVisibleItems: number;
  readonly maxBelowItems: number;
  readonly lookaheadItems: number;
  readonly nativeBatchMaxItems: number;
  readonly nativeBatchMaxBytes: number;
  readonly defaultTimeoutMs: number;
  readonly maxRetainedSnapshots: number;
}

export const DEFAULT_OBSERVATION_BOUNDS: ObservationBounds = Object.freeze({
  storageCharLimit: FIXTURE_CONTRACT_LIMITS.storageCharLimit,
  itemTextByteCap: FIXTURE_CONTRACT_LIMITS.itemTextByteCap,
  maxVisibleItems: FIXTURE_CONTRACT_LIMITS.windowMaxVisibleItems,
  maxBelowItems: FIXTURE_CONTRACT_LIMITS.windowItemsDefault,
  lookaheadItems: FIXTURE_CONTRACT_LIMITS.lookaheadItemsDefault,
  nativeBatchMaxItems: FIXTURE_CONTRACT_LIMITS.nativeBatchMaxItems,
  nativeBatchMaxBytes: FIXTURE_CONTRACT_LIMITS.nativeBatchMaxBytes,
  defaultTimeoutMs: FIXTURE_CONTRACT_LIMITS.timeoutMsDefault,
  maxRetainedSnapshots:
    FIXTURE_CONTRACT_LIMITS.windowMaxVisibleItems + FIXTURE_CONTRACT_LIMITS.windowItemsDefault,
});

function clampInt(value: number, min: number, max: number): number {
  const floored = Math.floor(value);
  return floored < min ? min : floored > max ? max : floored;
}

/** Resolve bounded per-page observation limits from active wait settings and optional overrides. */
export function resolveObservationBounds(
  waitSettings?: DecisionWaitSettingsDTO,
  overrides?: Partial<ObservationBounds>,
): ObservationBounds {
  const storageCharLimit = clampInt(
    overrides?.storageCharLimit ?? DEFAULT_OBSERVATION_BOUNDS.storageCharLimit,
    1,
    DEFAULT_OBSERVATION_BOUNDS.storageCharLimit,
  );
  const itemTextByteCap = clampInt(
    overrides?.itemTextByteCap ?? DEFAULT_OBSERVATION_BOUNDS.itemTextByteCap,
    1,
    DEFAULT_OBSERVATION_BOUNDS.itemTextByteCap,
  );
  const maxVisibleItems = clampInt(
    overrides?.maxVisibleItems ??
      waitSettings?.maxVisibleItems ??
      DEFAULT_OBSERVATION_BOUNDS.maxVisibleItems,
    1,
    FIXTURE_CONTRACT_LIMITS.windowMaxVisibleItems,
  );
  const maxBelowItems = clampInt(
    overrides?.maxBelowItems ??
      waitSettings?.windowItems ??
      DEFAULT_OBSERVATION_BOUNDS.maxBelowItems,
    0,
    FIXTURE_CONTRACT_LIMITS.windowMaxBelowItems,
  );
  const lookaheadItems = clampInt(
    overrides?.lookaheadItems ??
      waitSettings?.lookaheadItems ??
      DEFAULT_OBSERVATION_BOUNDS.lookaheadItems,
    0,
    Math.min(FIXTURE_CONTRACT_LIMITS.lookaheadItemsMax, maxBelowItems),
  );
  const nativeBatchMaxItems = clampInt(
    overrides?.nativeBatchMaxItems ?? DEFAULT_OBSERVATION_BOUNDS.nativeBatchMaxItems,
    1,
    DEFAULT_OBSERVATION_BOUNDS.nativeBatchMaxItems,
  );
  const nativeBatchMaxBytes = clampInt(
    overrides?.nativeBatchMaxBytes ?? DEFAULT_OBSERVATION_BOUNDS.nativeBatchMaxBytes,
    256,
    DEFAULT_OBSERVATION_BOUNDS.nativeBatchMaxBytes,
  );
  const defaultTimeoutMs = clampInt(
    overrides?.defaultTimeoutMs ??
      waitSettings?.timeoutMs ??
      DEFAULT_OBSERVATION_BOUNDS.defaultTimeoutMs,
    FIXTURE_CONTRACT_LIMITS.timeoutMsMin,
    FIXTURE_CONTRACT_LIMITS.timeoutMsMax,
  );
  const maxRetainedSnapshots = clampInt(
    overrides?.maxRetainedSnapshots ?? maxVisibleItems + maxBelowItems,
    1,
    maxVisibleItems + maxBelowItems,
  );

  return Object.freeze({
    storageCharLimit,
    itemTextByteCap,
    maxVisibleItems,
    maxBelowItems,
    lookaheadItems,
    nativeBatchMaxItems,
    nativeBatchMaxBytes,
    defaultTimeoutMs,
    maxRetainedSnapshots,
  });
}
