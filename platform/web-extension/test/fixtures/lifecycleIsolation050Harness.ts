/**
 * End-to-end behavioral and architecture tests for Task 050:
 * Harden X and Instagram pre-inference lifecycle and isolation
 * (@task-050, @REQ-SITE-CHOICE, @REQ-INFORMED-CONSENT, B1-B6, A1-A3,
 * @entry-platform-web-extension-20270101-02 @entry-content-filtering-20270101-01).
 *
 * Drives real bundled `@unpolar/sites/plugins/x` and `@unpolar/sites/plugins/instagram`
 * through `bootstrapBundledSiteContentScript`, `bootstrapFixtureSiteContentScript` (`020a`
 * isolated loopback route), `PageActivationController`, `ContentObservationHost`,
 * `BackgroundBridgeAdapter`, `BackgroundNativeRelay`, `PopupBackgroundController`,
 * and `initializeExtensionPopup` against generated `BUNDLED_SITE_CATALOG`.
 */

import type {
  ObservationIntersectionEntryLike,
  ObservationObserverFactories,
} from "@unpolar/content-filtering/Composition";
import {
  type NativeRequestMessage,
  type NativeResponseMessage,
  type PluginHealth,
  type SafariAccessState,
  type SiteStatus,
  decodeContractMessage,
  decodeNativeRequestObject,
  encodeContractMessageObject,
  encodeStrictUtf8,
} from "@unpolar/shared-contracts";

import { createSafariNativeTransport } from "../../src/background/batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "../../src/background/bridgeAdapter.js";
import { BUNDLED_SITE_CATALOG } from "../../src/background/bundledCatalog.js";
import {
  initializeFixtureLifecycleBackground,
  matchFixtureTabUrlToSiteId,
  resolveFixtureSafariAccess,
} from "../../src/background/fixtureLifecycleBackground.js";
import { createBackgroundNativeRelay } from "../../src/background/nativeRelay.js";
import { createPopupBackgroundController } from "../../src/background/popupController.js";
import type {
  ExtensionMessageSender,
  RuntimeMessageListener,
  SafariExtensionApi,
} from "../../src/browserApi.js";
import type { SiteRouteWindow } from "../../src/content/siteEntry.js";
import { initializeExtensionPopup } from "../../src/popup/index.js";
import { type PopupResponse, isPopupRequest } from "../../src/popupProtocol.js";
import { buildFixtureDom } from "./bundledSitesDomHarness.js";
import { TestDocument, loadLocaleI18n } from "./popupTestHarness.js";

const DEFAULT_WAIT = {
  timeoutMs: 5000,
  lateDecisionAction: "keepVisibleCacheOnly",
  windowItems: 10,
  lookaheadItems: 3,
  maxVisibleItems: 16,
  classificationCapPerMinute: 60,
  cacheEntries: 2000,
} as const;

export const SENTINEL_X = "SYNTHETIC_050_X_SECRET_POST_TEXT";
export const SENTINEL_IG = "SYNTHETIC_050_IG_SECRET_CAPTION_TEXT";

interface MutableDomPost {
  readonly container: Element;
  readonly link: Element;
  readonly textHost: Element;
}

interface MutableSiteFixtureDom {
  readonly document: Document;
  readonly observerFactories: ObservationObserverFactories;
  readonly window: SiteRouteWindow & {
    dispatch(type: string, event?: { readonly persisted?: boolean }): void;
    listenerCount(type?: string): number;
  };
  readonly docEvents: {
    setVisibility(state: "visible" | "hidden"): void;
    setFocused(focused: boolean): void;
  };
  readonly posts: MutableDomPost[];
  triggerVisible(): void;
  triggerMutation(): void;
  recyclePost(index: number, nextSourceId: string, nextText: string, nextTop?: number): void;
  editPostText(index: number, nextText: string): void;
  readonly metrics: {
    readonly activeObservers: number;
  };
}

export function serializeDiagnosticArg(value: unknown): string {
  if (value instanceof Error) return `${value.name}:${value.message}`;
  if (typeof value === "string") return value;
  if (value === undefined) return "undefined";
  try {
    return JSON.stringify(value);
  } catch {
    return "<unserializable>";
  }
}

export function createMutableSiteDom(
  site: "x" | "instagram",
  initialItems: readonly {
    readonly sourceId: string;
    readonly text: string;
    readonly top: number;
  }[],
  initialVisibility: "visible" | "hidden" = "visible",
  initialFocused = true,
): MutableSiteFixtureDom {
  const tops = new Map<Element, number>();
  const postRefs: {
    readonly container: unknown;
    readonly link: unknown;
    readonly textHost: unknown;
  }[] = [];

  const docListeners = new Map<string, Set<() => void>>();
  const winListeners = new Map<string, Set<(e?: { readonly persisted?: boolean }) => void>>();
  let visibilityState: "visible" | "hidden" = initialVisibility;
  let focused = initialFocused;

  const makePostTextChild = (value: string) => ({
    nodeType: 3,
    childNodes: [] as unknown[],
    parentElement: null as unknown,
    get nodeValue() {
      return value;
    },
    get textContent() {
      return value;
    },
  });

  const baseDom = buildFixtureDom(
    (el, txt) => {
      const containerChildren = initialItems.map((item) => {
        if (site === "x") {
          const link = el(
            "a",
            { href: `/synthetic/status/${item.sourceId}` },
            el("time", { datetime: "2027-01-01T10:00:00Z" }),
          );
          const textHost = el("div", { "data-testid": "tweetText" }, txt(item.text));
          const article = el("article", { "data-testid": "tweet" }, link, textHost);
          postRefs.push({ container: article, link, textHost });
          tops.set(article as unknown as Element, item.top);
          return article;
        }
        const link = el(
          "a",
          { href: `/p/${item.sourceId}/` },
          el("time", { datetime: "2027-01-01T10:00:00Z" }),
        );
        const textHost = el("div", { dir: "auto" }, txt(item.text));
        const article = el(
          "article",
          {},
          el("header", {}, el("a", { href: "/synthetic_author/" }, txt("synthetic_author"))),
          link,
          el("img", { alt: "Synthetic photo" }),
          textHost,
        );
        postRefs.push({ container: article, link, textHost });
        tops.set(article as unknown as Element, item.top);
        return article;
      });
      const mainAttrs = site === "x" ? { "data-testid": "primaryColumn" } : {};
      return el("body", {}, el("main", mainAttrs, ...containerChildren));
    },
    site === "x" ? "https://x.com/home" : "https://www.instagram.com/",
  );

  const mutObservers = new Set<() => void>();
  const intObservers = new Set<{
    readonly lane: "visible" | "below";
    readonly cb: (entries: readonly ObservationIntersectionEntryLike[]) => void;
    readonly targets: Set<Element>;
  }>();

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
        targets: new Set<Element>(),
      };
      intObservers.add(entry);
      return {
        observe: (t) => {
          entry.targets.add(t);
        },
        unobserve: (t) => {
          entry.targets.delete(t);
        },
        disconnect: () => {
          entry.targets.clear();
          intObservers.delete(entry);
        },
      };
    },
  };

  const docObj = baseDom.document as unknown as Record<string, unknown>;
  Object.defineProperty(docObj, "visibilityState", {
    get: () => visibilityState,
    configurable: true,
  });
  docObj["hasFocus"] = () => focused;
  docObj["addEventListener"] = (type: string, listener: () => void) => {
    const set = docListeners.get(type) ?? new Set<() => void>();
    set.add(listener);
    docListeners.set(type, set);
  };
  docObj["removeEventListener"] = (type: string, listener: () => void) => {
    docListeners.get(type)?.delete(listener);
  };

  const win: MutableSiteFixtureDom["window"] = {
    addEventListener(type, listener) {
      const set = winListeners.get(type) ?? new Set();
      set.add(listener);
      winListeners.set(type, set);
    },
    removeEventListener(type, listener) {
      winListeners.get(type)?.delete(listener);
    },
    dispatch(type, event) {
      for (const listener of [...(winListeners.get(type) ?? [])]) listener(event);
    },
    listenerCount(type) {
      if (type !== undefined) return winListeners.get(type)?.size ?? 0;
      let total = 0;
      for (const s of winListeners.values()) total += s.size;
      return total;
    },
  };

  const replaceText = (host: unknown, nextText: string): void => {
    const node = host as { childNodes: unknown[] };
    node.childNodes.length = 0;
    const textNode = makePostTextChild(nextText);
    textNode.parentElement = host;
    node.childNodes.push(textNode);
  };

  const posts: MutableDomPost[] = postRefs.map((ref) => ({
    container: ref.container as Element,
    link: ref.link as Element,
    textHost: ref.textHost as Element,
  }));

  return {
    document: baseDom.document,
    observerFactories,
    window: win,
    docEvents: {
      setVisibility(state) {
        visibilityState = state;
        for (const listener of [...(docListeners.get("visibilitychange") ?? [])]) listener();
      },
      setFocused(nextFocused) {
        focused = nextFocused;
      },
    },
    posts,
    triggerVisible() {
      for (const obs of [...intObservers]) {
        if (obs.lane !== "visible") continue;
        const entries: ObservationIntersectionEntryLike[] = [...obs.targets].map((target) => {
          const top = tops.get(target) ?? 0;
          return {
            target,
            isIntersecting: true,
            boundingClientRect: { top, left: 0, bottom: top + 100 },
            rootBounds: { top: 0, left: 0, bottom: 800 },
          };
        });
        if (entries.length > 0) obs.cb(entries);
      }
    },
    triggerMutation() {
      for (const fn of [...mutObservers]) fn();
    },
    recyclePost(index, nextSourceId, nextText, nextTop) {
      const target = posts[index];
      if (target === undefined) return;
      target.link.setAttribute(
        "href",
        site === "x" ? `/synthetic/status/${nextSourceId}` : `/p/${nextSourceId}/`,
      );
      replaceText(target.textHost, nextText);
      if (nextTop !== undefined) {
        tops.set(target.container, nextTop);
      }
    },
    editPostText(index, nextText) {
      const target = posts[index];
      if (target === undefined) return;
      replaceText(target.textHost, nextText);
    },
    metrics: {
      get activeObservers() {
        return mutObservers.size + intObservers.size;
      },
    },
  };
}

interface PairedHarnessOptions {
  readonly fixtureLoopbackMode?: boolean | undefined;
  readonly grantedOrigins?: Set<string> | undefined;
}

export function createPairedExtensionHarness(opts: PairedHarnessOptions = {}) {
  const storedChoices = new Map<string, boolean>();
  const safariAccessBySite = new Map<string, SafariAccessState>([
    ["x", "granted"],
    ["instagram", "granted"],
  ]);
  const tabListeners = new Map<number, Set<RuntimeMessageListener>>();
  const nativeRequests: NativeRequestMessage[] = [];

  let consentStatus: "current" | "missing" = "current";
  let consentRev = 1;
  let prefRev = 0;
  let nativeOffline = false;
  let nativeHang = false;
  let bgCounter = 1;

  const currentRev = () => ({
    preferencesRevision: prefRev,
    consentRevision: consentRev,
    filterRevision: 1,
    decisionSettingsRevision: 1,
    modelGeneration: 1,
    importedSiteRevision: 0,
  });

  const evaluateSiteStatus = (
    siteId: string,
    access: SafariAccessState,
    health: PluginHealth,
  ): SiteStatus => {
    if (consentStatus !== "current") return { kind: "paused", reason: "agreementMissing" };
    if (storedChoices.get(siteId) === false) return { kind: "off" };
    if (access === "notGranted") return { kind: "needsSafariAccess" };
    if (health.kind === "degraded") return { kind: "degraded", reason: health.reason };
    return { kind: "on" };
  };

  const invokeNative = (_app: string, rawMsg: unknown): Promise<unknown> => {
    const decoded = decodeContractMessage(encodeStrictUtf8(JSON.stringify(rawMsg)));
    if (!decoded.ok) {
      return Promise.reject(new Error(`Invalid CON-01 request: ${decoded.error.code}`));
    }
    const req = decoded.value as NativeRequestMessage;
    nativeRequests.push(req);

    if (nativeHang) {
      return new Promise<unknown>(() => undefined);
    }
    if (nativeOffline) {
      return Promise.reject(new Error("native handler terminated"));
    }

    if (req.type === "GetSiteStatus") {
      const healthById = new Map(req.pluginHealth.map((h) => [h.siteId, h.health] as const));
      const accessById = new Map(req.safariAccess.map((a) => [a.siteId, a.access] as const));
      const sites = BUNDLED_SITE_CATALOG.sites.map((site) => {
        const access =
          accessById.get(site.siteId) ?? safariAccessBySite.get(site.siteId) ?? "granted";
        const health = healthById.get(site.siteId) ?? { kind: "ok" as const };
        return {
          siteId: site.siteId,
          status: evaluateSiteStatus(site.siteId, access, health),
          activeQuestions: 1,
          isNew: false,
        };
      });
      const resp: NativeResponseMessage = {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "GetSiteStatusResponse",
        consentStatus,
        globalFilteringEnabled: true,
        modelReadiness: { kind: "ready" },
        effectiveRevision: currentRev(),
        waitSettings: DEFAULT_WAIT,
        sites,
        importedSites: [],
      };
      return Promise.resolve(encodeContractMessageObject(resp));
    }

    if (req.type === "ItemBatch") {
      const rev = currentRev();
      const stale =
        consentStatus !== "current" ||
        storedChoices.get(req.siteId) === false ||
        req.expectedEffectiveRevision.consentRevision !== rev.consentRevision ||
        req.expectedEffectiveRevision.preferencesRevision !== rev.preferencesRevision;
      const resp: NativeResponseMessage = {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "ItemBatchResponse",
        token: req.token,
        effectiveRevision: rev,
        results: req.items.map((item) => ({
          itemId: item.itemId,
          sightingId: item.sightingId,
          contentRevision: item.contentRevision,
          decision: {
            kind: "undecided",
            reason: stale ? "staleRevision" : "unavailable",
          },
        })),
        stateTransition: stale ? "stopAndReveal" : null,
      };
      return Promise.resolve(encodeContractMessageObject(resp));
    }

    if (req.type === "SetSiteFiltering") {
      storedChoices.set(req.siteId, req.enabled);
      prefRev += 1;
      const resp: NativeResponseMessage = {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "SetFilteringResponse",
        committed: true,
        effectiveRevision: currentRev(),
        conflictReason: null,
      };
      return Promise.resolve(encodeContractMessageObject(resp));
    }

    return Promise.reject(new Error(`Unexpected request type: ${req.type}`));
  };

  const bgApi: SafariExtensionApi = {
    runtime: { id: "unpolar-ext-050" },
    i18n: loadLocaleI18n("en"),
    permissions: {
      contains: ({ origins }) => {
        const list = origins ?? [];
        if (opts.grantedOrigins !== undefined) {
          return Promise.resolve(
            list.length > 0 && list.every((o) => opts.grantedOrigins?.has(o) === true),
          );
        }
        const matchedSite = BUNDLED_SITE_CATALOG.sites.find((s) =>
          s.matches.some((m) => list.includes(m.pattern)),
        );
        const access =
          matchedSite !== undefined
            ? (safariAccessBySite.get(matchedSite.siteId) ?? "granted")
            : "granted";
        return Promise.resolve(access === "granted");
      },
    },
    tabs: {
      sendMessage: (tabId, message) => {
        for (const listener of [...(tabListeners.get(tabId) ?? [])]) {
          void listener(message, { id: "unpolar-ext-050" });
        }
        return Promise.resolve(undefined);
      },
    },
  };

  const createBgStack = () => {
    const instanceId = `bg-050-${String(bgCounter++)}`;
    const transport = createSafariNativeTransport(bgApi, { invokeNative });
    const bridge = createBackgroundBridgeAdapter({
      transport,
      instanceId,
      expectedExtensionId: "unpolar-ext-050",
      catalog: BUNDLED_SITE_CATALOG,
      api: bgApi,
      resolveSiteAccess:
        opts.fixtureLoopbackMode === true
          ? (siteId, pageUrl) => {
              const site = BUNDLED_SITE_CATALOG.sites.find((s) => s.siteId === siteId);
              return site !== undefined
                ? resolveFixtureSafariAccess(site, bgApi, pageUrl)
                : Promise.resolve("unknown");
            }
          : undefined,
    });
    const relay = createBackgroundNativeRelay({
      transport,
      instanceId,
      expectedExtensionId: "unpolar-ext-050",
      api: bgApi,
    });
    const popup = createPopupBackgroundController({
      transport,
      instanceId,
      expectedExtensionId: "unpolar-ext-050",
      catalog: BUNDLED_SITE_CATALOG,
      api: bgApi,
      runner: bridge.runner,
      getTabPluginHealth: bridge.getTabPluginHealth,
      hasTabPluginReport: bridge.hasTabPluginReport,
      bumpTabGen: bridge.bumpTabGen,
      resolveCurrentSiteId:
        opts.fixtureLoopbackMode === true ? matchFixtureTabUrlToSiteId : undefined,
      resolveSafariAccess:
        opts.fixtureLoopbackMode === true ? resolveFixtureSafariAccess : undefined,
      onSiteStatusResponse: bridge.applyAuthoritativeStatus,
    });
    return { instanceId, transport, bridge, relay, popup };
  };

  let bg = createBgStack();

  const makePageApi = (
    tabId: number,
    pageUrl: string | (() => string),
    pageOpts: {
      readonly incognito?: boolean;
    } = {},
  ): SafariExtensionApi => {
    const getSender = (): ExtensionMessageSender => {
      const liveUrl = typeof pageUrl === "function" ? pageUrl() : pageUrl;
      return {
        id: "unpolar-ext-050",
        url: liveUrl,
        origin: new URL(liveUrl).origin,
        tab: { id: tabId, url: liveUrl, incognito: pageOpts.incognito ?? false },
      };
    };
    const listeners = tabListeners.get(tabId) ?? new Set<RuntimeMessageListener>();
    tabListeners.set(tabId, listeners);
    return {
      runtime: {
        sendMessage: (msg: unknown) => {
          if (isPopupRequest(msg)) {
            return bg.popup.handlePopupMessage(msg, { id: "unpolar-ext-050" });
          }
          const sender = getSender();
          const decodedNative = decodeNativeRequestObject(msg);
          if (decodedNative.ok && decodedNative.value.type === "ItemBatch") {
            return bg.relay.relayNativeRequest(msg, sender);
          }
          return bg.bridge.handleContentMessage(msg, sender);
        },
        onMessage: {
          addListener: (l) => {
            listeners.add(l);
          },
          removeListener: (l) => {
            listeners.delete(l);
          },
        },
      },
    };
  };

  const openPopup = async (tabId: number, tabUrl: string) => {
    const doc = new TestDocument();
    const ctrl = await initializeExtensionPopup(doc as unknown as Document, bgApi, {
      tabId,
      tabUrl,
      sendMessage: (req) => bg.popup.handlePopupMessage(req, { id: "unpolar-ext-050" }),
    });
    return { doc, state: ctrl.getCurrentState(), ctrl };
  };

  return {
    get bg() {
      return bg;
    },
    nativeRequests,
    makePageApi,
    openPopup,
    replaceBackground() {
      bg.bridge.shutdownForRestart();
      bg.relay.shutdownForRestart();
      bg = createBgStack();
    },
    withdrawConsent() {
      consentStatus = "missing";
      consentRev += 1;
    },
    disableSiteInApp(siteId: string) {
      storedChoices.set(siteId, false);
      prefRev += 1;
    },
    setSafariAccess(siteId: string, access: SafariAccessState) {
      safariAccessBySite.set(siteId, access);
    },
    setNativeOffline(offline: boolean) {
      nativeOffline = offline;
    },
    setNativeHang(hang: boolean) {
      nativeHang = hang;
    },
    closeTab(tabId: number) {
      bg.bridge.clearTabHealth(tabId);
      tabListeners.delete(tabId);
    },
  };
}

/**
 * Wires the real Debug `initializeFixtureLifecycleBackground` entry point with Safari
 * `runtime.onMessage`, `tabs.onActivated`, `tabs.onRemoved`, and `windows.onFocusChanged`
 * listener registration for paired `020a` loopback lifecycle journeys.
 */
export function createRealFixtureBackgroundHarness(opts?: {
  readonly defaultTimeoutMs?: number | undefined;
}) {
  const storedChoices = new Map<string, boolean>();
  let prefRev = 0;
  let loopbackGranted = true;
  const siteAccessGranted = new Map<string, boolean>();
  const knownTabs = new Map<number, string>();
  let nativeHang = false;
  const nativeRequests: NativeRequestMessage[] = [];
  const bgMessageListeners: RuntimeMessageListener[] = [];
  const tabActivatedListeners: ((info: {
    readonly tabId: number;
    readonly windowId: number;
  }) => void)[] = [];
  const tabRemovedListeners: ((tabId: number) => void)[] = [];
  const focusChangedListeners: ((windowId: number) => void)[] = [];
  const tabMessageListeners = new Map<number, Set<RuntimeMessageListener>>();
  const activeTabInfo = { id: 101, url: "http://127.0.0.1:41973/fixture-045a/x/home" };

  const invokeNative = (_app: string, raw: unknown): Promise<unknown> => {
    const decoded = decodeNativeRequestObject(raw);
    if (!decoded.ok) return Promise.reject(new Error(`invalid native: ${decoded.error.code}`));
    const req = decoded.value;
    nativeRequests.push(req);
    if (nativeHang) {
      return new Promise<unknown>(() => undefined);
    }
    const rev = {
      preferencesRevision: prefRev,
      consentRevision: 1,
      filterRevision: 1,
      decisionSettingsRevision: 1,
      modelGeneration: 1,
      importedSiteRevision: 0,
    };
    if (req.type === "GetSiteStatus") {
      const accessMap = new Map(req.safariAccess.map((e) => [e.siteId, e.access] as const));
      const healthMap = new Map(req.pluginHealth.map((e) => [e.siteId, e.health] as const));
      const resp: NativeResponseMessage = {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "GetSiteStatusResponse",
        consentStatus: "current",
        globalFilteringEnabled: true,
        modelReadiness: { kind: "ready" },
        effectiveRevision: rev,
        waitSettings: DEFAULT_WAIT,
        sites: BUNDLED_SITE_CATALOG.sites.map((s) => {
          const access = accessMap.get(s.siteId) ?? "granted";
          const health = healthMap.get(s.siteId) ?? { kind: "ok" };
          const status: SiteStatus =
            storedChoices.get(s.siteId) === false
              ? { kind: "off" }
              : access === "notGranted"
                ? { kind: "needsSafariAccess" }
                : health.kind === "degraded"
                  ? { kind: "degraded", reason: health.reason }
                  : { kind: "on" };
          return { siteId: s.siteId, status, activeQuestions: 1, isNew: false };
        }),
        importedSites: [],
      };
      return Promise.resolve(encodeContractMessageObject(resp));
    }
    if (req.type === "SetSiteFiltering") {
      storedChoices.set(req.siteId, req.enabled);
      prefRev += 1;
      return Promise.resolve(
        encodeContractMessageObject({
          schemaVersion: "1.0.0",
          requiredCapabilities: [],
          requestId: req.requestId,
          type: "SetFilteringResponse",
          committed: true,
          effectiveRevision: { ...rev, preferencesRevision: prefRev },
          conflictReason: null,
        }),
      );
    }
    return Promise.resolve(
      encodeContractMessageObject({
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "MarkSeenAck",
        markedSiteIds: req.type === "MarkSeen" ? req.siteIds : [],
      }),
    );
  };

  const bgApi: SafariExtensionApi = {
    runtime: {
      id: "unpolar-ext-050-real",
      onInstalled: { addListener: () => undefined },
      onMessage: {
        addListener: (listener) => {
          bgMessageListeners.push(listener);
        },
      },
    },
    action: { setBadgeText: () => Promise.resolve() },
    i18n: loadLocaleI18n("en"),
    permissions: { contains: () => Promise.resolve(loopbackGranted) },
    tabs: {
      query: (filter) => {
        const f = filter as { active?: boolean } | undefined;
        if (f?.active) {
          return Promise.resolve([
            { id: activeTabInfo.id, url: activeTabInfo.url, windowId: 1, active: true },
          ]);
        }
        const entries = [...knownTabs.entries()].map(([id, url]) => ({
          id,
          url,
          windowId: 1,
          active: id === activeTabInfo.id,
        }));
        if (!knownTabs.has(activeTabInfo.id)) {
          entries.push({ id: activeTabInfo.id, url: activeTabInfo.url, windowId: 1, active: true });
        }
        return Promise.resolve(entries);
      },
      sendMessage: (tabId, message) => {
        for (const l of tabMessageListeners.get(tabId) ?? []) {
          void l(message, { id: "unpolar-ext-050-real" });
        }
        return Promise.resolve(undefined);
      },
      onActivated: {
        addListener: (fn) => {
          tabActivatedListeners.push(fn);
        },
      },
      onRemoved: {
        addListener: (fn) => {
          tabRemovedListeners.push(fn);
        },
      },
    },
    windows: {
      WINDOW_ID_NONE: -1,
      onFocusChanged: {
        addListener: (fn) => {
          focusChangedListeners.push(fn);
        },
      },
    },
  };

  initializeFixtureLifecycleBackground(
    bgApi,
    { invokeNative },
    BUNDLED_SITE_CATALOG,
    opts?.defaultTimeoutMs,
    (site, api, pageUrl) =>
      siteAccessGranted.get(site.siteId) === false
        ? Promise.resolve("notGranted")
        : resolveFixtureSafariAccess(site, api, pageUrl),
  );

  const sendToBg = (msg: unknown, sender: ExtensionMessageSender): Promise<unknown> => {
    for (const l of bgMessageListeners) {
      const out = l(msg, sender);
      if (out !== undefined) return Promise.resolve(out);
    }
    return Promise.resolve(undefined);
  };

  return {
    nativeRequests,
    setLoopbackGranted(granted: boolean) {
      loopbackGranted = granted;
    },
    setSiteAccess(siteId: string, granted: boolean) {
      siteAccessGranted.set(siteId, granted);
    },
    setNativeHang(hang: boolean) {
      nativeHang = hang;
    },
    activateTab(tabId: number, tabUrl: string, windowId = 1) {
      knownTabs.set(tabId, tabUrl);
      activeTabInfo.id = tabId;
      activeTabInfo.url = tabUrl;
      for (const fn of tabActivatedListeners) fn({ tabId, windowId });
    },
    removeTab(tabId: number) {
      knownTabs.delete(tabId);
      tabMessageListeners.delete(tabId);
      for (const fn of tabRemovedListeners) fn(tabId);
    },
    focusWindow(windowId: number) {
      for (const fn of focusChangedListeners) fn(windowId);
    },
    makeTabApi(tabId: number, pageUrl: string): SafariExtensionApi {
      knownTabs.set(tabId, pageUrl);
      const sender: ExtensionMessageSender = {
        id: "unpolar-ext-050-real",
        url: pageUrl,
        origin: new URL(pageUrl).origin,
        tab: { id: tabId, url: pageUrl, windowId: 1 },
      };
      const set = tabMessageListeners.get(tabId) ?? new Set<RuntimeMessageListener>();
      tabMessageListeners.set(tabId, set);
      return {
        runtime: {
          sendMessage: (msg) => sendToBg(msg, sender),
          onMessage: {
            addListener: (l) => {
              set.add(l);
            },
            removeListener: (l) => {
              set.delete(l);
            },
          },
        },
      };
    },
    async openPopup(tabId: number, tabUrl: string) {
      activeTabInfo.id = tabId;
      activeTabInfo.url = tabUrl;
      const doc = new TestDocument();
      const ctrl = await initializeExtensionPopup(doc as unknown as Document, bgApi, {
        tabId,
        tabUrl,
        sendMessage: (req) =>
          sendToBg(req, { id: "unpolar-ext-050-real" }) as Promise<PopupResponse>,
      });
      return { doc, state: ctrl.getCurrentState(), ctrl };
    },
  };
}
