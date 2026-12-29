/**
 * Synthetic 200-item virtualized feed and observer fixture harness for Task 044 (B1-B6, A1-A3).
 * Replaces only external DOM/observer boundaries without jsdom or network access.
 */

import {
  CONTRACT_VERSION,
  type ExtractionBounds,
  type LiteralHttpsMatchPattern,
  type PageMatchResult,
  type PluginManifest,
  type SiteId,
  type SitePlugin,
  boundExtractedText,
} from "@unpolar/sites";

import type {
  ObservationIntersectionEntryLike,
  ObservationIntersectionObserverLike,
  ObservationMutationObserverLike,
  ObservationMutationRecordLike,
  ObservationObserverFactories,
} from "../../src/Composition/index.js";

export interface SyntheticFeedElement {
  readonly nodeId: number;
  itemId: string;
  contentRevision: string;
  text: string;
  top: number;
  left: number;
  height: number;
  isConnected: boolean;
  readonly attributes: Map<string, string>;
  setAttribute(name: string, value: string): void;
  removeAttribute(name: string): void;
  getAttribute(name: string): string | null;
  getBoundingClientRect(): { readonly top: number; readonly left: number; readonly bottom: number };
}

export interface SyntheticObserverEvent {
  readonly observer: "mutation" | "visible" | "below";
  readonly action: "observe" | "unobserve" | "disconnect";
  readonly nodeId?: number;
}

export interface SyntheticFeedHarness {
  readonly document: Document;
  readonly plugin: SitePlugin;
  readonly observerFactories: ObservationObserverFactories;
  readonly elements: SyntheticFeedElement[];
  readonly observerEvents: SyntheticObserverEvent[];
  readonly metrics: {
    readonly activeMutationObservers: number;
    readonly activeIntersectionObservers: number;
    readonly activeObservers: number;
    readonly bodyWholeReads: number;
    readonly itemTextReads: number;
  };
  insertItem(
    itemId: string,
    text: string,
    top: number,
    contentRevision?: string,
  ): SyntheticFeedElement;
  removeItem(element: SyntheticFeedElement): void;
  recycleItemInPlace(
    element: SyntheticFeedElement,
    nextItemId: string,
    nextText: string,
    nextContentRevision: string,
    nextTop?: number,
  ): void;
  setPageMatch(match: PageMatchResult): void;
  setDegradedDiscovery(degraded: boolean): void;
  notifyMutations(): void;
  scrollToViewport(viewportTop: number, viewportHeight?: number): void;
}

const FIXTURE_MANIFEST: PluginManifest = Object.freeze({
  schema: 1,
  siteId: "fixture-loopback" as SiteId,
  name: "Fixture Feed",
  matches: ["https://fixture.example/*" as LiteralHttpsMatchPattern],
  reads: ["Synthetic fixture feed posts"],
});

export function createSyntheticFeedHarness(): SyntheticFeedHarness {
  const elements: SyntheticFeedElement[] = [];
  const observerEvents: SyntheticObserverEvent[] = [];

  let nextNodeId = 1;
  let bodyWholeReads = 0;
  let itemTextReads = 0;
  let pageMatch: PageMatchResult = { kind: "Supported", view: "home" };
  let degradedDiscovery = false;

  const mutationObservers = new Set<{
    readonly callback: (records: readonly ObservationMutationRecordLike[]) => void;
    connected: boolean;
  }>();

  interface TrackedIntersectionObserver {
    readonly lane: "visible" | "below";
    readonly callback: (entries: readonly ObservationIntersectionEntryLike[]) => void;
    readonly targets: Set<SyntheticFeedElement>;
    readonly lastIntersecting: Map<SyntheticFeedElement, boolean>;
    connected: boolean;
  }

  const intersectionObservers = new Set<TrackedIntersectionObserver>();

  const recordBodyRead = (): string => {
    bodyWholeReads += 1;
    return elements.map((el) => el.text).join("\n");
  };

  const syntheticBody = {
    get textContent(): string {
      return recordBodyRead();
    },
    get innerText(): string {
      return recordBodyRead();
    },
    get innerHTML(): string {
      return recordBodyRead();
    },
  };

  const syntheticDocumentElement = {
    nodeName: "HTML",
    get textContent(): string {
      return recordBodyRead();
    },
  };

  const syntheticDocument = {
    body: syntheticBody,
    documentElement: syntheticDocumentElement,
  } as unknown as Document;

  const createFeedElement = (
    itemId: string,
    text: string,
    top: number,
    contentRevision: string,
  ): SyntheticFeedElement => {
    const nodeId = nextNodeId;
    nextNodeId += 1;
    const attributes = new Map<string, string>();
    const el: SyntheticFeedElement = {
      nodeId,
      itemId,
      contentRevision,
      text,
      top,
      left: 0,
      height: 100,
      isConnected: true,
      attributes,
      setAttribute(name: string, value: string): void {
        attributes.set(name, value);
      },
      removeAttribute(name: string): void {
        attributes.delete(name);
      },
      getAttribute(name: string): string | null {
        return attributes.get(name) ?? null;
      },
      getBoundingClientRect() {
        return { top: el.top, left: el.left, bottom: el.top + el.height };
      },
    };
    return el;
  };

  const observerFactories: ObservationObserverFactories = {
    createMutationObserver(callback): ObservationMutationObserverLike {
      const state = { callback, connected: false };
      return {
        observe(): void {
          state.connected = true;
          mutationObservers.add(state);
          observerEvents.push({ observer: "mutation", action: "observe" });
        },
        disconnect(): void {
          if (state.connected) {
            state.connected = false;
            mutationObservers.delete(state);
          }
          observerEvents.push({ observer: "mutation", action: "disconnect" });
        },
      };
    },
    createIntersectionObserver(callback, options): ObservationIntersectionObserverLike {
      const lane: "visible" | "below" =
        options?.rootMargin !== undefined && options.rootMargin !== "0px" ? "below" : "visible";
      const state: TrackedIntersectionObserver = {
        lane,
        callback,
        targets: new Set<SyntheticFeedElement>(),
        lastIntersecting: new Map<SyntheticFeedElement, boolean>(),
        connected: true,
      };
      intersectionObservers.add(state);
      return {
        observe(target: Element): void {
          if (!state.connected) return;
          const synthetic = target as unknown as SyntheticFeedElement;
          state.targets.add(synthetic);
          // Per W3C IntersectionObserver spec, observe() schedules an initial observation entry.
          state.lastIntersecting.delete(synthetic);
          observerEvents.push({ observer: lane, action: "observe", nodeId: synthetic.nodeId });
        },
        unobserve(target: Element): void {
          const synthetic = target as unknown as SyntheticFeedElement;
          state.targets.delete(synthetic);
          state.lastIntersecting.delete(synthetic);
          observerEvents.push({ observer: lane, action: "unobserve", nodeId: synthetic.nodeId });
        },
        disconnect(): void {
          if (state.connected) {
            state.connected = false;
            state.targets.clear();
            state.lastIntersecting.clear();
            intersectionObservers.delete(state);
          }
          observerEvents.push({ observer: lane, action: "disconnect" });
        },
      };
    },
  };

  const plugin: SitePlugin = {
    contractVersion: CONTRACT_VERSION,
    manifest: FIXTURE_MANIFEST,
    matchesPage(): PageMatchResult {
      return pageMatch;
    },
    discoverItems() {
      if (degradedDiscovery) {
        return { kind: "Degraded", reason: "missingItemContainers" };
      }
      return {
        kind: "Items",
        items: elements.filter((el) => el.isConnected) as unknown as readonly Element[],
      };
    },
    extractText(item: Element, bounds: ExtractionBounds) {
      itemTextReads += 1;
      const el = item as unknown as SyntheticFeedElement;
      if (el.text.length === 0) return { kind: "EmptyText" };
      const bounded = boundExtractedText(el.text, bounds);
      return { kind: "Extracted", ...bounded };
    },
    identifyItem(item: Element) {
      const el = item as unknown as SyntheticFeedElement;
      return {
        kind: "Identity",
        identity: {
          itemId: el.itemId,
          contentRevision: el.contentRevision,
          ephemeral: false,
        },
      };
    },
    snapshotItem(item: Element, _doc: Document, bounds: ExtractionBounds) {
      const el = item as unknown as SyntheticFeedElement;
      const extraction = plugin.extractText(item, bounds);
      return {
        kind: "Snapshot",
        snapshot: {
          itemId: el.itemId,
          contentRevision: el.contentRevision,
          ephemeral: false,
          extraction,
        },
      };
    },
    presentationAnchors(item: Element) {
      return {
        kind: "Anchors",
        anchors: {
          dimTarget: item,
          controlAnchor: item,
        },
      };
    },
  };

  const notifyMutations = (): void => {
    for (const obs of [...mutationObservers]) {
      if (obs.connected) obs.callback([{ type: "childList" }]);
    }
  };

  const scrollToViewport = (viewportTop: number, viewportHeight = 600): void => {
    const viewportBottom = viewportTop + viewportHeight;
    const lookaheadBottom = viewportBottom + viewportHeight;

    for (const obs of [...intersectionObservers]) {
      if (!obs.connected || obs.targets.size === 0) continue;
      // Per W3C IntersectionObserver spec, `entry.rootBounds` already incorporates `rootMargin`,
      // and entries are emitted only on initial observation after observe() or when `isIntersecting`
      // transitions (threshold: 0).
      const rootBounds = {
        top: 0,
        left: 0,
        bottom: obs.lane === "visible" ? viewportHeight : viewportHeight * 2,
      };
      const entries: ObservationIntersectionEntryLike[] = [];
      for (const el of obs.targets) {
        if (!el.isConnected) continue;
        const relTop = el.top - viewportTop;
        const relBottom = el.top + el.height - viewportTop;
        const isIntersecting =
          obs.lane === "visible"
            ? relBottom > 0 && relTop < viewportHeight
            : el.top + el.height > viewportTop && el.top < lookaheadBottom;
        const prevIntersecting = obs.lastIntersecting.get(el);
        if (prevIntersecting !== undefined && prevIntersecting === isIntersecting) {
          continue;
        }
        obs.lastIntersecting.set(el, isIntersecting);
        entries.push({
          target: el as unknown as Element,
          isIntersecting,
          boundingClientRect: { top: relTop, left: el.left, bottom: relBottom },
          rootBounds,
        });
      }
      if (entries.length > 0) obs.callback(entries);
    }
  };

  return {
    document: syntheticDocument,
    plugin,
    observerFactories,
    elements,
    observerEvents,
    metrics: {
      get activeMutationObservers() {
        return mutationObservers.size;
      },
      get activeIntersectionObservers() {
        return intersectionObservers.size;
      },
      get activeObservers() {
        return mutationObservers.size + intersectionObservers.size;
      },
      get bodyWholeReads() {
        return bodyWholeReads;
      },
      get itemTextReads() {
        return itemTextReads;
      },
    },
    insertItem(itemId, text, top, contentRevision = "rev-1"): SyntheticFeedElement {
      const el = createFeedElement(itemId, text, top, contentRevision);
      elements.push(el);
      return el;
    },
    removeItem(element): void {
      element.isConnected = false;
      const idx = elements.indexOf(element);
      if (idx >= 0) elements.splice(idx, 1);
    },
    recycleItemInPlace(element, nextItemId, nextText, nextContentRevision, nextTop): void {
      element.itemId = nextItemId;
      element.text = nextText;
      element.contentRevision = nextContentRevision;
      if (nextTop !== undefined) element.top = nextTop;
    },
    setPageMatch(match): void {
      pageMatch = match;
    },
    setDegradedDiscovery(degraded): void {
      degradedDiscovery = degraded;
    },
    notifyMutations,
    scrollToViewport,
  };
}
