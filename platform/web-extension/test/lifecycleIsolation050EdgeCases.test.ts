/**
 * Focused edge-case & real 020a fixture background lifecycle tests for Task 050
 * (@task-050, @REQ-SITE-CHOICE, B1, B4, B5, A1, @entry-platform-web-extension-20270101-02).
 */

import type { ItemBatchRequestMessage } from "@unpolar/content-filtering/Composition";
import * as instagramSiteModule from "@unpolar/sites/plugins/instagram";
import * as xSiteModule from "@unpolar/sites/plugins/x";
import { describe, expect, it } from "vitest";

import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { BUNDLED_SITE_CATALOG } from "../src/background/bundledCatalog.js";
import type { RuntimeMessageListener, SafariExtensionApi } from "../src/browserApi.js";
import { bootstrapFixtureSiteContentScript } from "../src/content/fixtureSiteEntry.js";
import { bootstrapBundledSiteContentScript } from "../src/content/siteEntry.js";
import { buildBrokenXDom } from "./fixtures/bundledSitesDomHarness.js";
import {
  createMutableSiteDom,
  createPairedExtensionHarness,
  createRealFixtureBackgroundHarness,
} from "./fixtures/lifecycleIsolation050Harness.js";

const REV_1 = {
  preferencesRevision: 0,
  consentRevision: 1,
  filterRevision: 1,
  decisionSettingsRevision: 1,
  modelGeneration: 1,
  importedSiteRevision: 0,
} as const;

const DEFAULT_WAIT = {
  timeoutMs: 5000,
  lateDecisionAction: "keepVisibleCacheOnly",
  windowItems: 10,
  lookaheadItems: 3,
  maxVisibleItems: 16,
  classificationCapPerMinute: 60,
  cacheEntries: 2000,
} as const;

describe("Task 050 lifecycle edge cases & real 020a fixture background wiring", () => {
  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B1 B5: SPA navigation recovers from a real Degraded denial onto a healthy route", async () => {
    const harness = createPairedExtensionHarness();
    let liveHref = "https://x.com/home";
    let routeBroken = true;
    const dom = createMutableSiteDom("x", [
      { sourceId: "401", text: "Healthy X post on replacement route", top: 20 },
    ]);
    const batches: ItemBatchRequestMessage[] = [];
    const basePlugin = xSiteModule.createXPlugin();
    const togglePlugin = {
      ...basePlugin,
      discoverItems: (root: ParentNode, doc: Document) =>
        routeBroken
          ? { kind: "Degraded" as const, reason: "broken_initial_route" }
          : basePlugin.discoverItems(root, doc),
    };
    const runtime = bootstrapBundledSiteContentScript(
      { createXPlugin: () => togglePlugin },
      {
        api: harness.makePageApi(101, liveHref),
        document: dom.document,
        window: dom.window,
        getUrl: () => new URL(liveHref),
        observerFactories: dom.observerFactories,
        sendItemBatch: (b) => {
          batches.push(b);
        },
        autoStart: false,
      },
    );
    expect((await runtime?.controller.start())?.mode).toBe("active");
    // Popup applies tab-scoped Degraded denial -> tears down observation on broken route.
    const { state: degradedPop } = await harness.openPopup(101, liveHref);
    expect(degradedPop?.sites.find((s) => s.siteId === "x")?.status).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });
    expect(runtime?.controller.getState().mode).toBe("inert");
    expect(dom.metrics.activeObservers).toBe(0);

    // Staying on the same broken route keeps Degraded on focus refresh.
    expect((await runtime?.controller.refresh())?.mode).toBe("inert");

    // Real browser popstate SPA navigation to a healthy route automatically triggers recovery (no direct refresh call).
    routeBroken = false;
    liveHref = "https://x.com/synthetic/status/401";
    dom.window.dispatch("popstate");
    await new Promise((r) => setTimeout(r, 20));
    expect(runtime?.controller.getState().mode).toBe("active");
    dom.triggerVisible();
    expect(batches).toHaveLength(1);
    const { state: recoveredPop } = await harness.openPopup(101, liveHref);
    expect(recoveredPop?.sites.find((s) => s.siteId === "x")?.status).toEqual({ kind: "on" });
    runtime?.controller.dispose();

    // Delayed Degraded reply binds to the route it queried, not the newer healthy route navigated to mid-flight.
    const hDelay = createPairedExtensionHarness();
    let delayHref = "https://x.com/home";
    let delayBroken = true;
    const delayDom = createMutableSiteDom("x", [
      { sourceId: "402", text: "Healthy route after delayed Degraded reply", top: 20 },
    ]);
    const delayBaseApi = hDelay.makePageApi(108, delayHref);
    let delayHs = 0;
    let releaseDegradedReply: (() => void) | undefined;
    const delayApi: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg) => {
          if ((msg as { readonly type?: string } | null)?.type === "GetPageState") {
            delayHs += 1;
            if (delayHs === 2) {
              return new Promise((resolve) => {
                releaseDegradedReply = () => {
                  void (
                    delayBaseApi.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined)
                  ).then(resolve);
                };
              });
            }
          }
          return delayBaseApi.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined);
        },
        ...(delayBaseApi.runtime?.onMessage !== undefined
          ? { onMessage: delayBaseApi.runtime.onMessage }
          : {}),
      },
    };
    const delayBasePlugin = xSiteModule.createXPlugin();
    const delayRt = bootstrapBundledSiteContentScript(
      {
        createXPlugin: () => ({
          ...delayBasePlugin,
          discoverItems: (r: ParentNode, d: Document) =>
            delayBroken
              ? { kind: "Degraded" as const, reason: "broken" }
              : delayBasePlugin.discoverItems(r, d),
        }),
      },
      {
        api: delayApi,
        document: delayDom.document,
        window: delayDom.window,
        getUrl: () => new URL(delayHref),
        observerFactories: delayDom.observerFactories,
        autoStart: false,
      },
    );
    expect((await delayRt?.controller.start())?.mode).toBe("active");
    await hDelay.openPopup(108, delayHref);
    // Start refresh while still on broken /home, then move to healthy /status/402 BEFORE reply lands.
    const pendingDegraded = delayRt?.controller.refresh();
    delayBroken = false;
    delayHref = "https://x.com/synthetic/status/402";
    // Browser popstate during pending Degraded handshake cancels the old-URL request and recovers automatically!
    delayDom.window.dispatch("popstate");
    releaseDegradedReply?.();
    await pendingDegraded;
    await new Promise((r) => setTimeout(r, 20));
    expect(delayRt?.controller.getState().mode).toBe("active");
    // Route A degraded -> navigate to B (handshake hangs) -> navigate to C before B replies:
    // route recovery stays armed so C supersedes B and recovers to active automatically!
    let delayBroken3 = false;
    let route3Href = "https://x.com/home";
    const h3 = createPairedExtensionHarness();
    const dom3 = createMutableSiteDom("x", [
      { sourceId: "403", text: "Route C healthy post", top: 20 },
    ]);
    const baseApi3 = h3.makePageApi(110, route3Href);
    let hs3 = 0;
    let releaseRouteB: (() => void) | undefined;
    const api3: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg) => {
          if ((msg as { readonly type?: string } | null)?.type === "GetPageState") {
            hs3 += 1;
            if (hs3 === 2) {
              return new Promise((resolve) => {
                releaseRouteB = () => {
                  resolve(undefined);
                };
              });
            }
          }
          return baseApi3.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined);
        },
        ...(baseApi3.runtime?.onMessage !== undefined
          ? { onMessage: baseApi3.runtime.onMessage }
          : {}),
      },
    };
    const baseP3 = xSiteModule.createXPlugin();
    delayBroken3 = true;
    const rt3 = bootstrapBundledSiteContentScript(
      {
        createXPlugin: () => ({
          ...baseP3,
          discoverItems: (r: ParentNode, d: Document) =>
            delayBroken3
              ? { kind: "Degraded" as const, reason: "broken" }
              : baseP3.discoverItems(r, d),
        }),
      },
      {
        api: api3,
        document: dom3.document,
        window: dom3.window,
        getUrl: () => new URL(route3Href),
        observerFactories: dom3.observerFactories,
        autoStart: false,
      },
    );
    expect((await rt3?.controller.start())?.mode).toBe("active");
    await h3.openPopup(110, route3Href);
    expect(rt3?.controller.getState().mode).toBe("inert");
    // Move A -> B (handshake B hangs), then move B -> C before B settles.
    delayBroken3 = false;
    route3Href = "https://x.com/synthetic/status/402";
    dom3.window.dispatch("popstate");
    route3Href = "https://x.com/synthetic/status/403";
    dom3.window.dispatch("popstate");
    releaseRouteB?.();
    await new Promise((r) => setTimeout(r, 20));
    expect(rt3?.controller.getState().mode).toBe("active");
    rt3?.controller.dispose();
    delayRt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B1 B2: blur during pending start and SPA navigation during pending focus refresh never dispatch under stale tokens", async () => {
    // 1. Blur while initial GetPageState is pending keeps visible tab paused until focus returns.
    const harness = createPairedExtensionHarness();
    const dom1 = createMutableSiteDom("x", [
      { sourceId: "405", text: "Post in tab blurred before start finishes", top: 20 },
    ]);
    const batches1: ItemBatchRequestMessage[] = [];
    const baseApi1 = harness.makePageApi(106, "https://x.com/home");
    let releaseStart: (() => void) | undefined;
    const delayedStartApi: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg) => {
          if ((msg as { readonly type?: string } | null)?.type === "GetPageState") {
            return new Promise((resolve) => {
              releaseStart = () => {
                void (baseApi1.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined)).then(
                  resolve,
                );
              };
            });
          }
          return baseApi1.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined);
        },
        ...(baseApi1.runtime?.onMessage !== undefined
          ? { onMessage: baseApi1.runtime.onMessage }
          : {}),
      },
    };
    const rt1 = bootstrapBundledSiteContentScript(xSiteModule, {
      api: delayedStartApi,
      document: dom1.document,
      window: dom1.window,
      url: new URL("https://x.com/home"),
      observerFactories: dom1.observerFactories,
      sendItemBatch: (b) => {
        batches1.push(b);
      },
      autoStart: false,
    });
    const startP = rt1?.controller.start();
    // Window blurs BEFORE GetPageState replies -> pre-blur handshake is invalidated and refocus issues a fresh one.
    dom1.docEvents.setFocused(false);
    dom1.window.dispatch("blur");
    dom1.docEvents.setFocused(true);
    dom1.window.dispatch("focus");
    // Releasing the superseded pre-blur reply MUST NOT satisfy the post-focus handshake.
    releaseStart?.();
    await startP;
    await new Promise((r) => setTimeout(r, 15));
    expect(rt1?.controller.getState().mode).toBe("active");
    dom1.triggerVisible();
    expect(batches1).toHaveLength(1);
    rt1?.controller.dispose();

    // 2. Consent withdrawn while blurred + SPA route change during pending focus refresh emits 0 stale batches.
    const h2 = createPairedExtensionHarness();
    let liveHref = "https://x.com/home";
    const dom2 = createMutableSiteDom("x", [
      { sourceId: "406", text: "Route A post before consent withdrawal", top: 20 },
    ]);
    const batches2: ItemBatchRequestMessage[] = [];
    const baseApi2 = h2.makePageApi(107, liveHref);
    let getPageStateCalls = 0;
    let releaseFocusRefresh: (() => void) | undefined;
    const delayedRefreshApi: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg) => {
          if ((msg as { readonly type?: string } | null)?.type === "GetPageState") {
            getPageStateCalls += 1;
            if (getPageStateCalls === 2) {
              return new Promise((resolve) => {
                releaseFocusRefresh = () => {
                  void (baseApi2.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined)).then(
                    resolve,
                  );
                };
              });
            }
          }
          return baseApi2.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined);
        },
        ...(baseApi2.runtime?.onMessage !== undefined
          ? { onMessage: baseApi2.runtime.onMessage }
          : {}),
      },
    };
    const rt2 = bootstrapBundledSiteContentScript(xSiteModule, {
      api: delayedRefreshApi,
      document: dom2.document,
      window: dom2.window,
      getUrl: () => new URL(liveHref),
      observerFactories: dom2.observerFactories,
      sendItemBatch: (b) => {
        batches2.push(b);
      },
      autoStart: false,
    });
    expect((await rt2?.controller.start())?.mode).toBe("active");
    dom2.triggerVisible();
    expect(batches2).toHaveLength(1);

    dom2.docEvents.setFocused(false);
    dom2.window.dispatch("blur");
    h2.withdrawConsent();
    dom2.docEvents.setFocused(true);
    dom2.window.dispatch("focus");
    // Even a tokenless SiteStateChanged(on) broadcast arriving before focus refresh resolves
    // MUST NOT restore foreground dispatch authorization under the old token!
    rt2?.controller.handleRuntimeMessage({
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId: "req-tokenless-on-during-focus",
      type: "SiteStateChanged",
      siteId: "x",
      status: { kind: "on" },
      activeQuestions: 1,
      effectiveRevision: REV_1,
      waitSettings: DEFAULT_WAIT,
      transition: "reClassify",
      reSubmitVisibleItems: true,
    });
    // SPA route change while focus refresh is still pending must stay paused (zero stale-token batch).
    liveHref = "https://x.com/synthetic/status/406";
    dom2.triggerMutation();
    dom2.triggerVisible();
    expect(batches2).toHaveLength(1);

    releaseFocusRefresh?.();
    await new Promise((r) => setTimeout(r, 15));
    expect(rt2?.controller.getState().mode).toBe("inert");
    expect(batches2).toHaveLength(1);
    rt2?.controller.dispose();

    // 3. Visibility returns while unfocused (starts unfocused handshake) -> consent withdrawn -> focus returns:
    // unfocused handshake is invalidated on focus so its stale On reply NEVER authorizes dispatch!
    const hVis = createPairedExtensionHarness();
    const visDom = createMutableSiteDom(
      "x",
      [{ sourceId: "407", text: "Visibility before focus post", top: 20 }],
      "hidden",
      false,
    );
    const visBatches: ItemBatchRequestMessage[] = [];
    const visBaseApi = hVis.makePageApi(111, "https://x.com/home");
    let visHs = 0;
    let releaseUnfocusedVis: (() => void) | undefined;
    const visApi: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg) => {
          if ((msg as { readonly type?: string } | null)?.type === "GetPageState") {
            visHs += 1;
            if (visHs === 2) {
              const snapshotPromise =
                visBaseApi.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined);
              return new Promise((resolve) => {
                releaseUnfocusedVis = () => {
                  void snapshotPromise.then(resolve);
                };
              });
            }
          }
          return visBaseApi.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined);
        },
        ...(visBaseApi.runtime?.onMessage !== undefined
          ? { onMessage: visBaseApi.runtime.onMessage }
          : {}),
      },
    };
    const visRt = bootstrapBundledSiteContentScript(xSiteModule, {
      api: visApi,
      document: visDom.document,
      window: visDom.window,
      url: new URL("https://x.com/home"),
      observerFactories: visDom.observerFactories,
      sendItemBatch: (b) => {
        visBatches.push(b);
      },
      autoStart: false,
    });
    expect((await visRt?.controller.start())?.mode).toBe("active");
    visDom.triggerVisible();
    expect(visBatches).toHaveLength(0);
    // Visibility returns while still unfocused -> starts handshake #2 (captures pre-withdrawal On).
    visDom.docEvents.setVisibility("visible");
    // Consent withdrawn BEFORE window gains focus; focus invalidates #2 and issues #3 (denial).
    hVis.withdrawConsent();
    visDom.docEvents.setFocused(true);
    visDom.window.dispatch("focus");
    releaseUnfocusedVis?.();
    await new Promise((r) => setTimeout(r, 20));
    expect(visRt?.controller.getState().mode).toBe("inert");
    expect(visBatches).toHaveLength(0);
    visRt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B1: synchronous fail-open teardown during startup health report or foreground flush never publishes active or leaks listeners", async () => {
    const harness = createPairedExtensionHarness();
    const dom = createMutableSiteDom("x", [
      { sourceId: "411", text: "Startup sync throw", top: 20 },
    ]);
    const baseApi = harness.makePageApi(102, "https://x.com/home");
    const syncThrowHealthApi: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg) => {
          if ((msg as { readonly type?: string } | null)?.type === "ReportPluginHealth") {
            throw new Error("Extension context invalidated.");
          }
          return baseApi.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined);
        },
        ...(baseApi.runtime?.onMessage !== undefined
          ? { onMessage: baseApi.runtime.onMessage }
          : {}),
      },
    };
    const rt = bootstrapBundledSiteContentScript(xSiteModule, {
      api: syncThrowHealthApi,
      document: dom.document,
      window: dom.window,
      url: new URL("https://x.com/home"),
      observerFactories: dom.observerFactories,
      autoStart: false,
    });
    const state = await rt?.controller.start();
    expect(state?.mode).toBe("inert");
    expect(rt?.controller.getState().mode).toBe("inert");
    expect(dom.metrics.activeObservers).toBe(0);
    expect(dom.window.listenerCount("popstate")).toBe(0);
    expect(dom.window.listenerCount("blur")).toBe(0);
    rt?.controller.dispose();

    // Foreground flush synchronous throw also leaves controller inert.
    const flushDom = createMutableSiteDom(
      "x",
      [{ sourceId: "412", text: "Queued post while hidden", top: 20 }],
      "hidden",
    );
    let throwOnBatch = false;
    const rt2 = bootstrapBundledSiteContentScript(xSiteModule, {
      api: harness.makePageApi(103, "https://x.com/home"),
      document: flushDom.document,
      window: flushDom.window,
      url: new URL("https://x.com/home"),
      observerFactories: flushDom.observerFactories,
      sendItemBatch: () => {
        if (throwOnBatch) throw new Error("Extension context invalidated.");
      },
      autoStart: false,
    });
    expect((await rt2?.controller.start())?.mode).toBe("active");
    flushDom.triggerVisible();
    throwOnBatch = true;
    flushDom.docEvents.setVisibility("visible");
    await rt2?.controller.refresh();
    flushDom.triggerVisible();
    expect(rt2?.controller.getState().mode).toBe("inert");
    expect(flushDom.metrics.activeObservers).toBe(0);
    expect(flushDom.window.listenerCount("blur")).toBe(0);
    rt2?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B4 B5: tab-scoped NeedsSafariAccess or Degraded denial invalidates in-flight On handshake at the same revision", async () => {
    for (const denialStatus of [
      { kind: "needsSafariAccess" as const },
      { kind: "degraded" as const, reason: "extractionBroken" as const },
    ]) {
      const dom = createMutableSiteDom("x", [{ sourceId: "421", text: "Race post", top: 20 }]);
      let resolveHandshake: ((value: unknown) => void) | undefined;
      let capturedReq: { requestId: string; pageSessionId: string } | undefined;
      const listeners = new Set<RuntimeMessageListener>();
      const raceApi: SafariExtensionApi = {
        runtime: {
          sendMessage: (msg) => {
            const m = msg as { type?: string; requestId?: string; pageSessionId?: string };
            if (m.type === "GetPageState" && m.requestId && m.pageSessionId) {
              capturedReq = { requestId: m.requestId, pageSessionId: m.pageSessionId };
              return new Promise((resolve) => {
                resolveHandshake = resolve;
              });
            }
            return Promise.resolve({ ok: true });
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
      const rt = bootstrapBundledSiteContentScript(xSiteModule, {
        api: raceApi,
        document: dom.document,
        window: dom.window,
        url: new URL("https://x.com/home"),
        observerFactories: dom.observerFactories,
        autoStart: false,
      });
      const startPromise = rt?.controller.start();
      expect(capturedReq).toBeDefined();

      // Denial arrives at the SAME effectiveRevision while GetPageState is still in flight.
      for (const l of listeners) {
        void l(
          {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: "req-denial-race",
            type: "SiteStateChanged",
            siteId: "x",
            status: denialStatus,
            activeQuestions: 1,
            effectiveRevision: REV_1,
            waitSettings: DEFAULT_WAIT,
            transition: "stopAndReveal",
            reSubmitVisibleItems: false,
          },
          { id: "unpolar-ext-050" },
        );
      }

      // Now the stale in-flight On reply resolves; it MUST be ignored.
      resolveHandshake?.({
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: capturedReq?.requestId ?? "req-1",
        type: "PageStateResponse",
        siteId: "x",
        pageSessionId: capturedReq?.pageSessionId ?? "sess-1",
        status: { kind: "on" },
        activeQuestions: 1,
        effectiveRevision: REV_1,
        waitSettings: DEFAULT_WAIT,
        activationToken: { instanceId: "bg-race", counter: 1 },
      });
      const finalState = await startPromise;
      expect(finalState?.mode).toBe("inert");
      expect(rt?.controller.getState().mode).toBe("inert");
      expect(dom.metrics.activeObservers).toBe(0);
      rt?.controller.dispose();
    }
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B1 A1: stale async rejection from a superseded route never tears down replacement session, while transient refresh error strips active state before retry", async () => {
    const harness = createPairedExtensionHarness();
    let liveHref = "https://x.com/home";
    const dom = createMutableSiteDom("x", [{ sourceId: "431", text: "Route A post", top: 20 }]);
    let rejectOldBatch: ((err: Error) => void) | undefined;
    let batchCount = 0;

    const rt = bootstrapBundledSiteContentScript(xSiteModule, {
      api: harness.makePageApi(104, liveHref),
      document: dom.document,
      window: dom.window,
      getUrl: () => new URL(liveHref),
      observerFactories: dom.observerFactories,
      sendItemBatch: () => {
        batchCount += 1;
        if (batchCount === 1) {
          return new Promise<void>((_resolve, reject) => {
            rejectOldBatch = reject;
          });
        }
        return Promise.resolve();
      },
      autoStart: false,
    });
    expect((await rt?.controller.start())?.mode).toBe("active");
    dom.triggerVisible();
    expect(batchCount).toBe(1);

    // Navigate to Route B (replacement session starts), THEN Route A's transient batch rejects.
    liveHref = "https://x.com/synthetic/status/431";
    dom.triggerMutation();
    rejectOldBatch?.(new Error("Message port closed"));
    await new Promise((r) => setTimeout(r, 15));
    expect(rt?.controller.getState().mode).toBe("active");
    expect(dom.metrics.activeObservers).toBeGreaterThan(0);
    rt?.controller.dispose();

    // Typed background_restarted wire reply also tears down active state immediately before retry attempt 2 finishes,
    // and a late rejection from a superseded handshake never tears down a newer active session.
    const dom2 = createMutableSiteDom("x", [
      { sourceId: "432", text: "Retry teardown post", top: 20 },
    ]);
    const baseApi2 = harness.makePageApi(105, "https://x.com/home");
    let hsCalls = 0;
    let resolveSecondAttempt: ((v: unknown) => void) | undefined;
    let rejectSuperseded: ((err: Error) => void) | undefined;
    const retryApi: SafariExtensionApi = {
      runtime: {
        sendMessage: (msg) => {
          if ((msg as { readonly type?: string } | null)?.type === "GetPageState") {
            hsCalls += 1;
            if (hsCalls === 2) {
              return Promise.resolve({
                bridgeOutcome: "rejected",
                code: "background_restarted",
                field: null,
                requestId: (msg as { readonly requestId?: string }).requestId ?? null,
                retryable: true,
              });
            }
            if (hsCalls === 3) {
              return new Promise((resolve) => {
                resolveSecondAttempt = resolve;
              });
            }
            if (hsCalls === 4) {
              return new Promise((_resolve, reject) => {
                rejectSuperseded = reject;
              });
            }
          }
          return baseApi2.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined);
        },
        ...(baseApi2.runtime?.onMessage !== undefined
          ? { onMessage: baseApi2.runtime.onMessage }
          : {}),
      },
    };
    const rt2 = bootstrapBundledSiteContentScript(xSiteModule, {
      api: retryApi,
      document: dom2.document,
      window: dom2.window,
      url: new URL("https://x.com/home"),
      observerFactories: dom2.observerFactories,
      autoStart: false,
    });
    expect((await rt2?.controller.start())?.mode).toBe("active");
    expect(dom2.metrics.activeObservers).toBeGreaterThan(0);
    const refreshPromise = rt2?.controller.refresh();
    await new Promise((r) => setTimeout(r, 15));
    // Typed background_restarted reply stripped active observation BEFORE attempt 2 resolves!
    expect(hsCalls).toBe(3);
    expect(rt2?.controller.getState().mode).toBe("inert");
    expect(dom2.metrics.activeObservers).toBe(0);
    resolveSecondAttempt?.(undefined);
    await refreshPromise;

    // Start superseded handshake #4, supersede it via pagehide + bfcache pageshow (#5 -> active),
    // then reject #4: active session #5 MUST survive untouched, #4 MUST NOT retry, and background still tracks #5!
    const supersededP = rt2?.controller.refresh();
    dom2.window.dispatch("pagehide");
    dom2.window.dispatch("pageshow", { persisted: true });
    await new Promise((r) => setTimeout(r, 15));
    expect(rt2?.controller.getState().mode).toBe("active");
    const callsBeforeLateReject = hsCalls;
    rejectSuperseded?.(new Error("Late rejection from superseded handshake"));
    await supersededP;
    await new Promise((r) => setTimeout(r, 15));
    expect(hsCalls).toBe(callsBeforeLateReject);
    expect(rt2?.controller.getState().mode).toBe("active");
    expect(dom2.metrics.activeObservers).toBeGreaterThan(0);
    expect(harness.bg.bridge.hasTabPluginReport(105, "x")).toBe(true);
    rt2?.controller.dispose();

    // Background-side freshness: stale GetPageState finishing AFTER a newer session registered never overwrites recordTab,
    // and stale Degraded applyAuthoritativeStatus is discarded once tab health returned to ok.
    const staleBg = createPairedExtensionHarness();
    const senderTab = {
      id: "unpolar-ext-050",
      url: "https://x.com/home",
      origin: "https://x.com",
      tab: { id: 109, url: "https://x.com/home" },
    };
    const pOld = staleBg.bg.bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-stale-old",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-old",
      },
      senderTab,
    );
    const pNew = staleBg.bg.bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-stale-new",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-new",
      },
      senderTab,
    );
    await Promise.all([pOld, pNew]);
    // ReportPluginHealth for sess-new MUST be accepted (sess-old did not overwrite recordTab).
    await staleBg.bg.bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-health-new",
        type: "ReportPluginHealth",
        siteId: "x",
        pageSessionId: "sess-new",
        health: { kind: "degraded", reason: "extractionBroken" },
      },
      senderTab,
    );
    expect(staleBg.bg.bridge.getTabPluginHealth(109, "x")).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });
    // Now tab reports healthy ok; a stale Degraded broadcast for tab 109 MUST be discarded (0 sent).
    await staleBg.bg.bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-health-recovered",
        type: "ReportPluginHealth",
        siteId: "x",
        pageSessionId: "sess-new",
        health: { kind: "ok" },
      },
      senderTab,
    );
    const sentStaleDegraded = await staleBg.bg.bridge.applyAuthoritativeStatus(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-stale-deg",
        type: "GetSiteStatusResponse",
        consentStatus: "current",
        globalFilteringEnabled: true,
        modelReadiness: { kind: "ready" },
        effectiveRevision: REV_1,
        waitSettings: DEFAULT_WAIT,
        sites: [
          {
            siteId: "x",
            status: { kind: "degraded", reason: "extractionBroken" },
            activeQuestions: 1,
            isNew: false,
          },
        ],
        importedSites: [],
      },
      { sourceTabId: 109, sourceUrl: "https://x.com/home" },
    );
    expect(sentStaleDegraded).toBe(0);

    // Superseded tab-activation NeedsSafariAccess refresh is also discarded when a newer GetPageState ran.
    const sentStaleAccess = await staleBg.bg.bridge.applyAuthoritativeStatus(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-stale-access",
        type: "GetSiteStatusResponse",
        consentStatus: "current",
        globalFilteringEnabled: true,
        modelReadiness: { kind: "ready" },
        effectiveRevision: REV_1,
        waitSettings: DEFAULT_WAIT,
        sites: [
          {
            siteId: "x",
            status: { kind: "needsSafariAccess" },
            activeQuestions: 1,
            isNew: false,
          },
        ],
        importedSites: [],
      },
      { sourceTabId: 109, tabGen: 1, sourceUrl: "https://x.com/home" },
    );
    expect(sentStaleAccess).toBe(0);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B4 B5: real 020a initializeFixtureLifecycleBackground wires Safari listeners, popup switch, NeedsSafariAccess, and Degraded isolation end-to-end", async () => {
    const real = createRealFixtureBackgroundHarness();
    const xUrl = "http://127.0.0.1:41973/fixture-045a/x/home";
    const igUrl = "http://127.0.0.1:41973/fixture-045a/instagram/";
    const brokenX = buildBrokenXDom();
    const igDom = createMutableSiteDom("instagram", [
      { sourceId: "777", text: "Real 020a fixture Instagram post", top: 20 },
    ]);
    const igBatches: ItemBatchRequestMessage[] = [];

    const xRt = bootstrapFixtureSiteContentScript(xSiteModule, {
      api: real.makeTabApi(201, xUrl),
      document: brokenX.document,
      url: new URL(xUrl),
      observerFactories: brokenX.observerFactories,
      autoStart: false,
    });
    const igRt = bootstrapFixtureSiteContentScript(instagramSiteModule, {
      api: real.makeTabApi(202, igUrl),
      document: igDom.document,
      window: igDom.window,
      url: new URL(igUrl),
      observerFactories: igDom.observerFactories,
      sendItemBatch: (b) => {
        igBatches.push(b);
      },
      autoStart: false,
    });

    await xRt?.controller.start();
    await igRt?.controller.start();
    igDom.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));

    // Real popup on broken X tab forwards sourceTabId -> tears down ONLY X via SiteStateChanged(Degraded).
    const { state: popX } = await real.openPopup(201, xUrl);
    expect(popX?.sites.find((s) => s.siteId === "x")?.status).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });
    expect(popX?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({ kind: "on" });
    expect(xRt?.controller.getState().mode).toBe("inert");
    expect(brokenX.metrics.activeObservers).toBe(0);

    // Real tabs.onActivated on healthy Instagram tab keeps Instagram active and observing.
    real.activateTab(202, igUrl);
    await new Promise((r) => setTimeout(r, 15));
    expect(igRt?.controller.getState().mode).toBe("active");
    igDom.editPostText(0, "Real 020a Instagram post after X degraded");
    igDom.triggerMutation();
    igDom.triggerVisible();
    expect(igBatches).toHaveLength(2);

    // Revoking site-specific Instagram Safari access + real tabs.onActivated tears down ONLY Instagram
    // with NeedsSafariAccess while keeping its switch enabled and leaving peer site X unrevoked.
    real.setSiteAccess("instagram", false);
    real.activateTab(202, igUrl);
    await new Promise((r) => setTimeout(r, 15));
    expect(igRt?.controller.getState().mode).toBe("inert");
    const { doc: igPopDoc, state: igPopState } = await real.openPopup(202, igUrl);
    expect(igPopState?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({
      kind: "needsSafariAccess",
    });
    expect(igPopState?.sites.find((s) => s.siteId === "x")?.status.kind).not.toBe(
      "needsSafariAccess",
    );
    expect(igPopDoc.getElementById("switch-site-instagram")?.checked).toBe(true);

    real.removeTab(201);
    real.removeTab(202);
    xRt?.controller.dispose();
    igRt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2 B5: iframe blur keeps active dispatch, visibility resyncs focus, and concurrent tabActivated does not drop GetPageState recordTab", async () => {
    // 1. Embedded iframe focus fires window blur while document.hasFocus() remains true -> dispatch stays authorized.
    const h = createPairedExtensionHarness();
    const dom = createMutableSiteDom("x", [
      { sourceId: "801", text: "Initial post before iframe focus", top: 20 },
    ]);
    const batches: ItemBatchRequestMessage[] = [];
    const rt = bootstrapBundledSiteContentScript(xSiteModule, {
      api: h.makePageApi(301, "https://x.com/home"),
      document: dom.document,
      window: dom.window,
      url: new URL("https://x.com/home"),
      observerFactories: dom.observerFactories,
      sendItemBatch: (b) => {
        batches.push(b);
      },
      autoStart: false,
    });
    await rt?.controller.start();
    dom.triggerVisible();
    expect(batches).toHaveLength(1);

    dom.window.dispatch("blur"); // doc.hasFocus() is still true (embedded iframe focus)
    expect(rt?.controller.isForegroundAuthorized()).toBe(true);
    dom.editPostText(0, "Post edited while iframe has focus");
    dom.triggerMutation();
    dom.triggerVisible();
    expect(batches).toHaveLength(2);

    // Real blur -> hide -> visible with focus already restored re-syncs windowFocused without separate focus event.
    dom.docEvents.setFocused(false);
    dom.window.dispatch("blur");
    expect(rt?.controller.isForegroundAuthorized()).toBe(false);
    dom.docEvents.setVisibility("hidden");
    dom.docEvents.setFocused(true);
    dom.docEvents.setVisibility("visible");
    await new Promise((r) => setTimeout(r, 15));
    expect(rt?.controller.isForegroundAuthorized()).toBe(true);
    rt?.controller.dispose();

    // 2. Concurrent tabActivated during in-flight GetPageState still allows recordTab to save the new pageSessionId.
    let releaseHs: (() => void) | undefined;
    const raceBg = createBackgroundBridgeAdapter({
      instanceId: "bg-race-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      transport: {
        async send(req) {
          if (req.type === "GetSiteStatus" && req.requestId === "req-hs-new-sid") {
            await new Promise<void>((r) => {
              releaseHs = r;
            });
          }
          return {
            kind: "ok",
            attempts: 1,
            value: {
              schemaVersion: "1.0.0",
              requiredCapabilities: [],
              requestId: req.requestId,
              type: "GetSiteStatusResponse",
              effectiveRevision: REV_1,
              consentStatus: "current",
              globalFilteringEnabled: true,
              modelReadiness: { kind: "ready" },
              waitSettings: DEFAULT_WAIT,
              sites: [{ siteId: "x", status: { kind: "on" }, activeQuestions: 1, isNew: false }],
              importedSites: [],
            },
          };
        },
      },
    });
    const sender = { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 302 } };
    const mkQuery = (requestId: string, pageSessionId: string) => ({
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId,
      type: "GetPageState",
      siteId: "x",
      origin: "https://x.com",
      pageSessionId,
    });
    await raceBg.handleContentMessage(mkQuery("req-hs-old-sid", "sess-old"), sender);
    const newHsPromise = raceBg.handleContentMessage(mkQuery("req-hs-new-sid", "sess-new"), sender);
    await new Promise((r) => setTimeout(r, 5));
    const tabActPromise = raceBg.refreshTrackedTabs("tabActivated", { tabId: 302 });
    await new Promise((r) => setTimeout(r, 5));
    releaseHs?.();
    await Promise.all([newHsPromise, tabActPromise]);
    await raceBg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-health-new-sid",
        type: "ReportPluginHealth",
        siteId: "x",
        pageSessionId: "sess-new",
        health: { kind: "degraded", reason: "extractionBroken" },
      },
      sender,
    );
    expect(raceBg.getTabPluginHealth(302, "x")).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });
  });
});
