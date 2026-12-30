/**
 * Synthetic external-boundary test harness for Task 042 page activation and refresh tests.
 * Replaces only external boundaries (native messaging, browser runtime/tabs/windows events,
 * and synthetic lifecycle document/window surfaces) while driving real extension adapters.
 */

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
} from "../../src/browserApi.js";
import { createSafariNativeTransport } from "../../src/background/batching/nativeTransport.js";
import {
  type BackgroundBridgeAdapter,
  createBackgroundBridgeAdapter,
} from "../../src/background/bridgeAdapter.js";
import {
  type ActivePageContext,
  type PageActivationController,
  type PageLifecycleDocument,
  type PageLifecycleWindow,
  type PageWorkHost,
  createPageActivationController,
} from "../../src/content/pageActivation.js";

export const SCHEMA_VERSION = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);
export const FIXTURE_ORIGIN = "http://127.0.0.1:41973";
export const FIXTURE_SITE_ID = "fixture-loopback";
export const DEFAULT_WAIT = {
  timeoutMs: 5000,
  lateDecisionAction: "keepVisibleCacheOnly",
  windowItems: 10,
  lookaheadItems: 5,
  maxVisibleItems: 16,
  classificationCapPerMinute: 60,
  cacheEntries: 2000,
} as const;

export const FIXTURE_CATALOG: SiteCatalog = {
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

export function makeRevision(preferencesRevision: number): EffectiveStateRevision {
  return {
    preferencesRevision,
    consentRevision: 1,
    filterRevision: 1,
    decisionSettingsRevision: 1,
    modelGeneration: 1,
    importedSiteRevision: 0,
  };
}

export interface SyntheticNativeState {
  status: SiteStatus;
  activeQuestions: number;
  globalFilteringEnabled: boolean;
  revision: EffectiveStateRevision;
}

export class SyntheticNativeAuthority {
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
        importedSites: [],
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

export interface SyntheticExtensionEnv {
  readonly api: SafariExtensionApi;
  readonly bridge: BackgroundBridgeAdapter;
  readonly tabMessageListeners: Map<number, Set<RuntimeMessageListener>>;
  readonly sentPageMessages: unknown[];
  replaceBackground(): BackgroundBridgeAdapter;
}

export function createSyntheticExtensionEnv(
  native: SyntheticNativeAuthority,
): SyntheticExtensionEnv {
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

export interface SyntheticPageHarness {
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

export function createSyntheticPageHarness(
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
