/**
 * End-to-end integration tests wiring `PageActivationController` (042),
 * `createContentObservationHost` (`platform-web-extension`),
 * `createBoundedObservationHost` (`content-filtering/Composition`),
 * `BackgroundBridgeAdapter`, and `BackgroundNativeRelay` + fake native bridge
 * (@task-044, @REQ-EFFICIENCY, @REQ-SITE-CHOICE, B1, B4, B5, B6, A1,
 * @entry-platform-web-extension-20261229-02).
 */

import {
  type ObservationIntersectionEntryLike,
  type ObservationObserverFactories,
  type SitePlugin,
} from "@unpolar/content-filtering/Composition";
import {
  type NativeRequestMessage,
  type NativeResponseMessage,
  decodeNativeRequestObject,
  encodeContractMessageObject,
} from "@unpolar/shared-contracts";
import { describe, expect, it } from "vitest";

import { createSafariNativeTransport } from "../src/background/batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { createBackgroundNativeRelay } from "../src/background/nativeRelay.js";
import type {
  ExtensionMessageSender,
  RuntimeMessageListener,
  SafariExtensionApi,
} from "../src/browserApi.js";
import { createContentObservationHost } from "../src/content/observationHost.js";
import {
  type PageLifecycleDocument,
  type PageLifecycleWindow,
  createPageActivationController,
} from "../src/content/pageActivation.js";
import {
  DEFAULT_WAIT,
  FIXTURE_ORIGIN,
  FIXTURE_SITE_ID,
  SCHEMA_VERSION,
  makeRevision,
} from "./fixtures/pageActivationHarness.js";

function createLocalSyntheticFeed() {
  interface LocalNode {
    itemId: string;
    text: string;
    top: number;
    isConnected: boolean;
    attrs: Map<string, string>;
    setAttribute(name: string, value: string): void;
    removeAttribute(name: string): void;
    getAttribute(name: string): string | null;
  }
  const nodes: LocalNode[] = [];
  let bodyWholeReads = 0;
  let itemTextReads = 0;
  const mutObservers = new Set<() => void>();
  const intObservers = new Set<{
    readonly lane: "visible" | "below";
    readonly cb: (entries: readonly ObservationIntersectionEntryLike[]) => void;
    readonly targets: Set<LocalNode>;
  }>();

  const doc = {
    body: {
      get textContent() {
        bodyWholeReads += 1;
        return "";
      },
    },
    documentElement: { nodeName: "HTML" },
  } as unknown as Document;

  const observerFactories: ObservationObserverFactories = {
    createMutationObserver(cb) {
      const fn = () => {
        cb([{ type: "childList" }]);
      };
      return {
        observe: () => {
          mutObservers.add(fn);
        },
        disconnect: () => {
          mutObservers.delete(fn);
        },
      };
    },
    createIntersectionObserver(cb, opts) {
      const entry = {
        lane:
          opts?.rootMargin && opts.rootMargin !== "0px" ? ("below" as const) : ("visible" as const),
        cb,
        targets: new Set<LocalNode>(),
      };
      intObservers.add(entry);
      return {
        observe: (t) => {
          entry.targets.add(t as unknown as LocalNode);
        },
        unobserve: (t) => {
          entry.targets.delete(t as unknown as LocalNode);
        },
        disconnect: () => {
          entry.targets.clear();
          intObservers.delete(entry);
        },
      };
    },
  };

  const plugin: SitePlugin = {
    contractVersion: 2,
    manifest: {
      schema: 1,
      siteId: FIXTURE_SITE_ID as SitePlugin["manifest"]["siteId"],
      name: "Fixture Feed",
      matches: ["https://fixture.example/*" as SitePlugin["manifest"]["matches"][number]],
      reads: ["Posts"],
    },
    matchesPage: () => ({ kind: "Supported", view: "home" }),
    discoverItems: () => ({
      kind: "Items",
      items: nodes.filter((n) => n.isConnected) as unknown as readonly Element[],
    }),
    extractText: (item) => {
      itemTextReads += 1;
      const node = item as unknown as LocalNode;
      return {
        kind: "Extracted",
        text: node.text,
        charCount: node.text.length,
        utf8ByteCount: node.text.length,
        truncated: false,
      };
    },
    identifyItem: (item) => {
      const node = item as unknown as LocalNode;
      return {
        kind: "Identity",
        identity: { itemId: node.itemId, contentRevision: "rev-1", ephemeral: false },
      };
    },
    snapshotItem: (item, _d, bounds) => {
      const node = item as unknown as LocalNode;
      return {
        kind: "Snapshot",
        snapshot: {
          itemId: node.itemId,
          contentRevision: "rev-1",
          ephemeral: false,
          extraction: plugin.extractText(item, bounds),
        },
      };
    },
    presentationAnchors: (item) => ({
      kind: "Anchors",
      anchors: { dimTarget: item, controlAnchor: item },
    }),
  };

  return {
    document: doc,
    plugin,
    observerFactories,
    metrics: {
      get activeObservers() {
        return mutObservers.size + intObservers.size;
      },
      get bodyWholeReads() {
        return bodyWholeReads;
      },
      get itemTextReads() {
        return itemTextReads;
      },
    },
    insertItem(itemId: string, text: string, top: number) {
      const attrs = new Map<string, string>();
      nodes.push({
        itemId,
        text,
        top,
        isConnected: true,
        attrs,
        setAttribute: (name, value) => {
          attrs.set(name, value);
        },
        removeAttribute: (name) => {
          attrs.delete(name);
        },
        getAttribute: (name) => attrs.get(name) ?? null,
      });
    },
    getItemNode(itemId: string): Element | null {
      const found = nodes.find((n) => n.itemId === itemId);
      return found ? (found as unknown as Element) : null;
    },
    getItemAttr(itemId: string, name: string): string | null {
      return nodes.find((n) => n.itemId === itemId)?.getAttribute(name) ?? null;
    },
    notifyMutations() {
      for (const fn of [...mutObservers]) fn();
    },
    scrollToViewport(viewportTop: number, viewportHeight = 600) {
      for (const obs of [...intObservers]) {
        const rootBounds = {
          top: 0,
          left: 0,
          bottom: obs.lane === "visible" ? viewportHeight : viewportHeight * 2,
        };
        const entries: ObservationIntersectionEntryLike[] = [...obs.targets].map((n) => {
          const relTop = n.top - viewportTop;
          const relBottom = relTop + 100;
          const isIntersecting =
            obs.lane === "visible"
              ? relBottom > 0 && relTop < viewportHeight
              : relBottom > 0 && relTop < viewportHeight * 2;
          return {
            target: n as unknown as Element,
            isIntersecting,
            boundingClientRect: { top: relTop, left: 0, bottom: relBottom },
            rootBounds,
          };
        });
        if (entries.length > 0) obs.cb(entries);
      }
    },
  };
}

function createWiredEnv(initialStatus: "on" | "off" | "needsSafariAccess" | "agreementMissing") {
  let siteStatus: "on" | "off" | "needsSafariAccess" | "agreementMissing" = initialStatus;
  let revNum = 1;
  const nativeRequests: NativeRequestMessage[] = [];
  const runtimeListeners = new Set<RuntimeMessageListener>();

  const invokeNative = (_app: string, raw: unknown): Promise<unknown> => {
    const decoded = decodeNativeRequestObject(raw);
    if (!decoded.ok) {
      return Promise.reject(new Error(`invalid native request: ${decoded.error.code}`));
    }
    const req = decoded.value;
    nativeRequests.push(req);

    if (req.type === "GetSiteStatus") {
      const resp: NativeResponseMessage = {
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "GetSiteStatusResponse",
        consentStatus: siteStatus === "agreementMissing" ? "missing" : "current",
        globalFilteringEnabled: true,
        modelReadiness: { kind: "ready" },
        effectiveRevision: makeRevision(revNum),
        waitSettings: DEFAULT_WAIT,
        sites: [
          {
            siteId: FIXTURE_SITE_ID,
            status:
              siteStatus === "on"
                ? { kind: "on" }
                : siteStatus === "off"
                  ? { kind: "off" }
                  : siteStatus === "agreementMissing"
                    ? { kind: "paused", reason: "agreementMissing" }
                    : { kind: "needsSafariAccess" },
            activeQuestions: 2,
            isNew: false,
          },
        ],
        importedSites: [],
      };
      return Promise.resolve(encodeContractMessageObject(resp));
    }

    if (req.type === "ItemBatch") {
      const resp: NativeResponseMessage = {
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "ItemBatchResponse",
        token: req.token,
        effectiveRevision: makeRevision(revNum),
        results: req.items.map((item) => ({
          itemId: item.itemId,
          sightingId: item.sightingId,
          contentRevision: item.contentRevision,
          decision: { kind: "visible", observations: [] },
        })),
        stateTransition: siteStatus === "agreementMissing" ? "stopAndReveal" : null,
      };
      return Promise.resolve(encodeContractMessageObject(resp));
    }

    return Promise.reject(new Error(`unexpected request type: ${req.type}`));
  };

  const bgApi: SafariExtensionApi = {
    runtime: { id: "unpolar-ext-test" },
    tabs: {
      sendMessage: (_tabId, message) => {
        for (const listener of runtimeListeners) {
          void listener(message, { id: "unpolar-ext-test" });
        }
        return Promise.resolve(undefined);
      },
      onActivated: { addListener: () => undefined },
      onRemoved: { addListener: () => undefined },
    },
    windows: { onFocusChanged: { addListener: () => undefined } },
  };

  const transport = createSafariNativeTransport(bgApi, { invokeNative });
  const bridge = createBackgroundBridgeAdapter({
    transport,
    instanceId: "bg-044-wire",
    expectedExtensionId: "unpolar-ext-test",
    api: bgApi,
  });
  const relay = createBackgroundNativeRelay({
    transport,
    instanceId: "bg-044-wire",
    expectedExtensionId: "unpolar-ext-test",
    api: bgApi,
  });

  const sender: ExtensionMessageSender = {
    id: "unpolar-ext-test",
    url: `${FIXTURE_ORIGIN}/feed`,
    origin: FIXTURE_ORIGIN,
    tab: { id: 44, url: `${FIXTURE_ORIGIN}/feed` },
  };

  const pageApi: SafariExtensionApi = {
    runtime: {
      sendMessage: (msg: unknown) => {
        const type = (msg as { readonly type?: string } | null)?.type;
        if (type === "ItemBatch") {
          return relay.relayNativeRequest(msg, sender);
        }
        return bridge.handleContentMessage(msg, sender);
      },
      onMessage: {
        addListener: (l) => {
          runtimeListeners.add(l);
        },
        removeListener: (l) => {
          runtimeListeners.delete(l);
        },
      },
    },
  };

  const docListeners = new Map<string, Set<() => void>>();
  const winListeners = new Map<string, Set<(e?: { readonly persisted?: boolean }) => void>>();
  const lifecycleDoc: PageLifecycleDocument & {
    visibilityState: string;
    dispatch(type: string): void;
  } = {
    visibilityState: "visible",
    addEventListener(type, listener) {
      const s = docListeners.get(type) ?? new Set();
      s.add(listener);
      docListeners.set(type, s);
    },
    removeEventListener(type, listener) {
      docListeners.get(type)?.delete(listener);
    },
    dispatch(type) {
      for (const l of docListeners.get(type) ?? []) l();
    },
  };
  const lifecycleWin: PageLifecycleWindow & {
    dispatch(type: string, e?: { readonly persisted?: boolean }): void;
  } = {
    addEventListener(type, listener) {
      const s = winListeners.get(type) ?? new Set();
      s.add(listener);
      winListeners.set(type, s);
    },
    removeEventListener(type, listener) {
      winListeners.get(type)?.delete(listener);
    },
    dispatch(type, e) {
      for (const l of winListeners.get(type) ?? []) l(e);
    },
  };

  return {
    pageApi,
    lifecycleDoc,
    lifecycleWin,
    nativeRequests,
    setStatus(next: "on" | "off" | "needsSafariAccess" | "agreementMissing") {
      siteStatus = next;
      revNum += 1;
    },
  };
}

describe("Task 044 web-extension observation host wiring (044-bdd)", () => {
  it("@task-044 @REQ-EFFICIENCY @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-02 B1 B4 B5: active page batches observations via batching transport with zero per-item status calls and detaches cleanly across disablement, navigation, permission loss, and repeated cycles", async () => {
    const env = createWiredEnv("on");
    const feed = createLocalSyntheticFeed();

    const host = createContentObservationHost({
      plugin: feed.plugin,
      document: feed.document,
      url: new URL(`${FIXTURE_ORIGIN}/feed`),
      domain: "127.0.0.1",
      observerFactories: feed.observerFactories,
      api: env.pageApi,
    });
    const controller = createPageActivationController({
      siteId: FIXTURE_SITE_ID,
      origin: FIXTURE_ORIGIN,
      pageSessionId: "sess-044-wire-1",
      host,
      api: env.pageApi,
      doc: env.lifecycleDoc,
      win: env.lifecycleWin,
    });

    for (let i = 1; i <= 12; i += 1) {
      feed.insertItem(`wire-post-${String(i)}`, `Synthetic wired post ${String(i)}`, (i - 1) * 90);
    }

    expect((await controller.start()).mode).toBe("active");
    expect(feed.metrics.activeObservers).toBe(3);
    const statusCallsAfterStart = env.nativeRequests.filter(
      (r) => r.type === "GetSiteStatus",
    ).length;
    expect(statusCallsAfterStart).toBe(1);

    feed.scrollToViewport(0, 600);
    await new Promise((resolve) => setTimeout(resolve, 10));

    // Zero per-item native GetSiteStatus calls; ItemBatch routed cleanly through batching/nativeTransport.
    expect(env.nativeRequests.filter((r) => r.type === "GetSiteStatus")).toHaveLength(
      statusCallsAfterStart,
    );
    const itemBatches = env.nativeRequests.filter((r) => r.type === "ItemBatch");
    expect(itemBatches.length).toBeGreaterThanOrEqual(1);
    expect(itemBatches.every((b) => b.items.length <= 8)).toBe(true);

    // B4 (navigation via pagehide) + B5 (repeated activation/teardown cycles) detach observers and snapshots.
    for (let cycle = 0; cycle < 3; cycle += 1) {
      env.lifecycleWin.dispatch("pagehide");
      expect(feed.metrics.activeObservers).toBe(0);
      expect(host.innerHost.getActiveSession()).toBeNull();

      env.lifecycleWin.dispatch("pageshow", { persisted: true });
      await new Promise((resolve) => setTimeout(resolve, 10));
      expect(controller.getState().mode).toBe("active");
      expect(feed.metrics.activeObservers).toBe(3);
    }

    // B4 (permission loss -> needsSafariAccess) tears down observation cleanly.
    env.setStatus("needsSafariAccess");
    expect((await controller.refresh()).mode).toBe("inert");
    expect(feed.metrics.activeObservers).toBe(0);
    expect(host.innerHost.getActiveSession()).toBeNull();

    // Re-enable, then B4 (site off) tears down cleanly.
    env.setStatus("on");
    expect((await controller.refresh()).mode).toBe("active");
    expect(feed.metrics.activeObservers).toBe(3);

    env.setStatus("off");
    expect((await controller.refresh()).mode).toBe("inert");
    expect(feed.metrics.activeObservers).toBe(0);
    expect(host.innerHost.getActiveSession()).toBeNull();

    controller.dispose();
  });

  it("@task-044 @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-02 B6: site off reads zero item text and retains zero candidates across scroll and mutations", async () => {
    const env = createWiredEnv("off");
    const feed = createLocalSyntheticFeed();

    for (let i = 1; i <= 10; i += 1) {
      feed.insertItem(
        `off-post-${String(i)}`,
        `Off-site synthetic text ${String(i)}`,
        (i - 1) * 90,
      );
    }

    const host = createContentObservationHost({
      plugin: feed.plugin,
      document: feed.document,
      url: new URL(`${FIXTURE_ORIGIN}/feed`),
      domain: "127.0.0.1",
      observerFactories: feed.observerFactories,
      api: env.pageApi,
    });
    const controller = createPageActivationController({
      siteId: FIXTURE_SITE_ID,
      origin: FIXTURE_ORIGIN,
      pageSessionId: "sess-044-wire-b6",
      host,
      api: env.pageApi,
      doc: env.lifecycleDoc,
      win: env.lifecycleWin,
    });

    expect((await controller.start()).mode).toBe("inert");
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);
    feed.scrollToViewport(500, 600);

    expect(feed.metrics.activeObservers).toBe(0);
    expect(feed.metrics.itemTextReads).toBe(0);
    expect(feed.metrics.bodyWholeReads).toBe(0);
    expect(host.innerHost.getActiveSession()).toBeNull();
    expect(env.nativeRequests.filter((r) => r.type === "ItemBatch")).toHaveLength(0);

    // Null activationToken fails closed without attaching observers or sending ItemBatch.
    host.startObservation({
      siteId: FIXTURE_SITE_ID,
      origin: FIXTURE_ORIGIN,
      pageSessionId: "sess-044-wire-notok",
      effectiveRevision: makeRevision(1),
      waitSettings: DEFAULT_WAIT,
      activeQuestions: 1,
      activationToken: null,
    });
    expect(feed.metrics.activeObservers).toBe(0);
    expect(host.innerHost.getActiveSession()).toBeNull();

    controller.dispose();
  });

  it("@task-041 @REQ-INFORMED-CONSENT @entry-platform-web-extension-20261231-01 B5: withdrawing agreement reveals an already-dimmed page on focus and stops further requests", async () => {
    const env = createWiredEnv("on");
    const feed = createLocalSyntheticFeed();
    feed.insertItem("dimmed-post-1", "Synthetic dimmed post text", 20);
    const strippedNodes: Element[] = [];

    const host = createContentObservationHost({
      plugin: feed.plugin,
      document: feed.document,
      url: new URL(`${FIXTURE_ORIGIN}/feed`),
      domain: "127.0.0.1",
      observerFactories: feed.observerFactories,
      onStripDim: (node) => {
        strippedNodes.push(node);
      },
      api: env.pageApi,
    });
    const controller = createPageActivationController({
      siteId: FIXTURE_SITE_ID,
      origin: FIXTURE_ORIGIN,
      pageSessionId: "sess-041-b5-withdraw",
      host,
      api: env.pageApi,
      doc: env.lifecycleDoc,
      win: env.lifecycleWin,
    });

    expect((await controller.start()).mode).toBe("active");
    feed.scrollToViewport(0, 600);
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(feed.metrics.activeObservers).toBe(3);

    // Mark an already-observed item as dimmed on the open Safari page before consent withdrawal.
    const dimmedNode = feed.getItemNode("dimmed-post-1");
    expect(dimmedNode).not.toBeNull();
    const activeSession = host.innerHost.getActiveSession();
    expect(activeSession).not.toBeNull();
    expect(activeSession?.markContainerDimmed(dimmedNode as Element)).toBe(true);
    expect(feed.getItemAttr("dimmed-post-1", "data-unpolar-dimmed")).toBe("true");

    // Withdraw agreement in native storage; on page focus, refresh receives paused(agreementMissing)
    // and immediately tears down observation, stripping data-unpolar-dimmed synchronously and halting ItemBatch traffic.
    const batchesBeforeWithdraw = env.nativeRequests.filter((r) => r.type === "ItemBatch").length;
    env.setStatus("agreementMissing");
    env.lifecycleWin.dispatch("focus");
    await new Promise((resolve) => setTimeout(resolve, 15));

    expect(controller.getState().mode).toBe("inert");
    expect(feed.metrics.activeObservers).toBe(0);
    expect(host.innerHost.getActiveSession()).toBeNull();
    expect(strippedNodes).toHaveLength(1);
    expect(feed.getItemAttr("dimmed-post-1", "data-unpolar-dimmed")).toBeNull();

    feed.insertItem("post-after-withdraw", "Must never be read after withdrawal", 140);
    feed.notifyMutations();
    feed.scrollToViewport(0, 600);
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(env.nativeRequests.filter((r) => r.type === "ItemBatch").length).toBe(
      batchesBeforeWithdraw,
    );

    controller.dispose();
  });
});
