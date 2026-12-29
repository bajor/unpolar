/**
 * Pure immutable snapshot values, UTF-8 byte-cap bounding, and container identity checks (Task 044).
 */

import { utf8ByteLength, validateIdentifier } from "@unpolar/shared-contracts";

import type { ObservationBounds } from "./observationBounds.js";
import { sha256Hex } from "./sha256.js";

export type ContainerTrackingState = "observed" | "dimmed" | "emptyText" | "degraded";

export interface TrackedContainerRecord {
  readonly itemId: string;
  readonly contentRevision: string;
  readonly contentRevisionNumber: number;
  readonly domBindingId: string;
  readonly state: ContainerTrackingState;
}

export interface ViewportRectOrder {
  readonly top: number;
  readonly left: number;
  readonly sequence: number;
}

export interface ObservedItemSnapshot {
  readonly pageSessionId: string;
  readonly itemId: string;
  readonly sightingId: string;
  readonly domBindingId: string;
  readonly contentRevision: string;
  readonly contentRevisionNumber: number;
  readonly stateText: string;
  readonly itemDigest: string;
  readonly charCount: number;
  readonly utf8ByteCount: number;
  readonly truncated: boolean;
  readonly isVisible: boolean;
  readonly viewportOrder: ViewportRectOrder;
  readonly enteredAtMs: number;
}

export interface BoundedSnapshotText {
  readonly text: string;
  readonly charCount: number;
  readonly utf8ByteCount: number;
  readonly truncated: boolean;
}

export interface CreateSnapshotInput {
  readonly pageSessionId: string;
  readonly itemId: string;
  readonly sightingId: string;
  readonly domBindingId: string;
  readonly contentRevision: string;
  readonly fallbackRevisionNumber: number;
  readonly rawText: string;
  readonly isVisible: boolean;
  readonly viewportOrder: ViewportRectOrder;
  readonly enteredAtMs: number;
}

/** Bound text strictly within both Unicode scalar and UTF-8 byte caps without mutating inputs. */
export function boundSnapshotText(
  raw: string,
  bounds: Pick<ObservationBounds, "storageCharLimit" | "itemTextByteCap">,
): BoundedSnapshotText {
  const acc = Array.from(raw).reduce<{
    readonly text: string;
    readonly charCount: number;
    readonly utf8ByteCount: number;
    readonly truncated: boolean;
  }>(
    (state, symbol) => {
      if (state.truncated) return state;
      const cp = symbol.codePointAt(0) ?? 0;
      if (cp >= 0xd800 && cp <= 0xdfff) return state;
      const bytes = cp <= 0x7f ? 1 : cp <= 0x7ff ? 2 : cp <= 0xffff ? 3 : 4;
      const nextChars = state.charCount + 1;
      const nextBytes = state.utf8ByteCount + bytes;
      if (nextChars > bounds.storageCharLimit || nextBytes > bounds.itemTextByteCap) {
        return { ...state, truncated: true };
      }
      return {
        text: state.text + symbol,
        charCount: nextChars,
        utf8ByteCount: nextBytes,
        truncated: false,
      };
    },
    { text: "", charCount: 0, utf8ByteCount: 0, truncated: false },
  );

  return Object.freeze({
    text: acc.text,
    charCount: acc.charCount,
    utf8ByteCount: utf8ByteLength(acc.text),
    truncated: acc.truncated,
  });
}

const TRAILING_DIGITS_RE = /(\d+)$/;

/** Parse a positive integer content revision number from a plugin revision label. */
export function parseContentRevisionNumber(contentRevision: string, fallback: number): number {
  const match = TRAILING_DIGITS_RE.exec(contentRevision.trim());
  if (match !== null) {
    const parsed = Number.parseInt(match[1] ?? "", 10);
    if (Number.isSafeInteger(parsed) && parsed >= 1) return parsed;
  }
  return Number.isSafeInteger(fallback) && fallback >= 1 ? fallback : 1;
}

/** True when a tracked mounted container changed item identity or content revision in place. */
export function hasContainerIdentityChanged(
  previous: TrackedContainerRecord,
  nextItemId: string,
  nextContentRevision: string,
): boolean {
  return previous.itemId !== nextItemId || previous.contentRevision !== nextContentRevision;
}

/** Construct a deeply frozen, byte-bounded snapshot independent of future DOM recycling (B2, B3). */
export function createObservedItemSnapshot(
  input: CreateSnapshotInput,
  bounds: Pick<ObservationBounds, "storageCharLimit" | "itemTextByteCap">,
): ObservedItemSnapshot | null {
  const itemIdRes = validateIdentifier(input.itemId, "itemId");
  const sightingRes = validateIdentifier(input.sightingId, "sightingId");
  const bindingRes = validateIdentifier(input.domBindingId, "domBindingId");
  const sessionRes = validateIdentifier(input.pageSessionId, "pageSessionId");
  if (!itemIdRes.ok || !sightingRes.ok || !bindingRes.ok || !sessionRes.ok) return null;

  const bounded = boundSnapshotText(input.rawText, bounds);
  if (bounded.charCount === 0) return null;

  const revNum = parseContentRevisionNumber(input.contentRevision, input.fallbackRevisionNumber);
  return Object.freeze({
    pageSessionId: sessionRes.value,
    itemId: itemIdRes.value,
    sightingId: sightingRes.value,
    domBindingId: bindingRes.value,
    contentRevision: input.contentRevision,
    contentRevisionNumber: revNum,
    stateText: bounded.text,
    itemDigest: sha256Hex(bounded.text),
    charCount: bounded.charCount,
    utf8ByteCount: bounded.utf8ByteCount,
    truncated: bounded.truncated,
    isVisible: input.isVisible,
    viewportOrder: Object.freeze({
      top: Number.isFinite(input.viewportOrder.top) ? input.viewportOrder.top : 0,
      left: Number.isFinite(input.viewportOrder.left) ? input.viewportOrder.left : 0,
      sequence: input.viewportOrder.sequence,
    }),
    enteredAtMs: input.enteredAtMs,
  });
}
