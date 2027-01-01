/**
 * Bounded DOM and viewport observation adapter (Task 044, B1-B6, A1-A3).
 *
 * - Uses only `MutationObserver` and `IntersectionObserver` (zero `scroll` listeners, zero timers).
 * - Tracks ALL mounted containers in a `WeakMap<Element, TrackedContainerRecord>` (not only dimmed).
 * - On in-place DOM recycling (`itemId` or `contentRevision` change): synchronously strips dimming
 *   if present, calls `unobserve` + re-`observe` on viewport observers before scheduling evaluation,
 *   and snapshots within `item_text_byte_cap` (`2,400 B`) before virtualized identity can change.
 * - Splits outbound `ItemBatch` payloads early at `native_batch.max_bytes` (`32,768 B`) and
 *   dispatches through the injected sink (never calling `sendNativeMessage` directly).
 * - Detaches all observers and drops every transient reference and snapshot on `stopAndTeardown()`.
 */

import type {
  ActivationToken,
  DecisionWaitSettingsDTO,
  EffectiveStateRevision,
} from "@unpolar/shared-contracts";
import type { ExtractionBounds } from "@unpolar/sites";

import { type ObservationBounds, resolveObservationBounds } from "../Domain/observationBounds.js";
import { buildOutboundItemBatches, rankObservedSnapshots } from "../Domain/outboundWindow.js";
import {
  type ObservedItemSnapshot,
  type TrackedContainerRecord,
  createObservedItemSnapshot,
  parseContentRevisionNumber,
} from "../Domain/snapshot.js";
import {
  type ObservationBatchSink,
  type ObservationDimStripper,
  type ObservationHealthSink,
  type ObservationIntersectionEntryLike,
  type ObservationIntersectionObserverLike,
  type ObservationMutationObserverLike,
  type ObservationObserverFactories,
  type SitePlugin,
  createBrowserObserverFactories,
} from "./domTypes.js";

const DIMMED_ATTRIBUTE = "data-unpolar-dimmed";
const BELOW_VIEWPORT_ROOT_MARGIN = "0px 0px 100% 0px";
const MAX_MOUNTED_TRACKED = 2048;

export interface BoundedObservationOptions {
  readonly siteId: string;
  readonly domain: string;
  readonly url: URL;
  readonly getUrl?: (() => URL) | undefined;
  readonly pageSessionId: string;
  readonly effectiveRevision: EffectiveStateRevision;
  readonly activationToken: ActivationToken;
  readonly waitSettings?: DecisionWaitSettingsDTO | undefined;
  readonly boundsOverride?: Partial<ObservationBounds> | undefined;
  readonly plugin: SitePlugin;
  readonly document: Document;
  readonly rootNode?: ParentNode | undefined;
  readonly observerFactories?: ObservationObserverFactories | undefined;
  readonly dispatchBatch: ObservationBatchSink;
  readonly onPluginHealth?: ObservationHealthSink | undefined;
  readonly onStripDim?: ObservationDimStripper | undefined;
  readonly onUrlChanged?: ((nextUrl: URL) => void) | undefined;
  readonly isForeground?: (() => boolean) | undefined;
  readonly requestSeqBox?: { next: number } | undefined;
  readonly nowMs?: (() => number) | undefined;
}

export interface ObservationSessionStats {
  readonly active: boolean;
  readonly disposed: boolean;
  readonly activeObserverCount: number;
  readonly retainedSnapshotCount: number;
  readonly trackedMountedCount: number;
  readonly batchesDispatched: number;
  readonly recycledCount: number;
  readonly dimStripsCount: number;
}

export interface BoundedObservationSession {
  start(): void;
  stopAndTeardown(): void;
  readonly setForeground: (isForeground: boolean) => void;
  readonly updateActivationToken: (token: ActivationToken) => void;
  markContainerDimmed(container: Element): boolean;
  getSnapshot(domBindingId: string): ObservedItemSnapshot | undefined;
  getRetainedSnapshots(): readonly ObservedItemSnapshot[];
  getTrackedContainerState(container: Element): TrackedContainerRecord | undefined;
  getStats(): ObservationSessionStats;
}

function addBoundedSetEntry<T>(set: Set<T>, value: T, limit: number): void {
  set.delete(value);
  set.add(value);
  if (set.size > limit) {
    const oldest = set.values().next().value;
    if (oldest !== undefined) set.delete(oldest);
  }
}

/** Create a bounded DOM and viewport observation session for an authorized active site. */
export function createBoundedObservationAdapter(
  options: BoundedObservationOptions,
): BoundedObservationSession {
  const bounds = resolveObservationBounds(options.waitSettings, options.boundsOverride);
  const extractionBounds: ExtractionBounds = Object.freeze({
    maxChars: bounds.storageCharLimit,
    maxUtf8Bytes: bounds.itemTextByteCap,
  });
  const factories = options.observerFactories ?? createBrowserObserverFactories();
  const rootNode = options.rootNode ?? options.document;
  const nowMs = options.nowMs ?? (() => Date.now());

  let containerMap = new WeakMap<Element, TrackedContainerRecord>();
  const mountedContainers = new Set<Element>();
  const dimmedContainers = new Set<Element>();
  const visibleContainers = new Set<Element>();
  const belowContainers = new Set<Element>();
  const retainedSnapshots = new Map<string, ObservedItemSnapshot>();
  const queuedBindings = new Set<string>();
  const sentBindings = new Set<string>();

  let mutationObserver: ObservationMutationObserverLike | null = null;
  let visibleObserver: ObservationIntersectionObserverLike | null = null;
  let belowObserver: ObservationIntersectionObserverLike | null = null;
  let active = false;
  let disposed = false;
  let foreground = true;
  let activeToken: ActivationToken = options.activationToken;
  let activeHref = (options.getUrl !== undefined ? options.getUrl() : options.url).href;
  let bindingSeq = 0;
  let sightingSeq = 0;
  let windowSeq = 0;
  const seqBox = options.requestSeqBox ?? { next: 1 };
  let batchesDispatched = 0;
  let recycledCount = 0;
  let dimStripsCount = 0;
  let lastHealthKind: "ok" | "degraded" | null = null;
  let lastVisibleViewportBottom: number | null = null;

  const resolveViewportBottom = (entry: ObservationIntersectionEntryLike): number | undefined => {
    if (lastVisibleViewportBottom !== null) return lastVisibleViewportBottom;
    const innerHeight = (
      options.document as { readonly defaultView?: { readonly innerHeight?: number } | null }
    ).defaultView?.innerHeight;
    if (typeof innerHeight === "number" && Number.isFinite(innerHeight) && innerHeight > 0) {
      return innerHeight;
    }
    const rb = entry.rootBounds;
    if (rb !== undefined && rb !== null && rb.bottom !== undefined) {
      // `belowObserver` applies `rootMargin: "0px 0px 100% 0px"`, so spec-compliant `rootBounds`
      // spans 2x viewport height (`top` .. `top + 2 * viewportHeight`).
      return rb.top + (rb.bottom - rb.top) / 2;
    }
    return undefined;
  };

  const reportHealth = (kind: "ok" | "degraded"): void => {
    if (lastHealthKind === kind) return;
    lastHealthKind = kind;
    options.onPluginHealth?.(
      kind === "ok" ? { kind: "ok" } : { kind: "degraded", reason: "extractionBroken" },
    );
    if (kind === "degraded") stopAndTeardown();
  };

  const nextBindingId = (): string => {
    bindingSeq += 1;
    return `b-${String(bindingSeq)}`;
  };

  const nextSightingId = (): string => {
    sightingSeq += 1;
    return `sg-${String(sightingSeq)}`;
  };

  const stripDimSynchronously = (container: Element, previous: TrackedContainerRecord): void => {
    const wasDimmed = previous.state === "dimmed" || dimmedContainers.has(container);
    if (!wasDimmed) return;
    dimmedContainers.delete(container);
    const anchors = options.plugin.presentationAnchors(container);
    const dimTarget = anchors.kind === "Anchors" ? anchors.anchors.dimTarget : container;
    dimTarget.removeAttribute(DIMMED_ATTRIBUTE);
    if (dimTarget !== container) {
      container.removeAttribute(DIMMED_ATTRIBUTE);
    }
    dimStripsCount += 1;
    options.onStripDim?.(container, previous);
  };

  const evictBindingState = (domBindingId: string): void => {
    retainedSnapshots.delete(domBindingId);
    queuedBindings.delete(domBindingId);
    sentBindings.delete(domBindingId);
  };

  const detachContainer = (container: Element): void => {
    const prev = containerMap.get(container);
    if (prev !== undefined) {
      stripDimSynchronously(container, prev);
      evictBindingState(prev.domBindingId);
      containerMap.delete(container);
    }
    visibleObserver?.unobserve(container);
    belowObserver?.unobserve(container);
    mountedContainers.delete(container);
    visibleContainers.delete(container);
    belowContainers.delete(container);
  };

  const handleRecycledContainer = (
    container: Element,
    previous: TrackedContainerRecord,
    nextItemId: string,
    nextContentRevision: string,
  ): TrackedContainerRecord => {
    recycledCount += 1;
    // 1. Synchronously strip dimming if present before any re-observation or scheduling.
    stripDimSynchronously(container, previous);
    // 2. Evict prior binding's queued/retained state while leaving already-returned snapshots immutable.
    evictBindingState(previous.domBindingId);
    visibleContainers.delete(container);
    belowContainers.delete(container);
    // 3. Record fresh container identity in the WeakMap.
    const nextRecord: TrackedContainerRecord = Object.freeze({
      itemId: nextItemId,
      contentRevision: nextContentRevision,
      contentRevisionNumber: parseContentRevisionNumber(nextContentRevision, bindingSeq + 1),
      domBindingId: nextBindingId(),
      state: "observed",
    });
    containerMap.set(container, nextRecord);
    // 4. Synchronously unobserve + re-observe on IntersectionObservers before scheduling evaluation.
    visibleObserver?.unobserve(container);
    belowObserver?.unobserve(container);
    visibleObserver?.observe(container);
    belowObserver?.observe(container);
    return nextRecord;
  };

  const registerOrReconcileContainer = (container: Element): TrackedContainerRecord | null => {
    const idResult = options.plugin.identifyItem(container, options.document);
    if (idResult.kind === "Degraded") {
      const prev = containerMap.get(container);
      if (prev !== undefined) {
        stripDimSynchronously(container, prev);
        containerMap.set(container, Object.freeze({ ...prev, state: "degraded" }));
      }
      reportHealth("degraded");
      return null;
    }

    const { itemId, contentRevision } = idResult.identity;
    const prev = containerMap.get(container);
    if (prev === undefined) {
      // Non-evicting safety ceiling: never evict already-tracked containers during a scan,
      // preventing FIFO thrashing on non-virtualized feeds exceeding MAX_MOUNTED_TRACKED items.
      if (mountedContainers.size >= MAX_MOUNTED_TRACKED) return null;
      const record: TrackedContainerRecord = Object.freeze({
        itemId,
        contentRevision,
        contentRevisionNumber: parseContentRevisionNumber(contentRevision, bindingSeq + 1),
        domBindingId: nextBindingId(),
        state: "observed",
      });
      containerMap.set(container, record);
      mountedContainers.add(container);
      visibleObserver?.observe(container);
      belowObserver?.observe(container);
      return record;
    }

    if (prev.itemId !== itemId || prev.contentRevision !== contentRevision) {
      return handleRecycledContainer(container, prev, itemId, contentRevision);
    }

    return prev;
  };

  const isRunning = (): boolean => active && !disposed;

  const isTabForeground = (): boolean => {
    if (!foreground) return false;
    if (options.isForeground !== undefined && !options.isForeground()) return false;
    const vis = (options.document as { readonly visibilityState?: string }).visibilityState;
    return vis !== "hidden";
  };

  const enforceRetentionAndDispatch = (): void => {
    if (!active || disposed || !ensurePageStillSupported()) return;
    const rankedWindow = rankObservedSnapshots([...retainedSnapshots.values()], bounds);
    for (const domBindingId of [...retainedSnapshots.keys()]) {
      if (!rankedWindow.retainedDomBindingIds.has(domBindingId)) {
        retainedSnapshots.delete(domBindingId);
        queuedBindings.delete(domBindingId);
      }
    }

    if (queuedBindings.size === 0 || !isTabForeground()) return;

    windowSeq += 1;
    const plan = buildOutboundItemBatches({
      token: activeToken,
      siteId: options.siteId,
      domain: options.domain,
      effectiveRevision: options.effectiveRevision,
      windowSequence: windowSeq,
      requestIdPrefix: `req-obs-${options.pageSessionId.slice(0, 64)}`,
      initialRequestSeq: seqBox.next,
      rankedWindow,
      queuedDomBindingIds: queuedBindings,
      nowMs: nowMs(),
      bounds,
    });
    seqBox.next = plan.nextRequestSeq;

    for (const bindingId of plan.dispatchedDomBindingIds) {
      queuedBindings.delete(bindingId);
      addBoundedSetEntry(sentBindings, bindingId, bounds.maxRetainedSnapshots * 2);
    }
    for (const bindingId of plan.skippedOversizedDomBindingIds) {
      queuedBindings.delete(bindingId);
    }
    for (const batch of plan.batches) {
      if (!isRunning()) break;
      batchesDispatched += 1;
      void options.dispatchBatch(batch);
    }
  };

  const captureSnapshotForEntry = (
    container: Element,
    record: TrackedContainerRecord,
    entry: ObservationIntersectionEntryLike,
    isVisible: boolean,
  ): void => {
    const existing = retainedSnapshots.get(record.domBindingId);
    const rect = entry.boundingClientRect;
    if (
      existing !== undefined &&
      existing.itemId === record.itemId &&
      existing.contentRevision === record.contentRevision
    ) {
      const enteringVisibleNow = isVisible && !existing.isVisible;
      const updated = Object.freeze({
        ...existing,
        isVisible,
        sightingId: enteringVisibleNow ? nextSightingId() : existing.sightingId,
        enteredAtMs: enteringVisibleNow ? nowMs() : existing.enteredAtMs,
        viewportOrder: Object.freeze({
          top: rect.top,
          left: rect.left,
          sequence: existing.viewportOrder.sequence,
        }),
      });
      retainedSnapshots.set(record.domBindingId, updated);
      if (enteringVisibleNow && !sentBindings.has(record.domBindingId)) {
        queuedBindings.add(record.domBindingId);
      }
      return;
    }

    const snapResult = options.plugin.snapshotItem(container, options.document, extractionBounds);
    if (snapResult.kind === "Degraded") {
      containerMap.set(container, Object.freeze({ ...record, state: "degraded" }));
      reportHealth("degraded");
      return;
    }

    const { extraction, itemId, contentRevision } = snapResult.snapshot;
    if (itemId !== record.itemId || contentRevision !== record.contentRevision) {
      handleRecycledContainer(container, record, itemId, contentRevision);
      return;
    }
    if (extraction.kind === "Degraded") {
      containerMap.set(container, Object.freeze({ ...record, state: "degraded" }));
      reportHealth("degraded");
      return;
    }
    if (extraction.kind === "EmptyText") {
      // EmptyText skips inference without emitting Degraded (ADR-0064).
      containerMap.set(container, Object.freeze({ ...record, state: "emptyText" }));
      reportHealth("ok");
      return;
    }

    const snapshot = createObservedItemSnapshot(
      {
        siteId: options.siteId,
        pageSessionId: options.pageSessionId,
        itemId,
        sightingId: nextSightingId(),
        domBindingId: record.domBindingId,
        contentRevision,
        fallbackRevisionNumber: record.contentRevisionNumber,
        rawText: extraction.text,
        isVisible,
        viewportOrder: {
          top: rect.top,
          left: rect.left,
          sequence: bindingSeq,
        },
        enteredAtMs: nowMs(),
      },
      bounds,
    );
    if (snapshot === null) return;

    reportHealth("ok");
    if (!isRunning()) return;
    retainedSnapshots.set(record.domBindingId, snapshot);
    if (!sentBindings.has(record.domBindingId)) {
      queuedBindings.add(record.domBindingId);
    }
  };

  const ensurePageStillSupported = (): boolean => {
    if (options.getUrl === undefined) return true;
    const liveUrl = options.getUrl();
    if (liveUrl.href !== activeHref) {
      if (
        options.onUrlChanged === undefined &&
        options.plugin.matchesPage(liveUrl, options.document).kind === "Idle"
      ) {
        reportHealth("ok");
      }
      stopAndTeardown();
      options.onUrlChanged?.(liveUrl);
      return false;
    }
    const liveMatch = options.plugin.matchesPage(liveUrl, options.document);
    if (liveMatch.kind === "Supported") return true;
    if (liveMatch.kind === "Idle") reportHealth("ok");
    stopAndTeardown();
    return false;
  };

  const handleIntersectionEntries = (
    entries: readonly ObservationIntersectionEntryLike[],
    lane: "visible" | "below",
  ): void => {
    if (!active || disposed || !ensurePageStillSupported()) return;
    for (const entry of entries) {
      if (!isRunning()) return;
      const container = entry.target;
      if (!mountedContainers.has(container)) continue;

      const prev = containerMap.get(container);
      if (prev === undefined) continue;
      const reconciled = registerOrReconcileContainer(container);
      if (!isRunning()) return;
      if (reconciled === null) continue;
      if (reconciled.domBindingId !== prev.domBindingId) {
        // Container recycled in place; wait for the re-observed intersection entry.
        continue;
      }

      if (lane === "visible") {
        if (entry.rootBounds?.bottom !== undefined) {
          lastVisibleViewportBottom = entry.rootBounds.bottom;
        }
        if (entry.isIntersecting) {
          visibleContainers.add(container);
          belowContainers.delete(container);
          captureSnapshotForEntry(container, reconciled, entry, true);
        } else {
          visibleContainers.delete(container);
          const viewportBottom = entry.rootBounds?.bottom ?? resolveViewportBottom(entry);
          const exitedIntoBelowZone =
            viewportBottom !== undefined &&
            entry.boundingClientRect.top >= viewportBottom &&
            entry.boundingClientRect.top < viewportBottom * 2;
          if (exitedIntoBelowZone) {
            belowContainers.add(container);
            captureSnapshotForEntry(container, reconciled, entry, false);
          } else if (!belowContainers.has(container)) {
            retainedSnapshots.delete(reconciled.domBindingId);
            queuedBindings.delete(reconciled.domBindingId);
          }
        }
      } else {
        const viewportBottom = resolveViewportBottom(entry);
        const isBelowViewport =
          entry.isIntersecting &&
          !visibleContainers.has(container) &&
          (viewportBottom === undefined || entry.boundingClientRect.top >= viewportBottom);
        if (isBelowViewport) {
          belowContainers.add(container);
          captureSnapshotForEntry(container, reconciled, entry, false);
        } else {
          belowContainers.delete(container);
          if (!visibleContainers.has(container)) {
            retainedSnapshots.delete(reconciled.domBindingId);
            queuedBindings.delete(reconciled.domBindingId);
          }
        }
      }
    }

    enforceRetentionAndDispatch();
  };

  const scanDiscoveredItems = (): void => {
    if (!active || disposed || !ensurePageStillSupported()) return;

    const discovered = options.plugin.discoverItems(rootNode, options.document);
    if (discovered.kind === "Degraded") {
      reportHealth("degraded");
      return;
    }

    const activeElements = new Set<Element>(discovered.items);
    for (const existing of [...mountedContainers]) {
      const connected = (existing as { readonly isConnected?: boolean }).isConnected;
      if (!activeElements.has(existing) || connected === false) {
        detachContainer(existing);
      }
    }

    let hadDegradedContainer = false;
    for (const container of discovered.items) {
      if (!isRunning()) return;
      const record = registerOrReconcileContainer(container);
      if (record === null || record.state === "degraded") {
        hadDegradedContainer = true;
      }
    }

    if (!isRunning()) return;
    if (!hadDegradedContainer) {
      reportHealth("ok");
      if (!isRunning()) return;
    }
    enforceRetentionAndDispatch();
  };

  const stopAndTeardown = (): void => {
    if (disposed) return;
    disposed = true;
    active = false;

    mutationObserver?.disconnect();
    mutationObserver = null;
    visibleObserver?.disconnect();
    visibleObserver = null;
    belowObserver?.disconnect();
    belowObserver = null;

    for (const container of [...dimmedContainers]) {
      const prev = containerMap.get(container);
      if (prev !== undefined) stripDimSynchronously(container, prev);
    }
    dimmedContainers.clear();
    mountedContainers.clear();
    visibleContainers.clear();
    belowContainers.clear();
    retainedSnapshots.clear();
    queuedBindings.clear();
    sentBindings.clear();
    containerMap = new WeakMap<Element, TrackedContainerRecord>();
  };

  return {
    start: () => {
      if (disposed || active) return;
      const currentUrl = options.getUrl !== undefined ? options.getUrl() : options.url;
      activeHref = currentUrl.href;
      const match = options.plugin.matchesPage(currentUrl, options.document);
      if (match.kind === "Idle") {
        // Out-of-scope views (e.g. Explore/Profile grids, login walls) remain idle without Degraded (ADR-0064).
        reportHealth("ok");
        return;
      }
      if (match.kind !== "Supported") return;

      visibleObserver = factories.createIntersectionObserver(
        (entries) => {
          handleIntersectionEntries(entries, "visible");
        },
        { rootMargin: "0px", threshold: 0 },
      );
      belowObserver = factories.createIntersectionObserver(
        (entries) => {
          handleIntersectionEntries(entries, "below");
        },
        { rootMargin: BELOW_VIEWPORT_ROOT_MARGIN, threshold: 0 },
      );
      mutationObserver = factories.createMutationObserver(() => {
        scanDiscoveredItems();
      });

      const docEl = (options.document as { readonly documentElement?: Node | null })
        .documentElement;
      const observeTarget: Node =
        rootNode === options.document ? (docEl ?? options.document) : rootNode;
      mutationObserver.observe(observeTarget, {
        childList: true,
        subtree: true,
        characterData: true,
      });

      active = true;
      scanDiscoveredItems();
    },
    stopAndTeardown,
    setForeground: (nextForeground: boolean) => {
      foreground = nextForeground;
      if (foreground) enforceRetentionAndDispatch();
    },
    updateActivationToken: (nextToken: ActivationToken) => {
      activeToken = nextToken;
    },
    markContainerDimmed: (container: Element) => {
      if (!active || disposed || !mountedContainers.has(container)) return false;
      const prev = containerMap.get(container);
      if (prev === undefined) return false;
      const next = Object.freeze({ ...prev, state: "dimmed" as const });
      containerMap.set(container, next);
      dimmedContainers.add(container);
      const anchors = options.plugin.presentationAnchors(container);
      const dimTarget = anchors.kind === "Anchors" ? anchors.anchors.dimTarget : container;
      dimTarget.setAttribute(DIMMED_ATTRIBUTE, "true");
      return true;
    },
    getSnapshot: (domBindingId: string) => retainedSnapshots.get(domBindingId),
    getRetainedSnapshots: () => Object.freeze([...retainedSnapshots.values()]),
    getTrackedContainerState: (container: Element) => containerMap.get(container),
    getStats: () =>
      Object.freeze({
        active,
        disposed,
        activeObserverCount:
          (mutationObserver !== null ? 1 : 0) +
          (visibleObserver !== null ? 1 : 0) +
          (belowObserver !== null ? 1 : 0),
        retainedSnapshotCount: retainedSnapshots.size,
        trackedMountedCount: mountedContainers.size,
        batchesDispatched,
        recycledCount,
        dimStripsCount,
      }),
  };
}
