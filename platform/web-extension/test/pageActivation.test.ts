/**
 * Behavioral tests for inert page activation, qualified refresh, fail-open teardown,
 * background-restart independence, zero-filter inertness, and bounded messaging
 * (@task-042, @REQ-SITE-CHOICE, @REQ-EFFICIENCY, B1-B3, B6, B7, A1-A3,
 * @entry-platform-web-extension-20261229-01).
 */

import { describe, expect, it } from "vitest";
import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type EffectiveStateRevision,
  type NativeRequestMessage,
  type NativeResponseMessage,
  type SiteCatalog,
  type SiteStatus,
  decodeNativeRequestObject,
  encodeContractMessageObject,
  formatContractSchemaVersion,
} from "@unpolar/shared-contracts";

import type {
  ExtensionMessageSender,
  RuntimeMessageListener,
  SafariExtensionApi,
} from "../src/browserApi.js";
import { createSafariNativeTransport } from "../src/background/batching/nativeTransport.js";
import {
  type BackgroundBridgeAdapter,
  createBackgroundBridgeAdapter,
} from "../src/background/bridgeAdapter.js";
import { initializeFixtureLifecycleBackground } from "../src/background/fixtureLifecycleBackground.js";
import { createPopupBackgroundController } from "../src/background/popupController.js";
import {
  type ActivePageContext,
  type PageActivationController,
  type PageLifecycleDocument,
  type PageLifecycleWindow,
  type PageWorkHost,
  createPageActivationController,
} from "../src/content/pageActivation.js";
import {
  ACTIVATION_MARKER_ID,
  runFixtureBridgeProbeIfApplicable,
} from "../src/content/fixtureBridgeProbe.js";

const SCHEMA_VERSION = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);
const FIXTURE_ORIGIN = "http://127.0.0.1:41973";
const FIXTURE_SITE_ID = "fixture-loopback";
const DEFAULT_WAIT = {
  timeoutMs: 5000,
  windowItems: 10,
  lookaheadItems: 5,
  cacheEntries: 2000,
} as const;

const FIXTURE_CATALOG: SiteCatalog = {
  schema: 1,
  sites: [
    {
      siteId: FIXTURE_SITE_ID,
      name: "Fixture Loopback",
      matches: [
        {
          pattern: "https://fixture.example/*",
          registrableDomain: "fixture.example",
          canonicalDomain: "fixture.example",
        },
      ],
      reads: ["Posts"],
    },
  ],
};

function makeRevision(preferencesRevision: number): EffectiveStateRevision {
  return {
    preferencesRevision,
    consentRevision: 1,
    filterRevision: 1,
    decisionSettingsRevision: 1,
    modelGeneration: 1,
  };
}

interface SyntheticNativeState {
  status: SiteStatus;
  activeQuestions: number;
  globalFilteringEnabled: boolean;
  revision: EffectiveStateRevision;
}

class SyntheticNativeAuthority {
  readonly requests: NativeRequestMessage[] = [];
  state: SyntheticNativeState;

  constructor(initial: Partial<SyntheticNativeState> = {}) {
    this.state = {
      status: initial.status ?? { kind: "on" },
      activeQuestions: initial.activeQuestions ?? 2,
      globalFilteringEnabled: initial.globalFilteringEnabled ?? true,
      revision: initial.revision ?? makeRevision(1),
    };
  }

  get getSiteStatusCount(): number {
    return this.requests.filter((r) => r.type === "GetSiteStatus").length;
  }

  readonly invokeNative = (_applicationId: string, rawMessage: unknown): Promise<unknown> => {
    const decoded = decodeNativeRequestObject(rawMessage);
    if (!decoded.ok) {
      return Promise.reject(new Error(`Invalid native request: ${decoded.error.code}`));
    }
    const req = decoded.value;
    this.requests.push(req);

    if (req.type === "GetSiteStatus") {
      const response: NativeResponseMessage = {
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "GetSiteStatusResponse",
        consentStatus:
          this.state.status.kind === "paused" && this.state.status.reason === "agreementMissing"
            ? "missing"
            : "current",
        globalFilteringEnabled: this.state.globalFilteringEnabled,
        modelReadiness: { kind: "ready" },
        effectiveRevision: this.state.revision,
        waitSettings: DEFAULT_WAIT,
        sites: [
          {
            siteId: FIXTURE_SITE_ID,
            status: this.state.status,
            activeQuestions: this.state.activeQuestions,
            isNew: false,
          },
        ],
      };
      return Promise.resolve(encodeContractMessageObject(response));
    }

    if (req.type === "SetSiteFiltering") {
      this.state = {
        ...this.state,
        status: req.enabled ? { kind: "on" } : { kind: "off" },
        revision: makeRevision(this.state.revision.preferencesRevision + 1),
      };
      const response: NativeResponseMessage = {
        schemaVersion: SCHEMA_VERSION,
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "SetFilteringResponse",
        committed: true,
        conflictReason: null,
        effectiveRevision: this.state.revision,
      };
      return Promise.resolve(encodeContractMessageObject(response));
    }

    return Promise.reject(new Error(`Unexpected native request type: ${req.type}`));
  };
}

interface SyntheticExtensionEnv {
  readonly api: SafariExtensionApi;
  readonly bridge: BackgroundBridgeAdapter;
  readonly tabMessageListeners: Map<number, Set<RuntimeMessageListener>>;
  readonly sentPageMessages: unknown[];
  replaceBackground(): BackgroundBridgeAdapter;
}

function createSyntheticExtensionEnv(native: SyntheticNativeAuthority): SyntheticExtensionEnv {
  const tabMessageListeners = new Map<number, Set<RuntimeMessageListener>>();
  const sentPageMessages: unknown[] = [];
  let bgCounter = 0;

  const api: SafariExtensionApi = {
    runtime: {
      id: "unpolar-ext-test",
    },
    tabs: {
      sendMessage: (tabId: number, message: unknown): Promise<unknown> => {
        sentPageMessages.push(message);
        const listeners = tabMessageListeners.get(tabId);
        if (listeners !== undefined) {
          for (const listener of listeners) {
            void listener(message, { id: "unpolar-ext-test" });
          }
        }
        return Promise.resolve(undefined);
      },
      onActivated: { addListener: () => undefined },
      onRemoved: { addListener: () => undefined },
    },
    windows: {
      onFocusChanged: { addListener: () => undefined },
    },
  };

  const makeBridge = (): BackgroundBridgeAdapter => {
    bgCounter += 1;
    return createBackgroundBridgeAdapter({
      transport: createSafariNativeTransport(api, { invokeNative: native.invokeNative }),
      instanceId: `bg-test-${String(bgCounter)}`,
      expectedExtensionId: "unpolar-ext-test",
      api,
    });
  };

  let activeBridge = makeBridge();

  return {
    api,
    get bridge() {
      return activeBridge;
    },
    tabMessageListeners,
    sentPageMessages,
    replaceBackground(): BackgroundBridgeAdapter {
      activeBridge.shutdownForRestart();
      activeBridge = makeBridge();
      return activeBridge;
    },
  };
}

interface SyntheticPageHarness {
  readonly controller: PageActivationController;
  readonly doc: PageLifecycleDocument & {
    visibilityState: string;
    readonly registeredEvents: string[];
    dispatch(type: string): void;
  };
  readonly win: PageLifecycleWindow & {
    readonly registeredEvents: string[];
    dispatch(type: string, event?: { readonly persisted?: boolean }): void;
  };
  readonly metrics: {
    domReads: number;
    postTeardownDomReads: number;
    observersCreated: number;
    activeObservers: number;
    controlsMounted: number;
    transientEntries: number;
    classificationRequests: number;
    runtimeHandshakesSent: number;
    processFeedItems(count: number): number;
  };
}

function createSyntheticPageHarness(
  env: SyntheticExtensionEnv,
  tabId: number,
  pageSessionId: string,
): SyntheticPageHarness {
  const docListeners = new Map<string, Set<() => void>>();
  const winListeners = new Map<string, Set<(e?: { readonly persisted?: boolean }) => void>>();
  const docRegisteredEvents: string[] = [];
  const winRegisteredEvents: string[] = [];
  const runtimeListeners = new Set<RuntimeMessageListener>();
  env.tabMessageListeners.set(tabId, runtimeListeners);

  let tornDownOnce = false;
  let activeSessionContext: ActivePageContext | null = null;
  let domReads = 0;
  let postTeardownDomReads = 0;
  let observersCreated = 0;
  let activeObservers = 0;
  let controlsMounted = 0;
  let transientEntries = 0;
  let classificationRequests = 0;
  let runtimeHandshakesSent = 0;

  const doc = {
    visibilityState: "visible",
    registeredEvents: docRegisteredEvents,
    addEventListener(type: string, listener: () => void): void {
      docRegisteredEvents.push(type);
      const set = docListeners.get(type) ?? new Set();
      set.add(listener);
      docListeners.set(type, set);
    },
    removeEventListener(type: string, listener: () => void): void {
      docListeners.get(type)?.delete(listener);
    },
    dispatch(type: string): void {
      for (const listener of docListeners.get(type) ?? []) {
        listener();
      }
    },
  };

  const win = {
    registeredEvents: winRegisteredEvents,
    addEventListener(
      type: string,
      listener: (event?: { readonly persisted?: boolean }) => void,
    ): void {
      winRegisteredEvents.push(type);
      const set = winListeners.get(type) ?? new Set();
      set.add(listener);
      winListeners.set(type, set);
    },
    removeEventListener(
      type: string,
      listener: (event?: { readonly persisted?: boolean }) => void,
    ): void {
      winListeners.get(type)?.delete(listener);
    },
    dispatch(type: string, event?: { readonly persisted?: boolean }): void {
      for (const listener of winListeners.get(type) ?? []) {
        listener(event);
      }
    },
  };

  const sender: ExtensionMessageSender = {
    id: "unpolar-ext-test",
    url: `${FIXTURE_ORIGIN}/feed`,
    origin: FIXTURE_ORIGIN,
    tab: { id: tabId, url: `${FIXTURE_ORIGIN}/feed` },
  };

  const pageApi: SafariExtensionApi = {
    runtime: {
      sendMessage: (message: unknown): Promise<unknown> => {
        runtimeHandshakesSent += 1;
        return env.bridge.handleContentMessage(message, sender);
      },
      onMessage: {
        addListener: (listener) => {
          runtimeListeners.add(listener);
        },
        removeListener: (listener) => {
          runtimeListeners.delete(listener);
        },
      },
    },
  };

  const host: PageWorkHost = {
    startObservation: (context) => {
      activeSessionContext = context;
      observersCreated += 1;
      activeObservers += 1;
      domReads += 1;
      if (tornDownOnce) {
        postTeardownDomReads += 1;
      }
      controlsMounted += 1;
      transientEntries += 4;
      return {
        stopAndTeardown: () => {
          activeSessionContext = null;
          activeObservers = 0;
          controlsMounted = 0;
          transientEntries = 0;
          tornDownOnce = true;
        },
      };
    },
  };

  const controller = createPageActivationController({
    siteId: FIXTURE_SITE_ID,
    origin: FIXTURE_ORIGIN,
    pageSessionId,
    host,
    api: pageApi,
    doc,
    win,
  });

  return {
    controller,
    doc,
    win,
    metrics: {
      get domReads() {
        return domReads;
      },
      get postTeardownDomReads() {
        return postTeardownDomReads;
      },
      get observersCreated() {
        return observersCreated;
      },
      get activeObservers() {
        return activeObservers;
      },
      get controlsMounted() {
        return controlsMounted;
      },
      get transientEntries() {
        return transientEntries;
      },
      get classificationRequests() {
        return classificationRequests;
      },
      get runtimeHandshakesSent() {
        return runtimeHandshakesSent;
      },
      processFeedItems(count: number): number {
        if (activeSessionContext === null || activeObservers === 0) return 0;
        transientEntries += count;
        classificationRequests += count;
        return count;
      },
    },
  };
}

describe("Task 042 inert page activation and state refresh (042-bdd)", () => {
  it("@task-042 @REQ-SITE-CHOICE B1: unauthorized pages perform only the GetPageState handshake with zero DOM reads, observers, or controls", async () => {
    const deniedStatuses: readonly SiteStatus[] = [
      { kind: "paused", reason: "agreementMissing" },
      { kind: "off" },
      { kind: "needsSafariAccess" },
      { kind: "paused", reason: "filteringOff" },
    ];

    for (const [idx, status] of deniedStatuses.entries()) {
      const native = new SyntheticNativeAuthority({ status, activeQuestions: 2 });
      const env = createSyntheticExtensionEnv(native);
      const page = createSyntheticPageHarness(env, 10 + idx, `sess-b1-${String(idx)}`);

      expect(page.controller.getState().mode).toBe("inert");
      expect(page.metrics.domReads).toBe(0);
      expect(page.metrics.observersCreated).toBe(0);
      expect(page.metrics.controlsMounted).toBe(0);

      const finalState = await page.controller.start();
      expect(finalState.mode).toBe("inert");
      expect(page.metrics.runtimeHandshakesSent).toBe(1);
      expect(native.getSiteStatusCount).toBe(1);
      expect(page.metrics.domReads).toBe(0);
      expect(page.metrics.observersCreated).toBe(0);
      expect(page.metrics.activeObservers).toBe(0);
      expect(page.metrics.controlsMounted).toBe(0);
      page.controller.dispose();
    }
  });

  it("@task-042 @REQ-SITE-CHOICE B2: live popup denial stops observation, drops transient state, and removes controls", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const popup = createPopupBackgroundController({
      transport: createSafariNativeTransport(env.api, { invokeNative: native.invokeNative }),
      instanceId: env.bridge.instanceId,
      expectedExtensionId: "unpolar-ext-test",
      api: env.api,
      catalog: FIXTURE_CATALOG,
      runner: env.bridge.runner,
      getTabPluginHealth: (tabId, siteId) => env.bridge.getTabPluginHealth(tabId, siteId),
      onSiteStatusResponse: (response) => env.bridge.applyAuthoritativeStatus(response),
    });
    const page = createSyntheticPageHarness(env, 21, "sess-b2-live");

    expect((await page.controller.start()).mode).toBe("active");
    expect(page.metrics.activeObservers).toBe(1);
    expect(page.metrics.controlsMounted).toBe(1);
    expect(page.metrics.transientEntries).toBeGreaterThan(0);

    const toggleRes = await popup.handlePopupMessage(
      {
        type: "PopupSetSiteFiltering",
        requestId: "popup-toggle-off-1",
        siteId: FIXTURE_SITE_ID,
        enabled: false,
        expectedRevision: 1,
      },
      { id: "unpolar-ext-test" },
    );
    expect(toggleRes.ok).toBe(true);
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    expect(page.metrics.transientEntries).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B2: stale older generation messages never reactivate a denied page", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 22, "sess-b2-stale");

    expect((await page.controller.start()).mode).toBe("active");
    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    expect((await page.controller.refresh("focus")).mode).toBe("inert");

    const staleAccepted = page.controller.handleRuntimeMessage({
      schemaVersion: SCHEMA_VERSION,
      requiredCapabilities: [],
      requestId: "req-stale-rev1",
      type: "SiteStateChanged",
      siteId: FIXTURE_SITE_ID,
      status: { kind: "on" },
      activeQuestions: 2,
      effectiveRevision: makeRevision(1),
      waitSettings: DEFAULT_WAIT,
      transition: "reClassify",
      reSubmitVisibleItems: true,
    });
    expect(staleAccepted).toBe(true);
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    expect(page.metrics.postTeardownDomReads).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B3: hidden-to-visible return checks revision once with concurrent focus coalescing and starts no post-denial work", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 31, "sess-b3-vis");

    expect((await page.controller.start()).mode).toBe("active");
    expect(native.getSiteStatusCount).toBe(1);

    page.doc.visibilityState = "hidden";
    page.doc.dispatch("visibilitychange");
    expect(native.getSiteStatusCount).toBe(1);

    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    page.doc.visibilityState = "visible";
    page.doc.dispatch("visibilitychange");
    page.win.dispatch("focus");
    await page.controller.refresh("visibilitychange");

    expect(native.getSiteStatusCount).toBe(2);
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    expect(page.metrics.postTeardownDomReads).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B3: bfcache pageshow refreshes authorization and pagehide immediately tears down active controls", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "off" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 32, "sess-b3-bfcache");

    expect((await page.controller.start()).mode).toBe("inert");
    native.state = { ...native.state, status: { kind: "on" }, revision: makeRevision(2) };
    page.win.dispatch("pageshow", { persisted: true });
    await page.controller.refresh("pageshow");
    expect(page.controller.getState().mode).toBe("active");
    expect(page.metrics.activeObservers).toBe(1);

    page.win.dispatch("pagehide");
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B6: background termination and replacement preserves identical authoritative refresh outcomes", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 41, "sess-b6-restart");

    expect((await page.controller.start()).mode).toBe("active");
    env.replaceBackground();
    const afterRestartSameState = await page.controller.refresh("focus");
    expect(afterRestartSameState.mode).toBe("active");
    expect(
      afterRestartSameState.mode === "active"
        ? afterRestartSameState.effectiveRevision.preferencesRevision
        : -1,
    ).toBe(1);

    env.replaceBackground();
    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    const afterRestartOff = await page.controller.refresh("focus");
    expect(afterRestartOff.mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE B7: authorized site with zero active filters stays inert after handshake with zero observers, classification requests, or controls", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 0,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 51, "sess-b7-zero-filters");

    expect((await page.controller.start()).mode).toBe("inert");
    expect(page.metrics.runtimeHandshakesSent).toBe(1);
    expect(page.metrics.domReads).toBe(0);
    expect(page.metrics.observersCreated).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    expect(page.metrics.processFeedItems(25)).toBe(0);
    expect(page.metrics.classificationRequests).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE @REQ-EFFICIENCY A1: synthetic feed processing and lifecycle bursts stay within bounded SITE-01/PERF-06 native messages with zero per-item status queries", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 3,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 61, "sess-a1-bounded");

    expect((await page.controller.start()).mode).toBe("active");
    const statusCountAfterLoad = native.getSiteStatusCount;
    expect(statusCountAfterLoad).toBe(1);

    expect(page.metrics.processFeedItems(60)).toBe(60);
    expect(native.getSiteStatusCount).toBe(statusCountAfterLoad);

    expect(await env.bridge.refreshTrackedTabs("focus", { windowId: -1 })).toBe(0);
    expect(await env.bridge.refreshTrackedTabs("tabActivated", { tabId: 999 })).toBe(0);
    expect(native.getSiteStatusCount).toBe(statusCountAfterLoad);

    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    await Promise.all([
      env.bridge.refreshTrackedTabs("focus", { windowId: 1 }),
      env.bridge.refreshTrackedTabs("tabActivated", { tabId: 61 }),
    ]);
    expect(native.getSiteStatusCount).toBe(statusCountAfterLoad + 1);
    expect(page.controller.getState().mode).toBe("inert");
    expect(page.metrics.activeObservers).toBe(0);
    expect(page.metrics.controlsMounted).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-EFFICIENCY A2 A3: content activation registers only qualified lifecycle listeners with zero scroll listeners and zero content DOM reads", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "off" },
      activeQuestions: 1,
      revision: makeRevision(1),
    });
    const env = createSyntheticExtensionEnv(native);
    const page = createSyntheticPageHarness(env, 65, "sess-a2-a3");

    expect((await page.controller.start()).mode).toBe("inert");
    expect(page.doc.registeredEvents).toEqual(["visibilitychange"]);
    expect(page.win.registeredEvents).toEqual(["focus", "pageshow", "pagehide"]);
    expect(page.doc.registeredEvents).not.toContain("scroll");
    expect(page.win.registeredEvents).not.toContain("scroll");
    expect(page.metrics.domReads).toBe(0);
    page.controller.dispose();
  });

  it("@task-042 @REQ-SITE-CHOICE Debug /page-activation-canary probe verifies B4 focus teardown and B5 cached-background new-tab inertness", async () => {
    const native = new SyntheticNativeAuthority({
      status: { kind: "on" },
      activeQuestions: 2,
      revision: makeRevision(1),
    });
    const tabListeners = new Map<number, Set<RuntimeMessageListener>>();
    const focusListeners = new Set<(windowId: number) => void>();
    const bgRuntimeListeners: RuntimeMessageListener[] = [];

    const bgApi: SafariExtensionApi = {
      runtime: {
        id: "unpolar-ext-test",
        onMessage: {
          addListener: (l) => {
            bgRuntimeListeners.push(l);
          },
        },
      },
      tabs: {
        sendMessage: (tabId, message) => {
          for (const listener of tabListeners.get(tabId) ?? []) {
            void listener(message, { id: "unpolar-ext-test" });
          }
          return Promise.resolve(undefined);
        },
        onActivated: { addListener: () => undefined },
        onRemoved: { addListener: () => undefined },
      },
      windows: {
        onFocusChanged: {
          addListener: (l) => {
            focusListeners.add(l);
          },
        },
      },
    };

    initializeFixtureLifecycleBackground(bgApi, { invokeNative: native.invokeNative });
    const bgDispatch = bgRuntimeListeners[0];
    expect(bgDispatch).toBeDefined();

    const makeProbePage = (tabId: number, query: string) => {
      const elements = new Map<
        string,
        {
          textContent?: string | null;
          setAttribute(name: string, value: string): void;
          appendChild(node: unknown): unknown;
          remove: () => void;
        }
      >();
      const listeners = new Set<RuntimeMessageListener>();
      tabListeners.set(tabId, listeners);
      const docListeners = new Map<string, Set<() => void>>();
      const doc = {
        visibilityState: "visible",
        body: {
          setAttribute: () => undefined,
          appendChild: () => undefined,
        },
        documentElement: null,
        getElementById: (id: string) => elements.get(id) ?? null,
        querySelectorAll: () => ({ length: 2 }),
        createElement: () => {
          let currentId = "";
          const el = {
            textContent: "" as string | null,
            setAttribute: (name: string, value: string) => {
              if (name === "id") {
                currentId = value;
                elements.set(value, el);
              }
            },
            appendChild: (node: unknown) => {
              el.textContent = String(node);
            },
            remove: () => {
              if (currentId) elements.delete(currentId);
            },
          };
          return el;
        },
        createTextNode: (data: string) => data,
        addEventListener: (type: string, fn: () => void) => {
          const set = docListeners.get(type) ?? new Set();
          set.add(fn);
          docListeners.set(type, set);
        },
      };
      const sender: ExtensionMessageSender = {
        id: "unpolar-ext-test",
        url: `${FIXTURE_ORIGIN}/page-activation-canary${query}`,
        origin: FIXTURE_ORIGIN,
        tab: { id: tabId, url: `${FIXTURE_ORIGIN}/page-activation-canary${query}` },
      };
      const pageApi: SafariExtensionApi = {
        runtime: {
          sendMessage: (msg) => Promise.resolve(bgDispatch?.(msg, sender)),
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
      return {
        elements,
        start: () =>
          runFixtureBridgeProbeIfApplicable(
            {
              protocol: "http:",
              hostname: "127.0.0.1",
              port: "41973",
              pathname: "/page-activation-canary",
              origin: FIXTURE_ORIGIN,
              search: query,
            },
            doc,
            pageApi,
          ),
      };
    };

    const tab1 = makeProbePage(71, "?scenario=b4&run=u1");
    const t1Initial = await tab1.start();
    expect(t1Initial).toMatch(/^unpolar-042-state:active:rev=1:reads=1:obs=1:ctrl=1:post=0:bg=bg-/);
    const bg1 = /bg=([^:]+)$/.exec(t1Initial ?? "")?.[1];
    expect(bg1).toBeTruthy();

    native.state = { ...native.state, status: { kind: "off" }, revision: makeRevision(2) };
    for (const listener of focusListeners) {
      listener(1);
    }
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(tab1.elements.get(ACTIVATION_MARKER_ID)?.textContent).toBe(
      `unpolar-042-state:inert:rev=2:reads=1:obs=0:ctrl=0:post=0:bg=${bg1 ?? ""}`,
    );
    expect(tab1.elements.get("u042-ctrl")).toBeUndefined();

    const tab2 = makeProbePage(72, "?scenario=b5&run=u1");
    const t2Initial = await tab2.start();
    expect(t2Initial).toBe(
      `unpolar-042-state:inert:rev=2:reads=0:obs=0:ctrl=0:post=0:bg=${bg1 ?? ""}`,
    );
  });
});
