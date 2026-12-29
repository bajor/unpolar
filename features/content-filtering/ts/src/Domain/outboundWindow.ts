/**
 * Pure visual-order viewport ranking and byte-bounded outbound `ItemBatch` splitting (Task 044).
 * Splits outbound native batches early whenever serialized JSON payload bytes would exceed
 * `native_batch.max_bytes` (`32,768 B`) even when item count is `<= native_batch.max_items` (`8`).
 */

import {
  type ActivationToken,
  type BatchItem,
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type EffectiveStateRevision,
  type NativeRequestMessage,
  type WindowSnapshot,
  encodeContractMessageObject,
  formatContractSchemaVersion,
  utf8ByteLength,
} from "@unpolar/shared-contracts";

import type { ObservationBounds } from "./observationBounds.js";
import type { ObservedItemSnapshot } from "./snapshot.js";

export type ItemBatchRequestMessage = Extract<NativeRequestMessage, { readonly type: "ItemBatch" }>;

export interface RankedObservationWindow {
  readonly visible: readonly ObservedItemSnapshot[];
  readonly below: readonly ObservedItemSnapshot[];
  readonly retainedDomBindingIds: ReadonlySet<string>;
}

export interface BuildOutboundBatchesInput {
  readonly token: ActivationToken;
  readonly siteId: string;
  readonly domain: string;
  readonly effectiveRevision: EffectiveStateRevision;
  readonly windowSequence: number;
  readonly requestIdPrefix: string;
  readonly initialRequestSeq: number;
  readonly rankedWindow: RankedObservationWindow;
  readonly queuedDomBindingIds: ReadonlySet<string>;
  readonly nowMs: number;
  readonly bounds: ObservationBounds;
}

export interface OutboundBatchPlan {
  readonly batches: readonly ItemBatchRequestMessage[];
  readonly nextRequestSeq: number;
  readonly dispatchedDomBindingIds: readonly string[];
  readonly skippedOversizedDomBindingIds: readonly string[];
}

const SCHEMA_VERSION = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);

function compareVisualPosition(a: ObservedItemSnapshot, b: ObservedItemSnapshot): number {
  if (a.viewportOrder.top !== b.viewportOrder.top) return a.viewportOrder.top - b.viewportOrder.top;
  if (a.viewportOrder.left !== b.viewportOrder.left) {
    return a.viewportOrder.left - b.viewportOrder.left;
  }
  return a.viewportOrder.sequence - b.viewportOrder.sequence;
}

function compareVisiblePriority(a: ObservedItemSnapshot, b: ObservedItemSnapshot): number {
  if (a.enteredAtMs !== b.enteredAtMs) return b.enteredAtMs - a.enteredAtMs;
  return compareVisualPosition(a, b);
}

/** Rank eligible sightings into bounded visible (`<= 16`) and below-viewport (`<= windowItems`) lists. */
export function rankObservedSnapshots(
  snapshots: readonly ObservedItemSnapshot[],
  bounds: ObservationBounds,
): RankedObservationWindow {
  const visible = snapshots
    .filter((s) => s.isVisible)
    .slice()
    .sort(compareVisiblePriority)
    .slice(0, bounds.maxVisibleItems);

  const below = snapshots
    .filter((s) => !s.isVisible)
    .slice()
    .sort(compareVisualPosition)
    .slice(0, bounds.maxBelowItems);

  const retained = [...visible, ...below].slice(0, bounds.maxRetainedSnapshots);
  const retainedDomBindingIds = new Set(retained.map((s) => s.domBindingId));
  return Object.freeze({
    visible: Object.freeze(visible.filter((s) => retainedDomBindingIds.has(s.domBindingId))),
    below: Object.freeze(below.filter((s) => retainedDomBindingIds.has(s.domBindingId))),
    retainedDomBindingIds,
  });
}

function toBatchItem(snapshot: ObservedItemSnapshot, nowMs: number, timeoutMs: number): BatchItem {
  const elapsed = Math.max(0, Math.floor(nowMs - snapshot.enteredAtMs));
  const remaining = Math.max(1, Math.min(timeoutMs, timeoutMs - elapsed));
  return Object.freeze({
    itemId: snapshot.itemId,
    sightingId: snapshot.sightingId,
    contentRevision: snapshot.contentRevisionNumber,
    domBindingId: snapshot.domBindingId,
    remainingMs: remaining,
    isVisible: snapshot.isVisible,
    item: Object.freeze({
      stateText: snapshot.stateText,
      itemDigest: snapshot.itemDigest,
      contextRevision: 1,
      normalizationRevision: 1,
    }),
  });
}

function createCandidateBatch(
  input: BuildOutboundBatchesInput,
  windowSnapshot: WindowSnapshot,
  requestSeq: number,
  items: readonly BatchItem[],
): ItemBatchRequestMessage {
  return Object.freeze({
    schemaVersion: SCHEMA_VERSION,
    requiredCapabilities: Object.freeze([]),
    requestId: `${input.requestIdPrefix}-${String(requestSeq)}`,
    type: "ItemBatch",
    token: input.token,
    siteId: input.siteId,
    domain: input.domain,
    expectedEffectiveRevision: input.effectiveRevision,
    windowSnapshot,
    items: Object.freeze([...items]),
  });
}

/** Measure exact UTF-8 byte length of the serialized wire JSON for an `ItemBatch` message. */
export function measureItemBatchWireBytes(batch: ItemBatchRequestMessage): number {
  return utf8ByteLength(JSON.stringify(encodeContractMessageObject(batch)));
}

/**
 * Build outbound `ItemBatch` messages obeying `native_batch.max_items` (`8`),
 * early `native_batch.max_bytes` (`32,768 B`) splitting, and visible-first / single-below ordering.
 */
export function buildOutboundItemBatches(input: BuildOutboundBatchesInput): OutboundBatchPlan {
  const windowSnapshot: WindowSnapshot = Object.freeze({
    token: input.token,
    sequence: input.windowSequence,
    visible: Object.freeze(input.rankedWindow.visible.map((s) => s.itemId)),
    below: Object.freeze(input.rankedWindow.below.map((s) => s.itemId)),
  });

  const queuedVisible = input.rankedWindow.visible.filter((s) =>
    input.queuedDomBindingIds.has(s.domBindingId),
  );
  const queuedBelow = input.rankedWindow.below.filter((s) =>
    input.queuedDomBindingIds.has(s.domBindingId),
  );

  // Per section 29.9.1 & 30.2: send visible items in bounded batches first;
  // below-viewport items go one at a time only when zero visible items wait.
  const candidates =
    queuedVisible.length > 0
      ? queuedVisible
      : queuedBelow.length > 0
        ? queuedBelow.slice(0, 1)
        : [];

  if (candidates.length === 0) {
    return Object.freeze({
      batches: Object.freeze([]),
      nextRequestSeq: input.initialRequestSeq,
      dispatchedDomBindingIds: Object.freeze([]),
      skippedOversizedDomBindingIds: Object.freeze([]),
    });
  }

  const maxItemsPerBatch = queuedVisible.length > 0 ? input.bounds.nativeBatchMaxItems : 1;
  const maxBytes = input.bounds.nativeBatchMaxBytes;

  const packed = candidates.reduce<{
    readonly batches: readonly ItemBatchRequestMessage[];
    readonly currentItems: readonly BatchItem[];
    readonly nextSeq: number;
    readonly dispatched: readonly string[];
    readonly skipped: readonly string[];
  }>(
    (acc, snapshot) => {
      const nextItem = toBatchItem(snapshot, input.nowMs, input.bounds.defaultTimeoutMs);
      const nextChunk = [...acc.currentItems, nextItem];
      const nextCandidate = createCandidateBatch(input, windowSnapshot, acc.nextSeq, nextChunk);
      const fitsCount = nextChunk.length <= maxItemsPerBatch;
      const fitsBytes = measureItemBatchWireBytes(nextCandidate) <= maxBytes;

      if (fitsCount && fitsBytes) {
        return {
          ...acc,
          currentItems: nextChunk,
          dispatched: [...acc.dispatched, snapshot.domBindingId],
        };
      }

      if (acc.currentItems.length > 0) {
        const flushedBatch = createCandidateBatch(
          input,
          windowSnapshot,
          acc.nextSeq,
          acc.currentItems,
        );
        const freshSeq = acc.nextSeq + 1;
        const singleBatch = createCandidateBatch(input, windowSnapshot, freshSeq, [nextItem]);
        if (measureItemBatchWireBytes(singleBatch) <= maxBytes) {
          return {
            batches: [...acc.batches, flushedBatch],
            currentItems: [nextItem],
            nextSeq: freshSeq,
            dispatched: [...acc.dispatched, snapshot.domBindingId],
            skipped: acc.skipped,
          };
        }
        return {
          batches: [...acc.batches, flushedBatch],
          currentItems: [],
          nextSeq: freshSeq,
          dispatched: acc.dispatched,
          skipped: [...acc.skipped, snapshot.domBindingId],
        };
      }

      return {
        ...acc,
        skipped: [...acc.skipped, snapshot.domBindingId],
      };
    },
    {
      batches: [],
      currentItems: [],
      nextSeq: input.initialRequestSeq,
      dispatched: [],
      skipped: [],
    },
  );

  const finalBatches =
    packed.currentItems.length > 0
      ? [
          ...packed.batches,
          createCandidateBatch(input, windowSnapshot, packed.nextSeq, packed.currentItems),
        ]
      : packed.batches;

  return Object.freeze({
    batches: Object.freeze(finalBatches),
    nextRequestSeq: packed.currentItems.length > 0 ? packed.nextSeq + 1 : packed.nextSeq,
    dispatchedDomBindingIds: Object.freeze(packed.dispatched),
    skippedOversizedDomBindingIds: Object.freeze(packed.skipped),
  });
}
