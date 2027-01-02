/**
 * Targeted reactivation, coalescing, fixture-relay token isolation, and popup-navigation race tests
 * for Task 050 (@task-050, @REQ-SITE-CHOICE, @REQ-INFORMED-CONSENT, B1-B4,
 * @entry-platform-web-extension-20270101-02).
 */

import type { ItemBatchRequestMessage } from "@unpolar/content-filtering/Composition";
import { encodeContractMessageObject } from "@unpolar/shared-contracts";
import * as xSiteModule from "@unpolar/sites/plugins/x";
import { describe, expect, it } from "vitest";

import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { BUNDLED_SITE_CATALOG } from "../src/background/bundledCatalog.js";
import { createPopupBackgroundController } from "../src/background/popupController.js";
import { bootstrapBundledSiteContentScript } from "../src/content/siteEntry.js";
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

describe("Task 050 reactivation, coalescing, fixture token relay, and popup URL isolation", () => {
  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B1 B2: focus reactivation starts a fresh observation window and picks up unfocused href-only changes", async () => {
    const h = createPairedExtensionHarness();
    const dom = createMutableSiteDom("x", [
      { sourceId: "100", text: "Post whose link changes while blurred", top: 20 },
    ]);
    const batches: ItemBatchRequestMessage[] = [];
    const rt = bootstrapBundledSiteContentScript(xSiteModule, {
      api: h.makePageApi(401, "https://x.com/home"),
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
    expect(batches[0]?.items[0]?.itemId).toContain(":100:");
    const firstCounter = batches[0]?.token.counter;

    // Blur -> mutate ONLY the post's status href (no mutation observer / intersection fire) -> refocus.
    dom.docEvents.setFocused(false);
    dom.window.dispatch("blur");
    dom.posts[0]?.link.setAttribute("href", "/synthetic/status/200");
    dom.docEvents.setFocused(true);
    dom.window.dispatch("focus");
    await new Promise((r) => setTimeout(r, 15));
    dom.triggerVisible();

    expect(batches).toHaveLength(2);
    expect(batches[1]?.items[0]?.itemId).toContain(":200:");
    expect(batches[1]?.token.counter).toBeGreaterThan(firstCounter ?? 0);
    rt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @REQ-INFORMED-CONSENT @entry-platform-web-extension-20270101-02 B3: reactivating GetPageState queries native freshly instead of coalescing onto a stale pre-withdrawal in-flight reply", async () => {
    let releaseFirst: (() => void) | undefined;
    let nativeCalls = 0;
    let consentWithdrawn = false;

    const bg = createBackgroundBridgeAdapter({
      instanceId: "bg-fresh-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      transport: {
        async send(req) {
          nativeCalls += 1;
          const callNum = nativeCalls;
          if (callNum === 1) {
            await new Promise<void>((r) => {
              releaseFirst = r;
            });
          }
          const withdrawnAtSample = callNum === 1 ? false : consentWithdrawn;
          return {
            kind: "ok",
            attempts: 1,
            value: {
              schemaVersion: "1.0.0",
              requiredCapabilities: [],
              requestId: req.requestId,
              type: "GetSiteStatusResponse",
              effectiveRevision: { ...REV_1, consentRevision: withdrawnAtSample ? 2 : 1 },
              consentStatus: withdrawnAtSample ? "missing" : "current",
              globalFilteringEnabled: true,
              modelReadiness: { kind: "ready" },
              waitSettings: DEFAULT_WAIT,
              sites: [
                {
                  siteId: "x",
                  status: withdrawnAtSample
                    ? { kind: "paused", reason: "agreementMissing" }
                    : { kind: "on" },
                  activeQuestions: 1,
                  isNew: false,
                },
              ],
              importedSites: [],
            },
          };
        },
      },
    });

    const sender = { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 402 } };
    const q1 = bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-fresh-1",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-fresh-1",
      },
      sender,
    );
    await new Promise((r) => setTimeout(r, 5));

    // Consent is withdrawn while q1 is still pending in native; q2 MUST query native freshly.
    consentWithdrawn = true;
    const q2 = await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-fresh-2",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-fresh-2",
      },
      sender,
    );
    releaseFirst?.();
    await q1;

    expect(nativeCalls).toBe(2);
    expect((q2 as { readonly status?: unknown }).status).toEqual({
      kind: "paused",
      reason: "agreementMissing",
    });
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2: real 020a fixtureLifecycleBackground rejects ItemBatch from inactive tab or stale activation token", async () => {
    const real = createRealFixtureBackgroundHarness();
    const xUrl = "http://127.0.0.1:41973/fixture-045a/x/home";
    const igUrl = "http://127.0.0.1:41973/fixture-045a/instagram/";
    const xApi = real.makeTabApi(411, xUrl);
    const igApi = real.makeTabApi(412, igUrl);

    const xState = (await xApi.runtime?.sendMessage?.({
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId: "req-tok-x-1",
      type: "GetPageState",
      siteId: "x",
      origin: "http://127.0.0.1:41973",
      pageSessionId: "sess-tok-x-1",
    })) as { readonly activationToken?: { readonly instanceId: string; readonly counter: number } };
    const xToken = xState.activationToken;
    if (xToken === undefined) throw new Error("expected xToken");

    // Switch active tab to Instagram; a late ItemBatch from inactive tab X MUST be rejected locally.
    real.activateTab(412, igUrl);
    const mkBatch = (
      requestId: string,
      siteId: "x" | "instagram",
      domain: string,
      token: { readonly instanceId: string; readonly counter: number },
    ) =>
      encodeContractMessageObject({
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId,
        type: "ItemBatch",
        token,
        siteId,
        domain,
        expectedEffectiveRevision: REV_1,
        windowSnapshot: { token, sequence: 1, visible: [`${siteId}:s1:p:1:1`], below: [] },
        items: [
          {
            itemId: `${siteId}:s1:p:1:1`,
            sightingId: "sg-1",
            contentRevision: 1,
            domBindingId: "b-1",
            remainingMs: 4000,
            isVisible: true,
            item: {
              stateText: "Synthetic active-tab isolation post",
              itemDigest: "a".repeat(64),
              contextRevision: 1,
              normalizationRevision: 1,
            },
          },
        ],
      });

    const staleTabReply = (await xApi.runtime?.sendMessage?.(
      mkBatch("req-batch-stale-tab", "x", "x.com", xToken),
    )) as { readonly bridgeOutcome?: unknown; readonly code?: unknown };
    expect(staleTabReply.bridgeOutcome).toBe("rejected");
    expect(staleTabReply.code).toBe("cancelled");
    expect(real.nativeRequests.some((r) => r.requestId === "req-batch-stale-tab")).toBe(false);

    // Active Instagram tab gets its own fresh token -> forged X token rejected, fresh IG token relayed.
    const igState = (await igApi.runtime?.sendMessage?.({
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId: "req-tok-ig-1",
      type: "GetPageState",
      siteId: "instagram",
      origin: "http://127.0.0.1:41973",
      pageSessionId: "sess-tok-ig-1",
    })) as { readonly activationToken?: { readonly instanceId: string; readonly counter: number } };
    const igToken = igState.activationToken;
    if (igToken === undefined) throw new Error("expected igToken");

    const forgedTokenReply = (await igApi.runtime?.sendMessage?.(
      mkBatch("req-batch-forged-tok", "instagram", "instagram.com", xToken),
    )) as { readonly bridgeOutcome?: unknown; readonly code?: unknown };
    expect(forgedTokenReply.bridgeOutcome).toBe("rejected");
    expect(real.nativeRequests.some((r) => r.requestId === "req-batch-forged-tok")).toBe(false);

    await igApi.runtime?.sendMessage?.(
      mkBatch("req-batch-valid-ig", "instagram", "instagram.com", igToken),
    );
    expect(real.nativeRequests.some((r) => r.requestId === "req-batch-valid-ig")).toBe(true);

    real.removeTab(411);
    real.removeTab(412);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B4: late popup NeedsSafariAccess from a denied host alias is discarded after the tab navigates to a granted host", async () => {
    const broadcasts: unknown[] = [];
    let releasePopupStatus: (() => void) | undefined;
    const transport = {
      async send(req: { readonly requestId: string; readonly type: string }) {
        if (req.requestId === "req-pop-denied-alias") {
          await new Promise<void>((r) => {
            releasePopupStatus = r;
          });
        }
        const isPopupDenied = req.requestId === "req-pop-denied-alias";
        return {
          kind: "ok" as const,
          attempts: 1,
          value: {
            schemaVersion: "1.0.0",
            requiredCapabilities: [] as const,
            requestId: req.requestId,
            type: "GetSiteStatusResponse" as const,
            effectiveRevision: REV_1,
            consentStatus: "current" as const,
            globalFilteringEnabled: true,
            modelReadiness: { kind: "ready" as const },
            waitSettings: DEFAULT_WAIT,
            sites: [
              {
                siteId: "instagram",
                status: isPopupDenied
                  ? ({ kind: "needsSafariAccess" } as const)
                  : ({ kind: "on" } as const),
                activeQuestions: 1,
                isNew: false,
              },
            ],
            importedSites: [] as const,
          },
        };
      },
    };

    const bridge = createBackgroundBridgeAdapter({
      transport,
      instanceId: "bg-pop-url-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      onBroadcastToTab: (_tabId, msg) => {
        broadcasts.push(msg);
        return Promise.resolve();
      },
    });
    const popup = createPopupBackgroundController({
      transport,
      instanceId: "bg-pop-url-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      runner: bridge.runner,
      getTabPluginHealth: bridge.getTabPluginHealth,
      hasTabPluginReport: bridge.hasTabPluginReport,
      resolveSafariAccess: (_site, _api, url) =>
        Promise.resolve(url?.includes("m.instagram.com") ? "notGranted" : "granted"),
      onSiteStatusResponse: bridge.applyAuthoritativeStatus,
    });

    // Start popup query on denied host alias `m.instagram.com`.
    const popPromise = popup.handlePopupMessage(
      {
        type: "PopupGetState",
        requestId: "req-pop-denied-alias",
        tabId: 421,
        tabUrl: "https://m.instagram.com/",
      },
      { id: "unpolar-ext-test" },
    );
    await new Promise((r) => setTimeout(r, 5));

    // Before popup replies, tab 421 navigates to granted `www.instagram.com` and completes handshake.
    await bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-hs-granted-host",
        type: "GetPageState",
        siteId: "instagram",
        origin: "https://www.instagram.com",
        pageSessionId: "sess-granted-www",
      },
      { id: "unpolar-ext-test", url: "https://www.instagram.com/", tab: { id: 421 } },
    );

    // Release stale popup denial -> MUST NOT broadcast NeedsSafariAccess to replacement www.instagram.com page.
    releasePopupStatus?.();
    await popPromise;
    expect(broadcasts).toHaveLength(0);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2: fixtureLifecycleBackground tracks focused window active tab and ignores superseded handshake replies", async () => {
    const xUrl = "http://127.0.0.1:41973/fixture-045a/x/home";
    const igUrl = "http://127.0.0.1:41973/fixture-045a/instagram/";
    const nativeRequests: { requestId: string; type: string }[] = [];
    let releaseSlowHs: (() => void) | undefined;
    let onMsgListener:
      ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let onFocusListener: ((windowId: number) => void) | undefined;
    let onActListener: ((info: { tabId: number; windowId: number }) => void) | undefined;

    const tabsByWin = new Map<number, { id: number; url: string; windowId: number; active: true }>([
      [1, { id: 501, url: xUrl, windowId: 1, active: true }],
      [2, { id: 502, url: igUrl, windowId: 2, active: true }],
    ]);
    let focusedWin = 1;

    const { initializeFixtureLifecycleBackground } =
      await import("../src/background/fixtureLifecycleBackground.js");
    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-win-050",
          onInstalled: { addListener: () => undefined },
          onMessage: {
            addListener: (fn) => {
              onMsgListener = fn as typeof onMsgListener;
            },
          },
        },
        windows: {
          WINDOW_ID_NONE: -1,
          onFocusChanged: {
            addListener: (fn) => {
              onFocusListener = fn;
            },
          },
        },
        tabs: {
          onActivated: {
            addListener: (fn) => {
              onActListener = fn;
            },
          },
          onRemoved: { addListener: () => undefined },
          query: (q) => {
            const wid = q.windowId ?? focusedWin;
            const t = tabsByWin.get(wid);
            return Promise.resolve(t ? [t] : []);
          },
        },
        permissions: { contains: () => Promise.resolve(true) },
      },
      {
        invokeNative: async (_app: string, raw: unknown) => {
          const req = raw as { requestId: string; type: string };
          nativeRequests.push(req);
          if (req.requestId === "req-slow-hs-1") {
            await new Promise<void>((r) => {
              releaseSlowHs = r;
            });
          }
          if (req.type === "ItemBatch") {
            return {
              schemaVersion: "1.0.0",
              requiredCapabilities: [],
              requestId: req.requestId,
              type: "ItemBatchResponse",
              token: (raw as { token: unknown }).token,
              effectiveRevision: REV_1,
              results: [
                {
                  itemId: "x:s1:status:1:1",
                  sightingId: "sg-1",
                  contentRevision: 1,
                  decision: { kind: "undecided", reason: "unavailable" },
                },
              ],
              stateTransition: null,
            };
          }
          return {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "GetSiteStatusResponse",
            effectiveRevision: REV_1,
            consentStatus: "current",
            globalFilteringEnabled: true,
            modelReadiness: { kind: "ready" },
            waitSettings: DEFAULT_WAIT,
            sites: [
              { siteId: "x", status: { kind: "on" }, activeQuestions: 1, isNew: false },
              { siteId: "instagram", status: { kind: "on" }, activeQuestions: 1, isNew: false },
            ],
            importedSites: [],
          };
        },
      },
      BUNDLED_SITE_CATALOG,
    );
    await new Promise((r) => setTimeout(r, 10));

    // Unfocused window 2 activation must NOT steal focus from window 1.
    onActListener?.({ tabId: 502, windowId: 2 });
    const xReply = (await onMsgListener?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-w1-x",
        type: "GetPageState",
        siteId: "x",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-w1",
      },
      { id: "ext-win-050", url: xUrl, tab: { id: 501, url: xUrl, windowId: 1 } },
    )) as { activationToken?: { instanceId: string; counter: number } };
    expect(xReply.activationToken).toBeDefined();

    // Focusing window 2 switches active tab to 502 without tabs.onActivated.
    focusedWin = 2;
    onFocusListener?.(2);
    await new Promise((r) => setTimeout(r, 10));

    const igSender = { id: "ext-win-050", url: igUrl, tab: { id: 502, url: igUrl, windowId: 2 } };
    const slowHs = onMsgListener?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-slow-hs-1",
        type: "GetPageState",
        siteId: "instagram",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-w2-old",
      },
      igSender,
    );
    await new Promise((r) => setTimeout(r, 5));

    // Newer handshake resolves first and installs token2; late slowHs MUST NOT overwrite token2.
    const freshHs = (await onMsgListener?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-fast-hs-2",
        type: "GetPageState",
        siteId: "instagram",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-w2-new",
      },
      igSender,
    )) as { activationToken?: { instanceId: string; counter: number } };
    const tok2 = freshHs.activationToken;
    if (!tok2) throw new Error("expected fresh token2");
    releaseSlowHs?.();
    await slowHs;

    const batch = encodeContractMessageObject({
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId: "req-batch-w2-tok2",
      type: "ItemBatch",
      token: tok2,
      siteId: "instagram",
      domain: "instagram.com",
      expectedEffectiveRevision: REV_1,
      windowSnapshot: { token: tok2, sequence: 1, visible: ["instagram:s1:p:1:1"], below: [] },
      items: [
        {
          itemId: "instagram:s1:p:1:1",
          sightingId: "sg-1",
          contentRevision: 1,
          domBindingId: "b-1",
          remainingMs: 4000,
          isVisible: true,
          item: {
            stateText: "Synthetic focused-window post",
            itemDigest: "b".repeat(64),
            contextRevision: 1,
            normalizationRevision: 1,
          },
        },
      ],
    });
    await onMsgListener?.(batch, igSender);
    expect(nativeRequests.some((r) => r.requestId === "req-batch-w2-tok2")).toBe(true);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B4 B5: live tab URL checks allow same-origin SPA denials, block pre-handshake cross-host denials, and keep Degraded X inert across peer toggles", async () => {
    // 1. Live tab URL check on popup denials.
    const broadcasts: unknown[] = [];
    let liveTabUrl = "https://x.com/explore";
    const bg = createBackgroundBridgeAdapter({
      instanceId: "bg-live-url-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      api: {
        tabs: {
          query: () => Promise.resolve([{ id: 511, url: liveTabUrl, active: true }]),
        },
      },
      transport: {
        send: (req) =>
          Promise.resolve({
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
              sites: [
                { siteId: "x", status: { kind: "on" }, activeQuestions: 1, isNew: false },
                { siteId: "instagram", status: { kind: "on" }, activeQuestions: 1, isNew: false },
              ],
              importedSites: [],
            },
          }),
      },
      onBroadcastToTab: (_tabId, msg) => {
        broadcasts.push(msg);
        return Promise.resolve();
      },
    });
    await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-live-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-live-1",
      },
      { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 511 } },
    );

    // Same-origin SPA route change (`x.com/home` -> `x.com/explore`) STILL receives NeedsSafariAccess.
    const sentSpaAccess = await bg.applyAuthoritativeStatus(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-spa-access",
        type: "GetSiteStatusResponse",
        effectiveRevision: REV_1,
        consentStatus: "current",
        globalFilteringEnabled: true,
        modelReadiness: { kind: "ready" },
        waitSettings: DEFAULT_WAIT,
        sites: [
          { siteId: "x", status: { kind: "needsSafariAccess" }, activeQuestions: 1, isNew: false },
        ],
        importedSites: [],
      },
      { sourceTabId: 511, sourceUrl: "https://x.com/explore" },
    );
    expect(sentSpaAccess).toBe(1);

    // Reverse race: live tab already navigated to `https://www.instagram.com/` BEFORE handshake -> stale `m.instagram.com` denial dropped.
    liveTabUrl = "https://www.instagram.com/";
    const sentCrossHost = await bg.applyAuthoritativeStatus(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-cross-host",
        type: "GetSiteStatusResponse",
        effectiveRevision: REV_1,
        consentStatus: "current",
        globalFilteringEnabled: true,
        modelReadiness: { kind: "ready" },
        waitSettings: DEFAULT_WAIT,
        sites: [
          {
            siteId: "instagram",
            status: { kind: "needsSafariAccess" },
            activeQuestions: 1,
            isNew: false,
          },
        ],
        importedSites: [],
      },
      { sourceTabId: 511, sourceUrl: "https://m.instagram.com/" },
    );
    expect(sentCrossHost).toBe(0);

    // 2. Degraded X route stays inert when peer Instagram is toggled (SiteStateChanged(on) at bumped rev).
    const h = createPairedExtensionHarness();
    let xHref = "https://x.com/home";
    const basePlugin = xSiteModule.createXPlugin();
    let broken = true;
    const xDom = createMutableSiteDom("x", [
      { sourceId: "555", text: "Peer toggle X post", top: 20 },
    ]);
    const xRt = bootstrapBundledSiteContentScript(
      {
        createXPlugin: () => ({
          ...basePlugin,
          discoverItems: (r: ParentNode, d: Document) =>
            broken
              ? { kind: "Degraded" as const, reason: "broken" }
              : basePlugin.discoverItems(r, d),
        }),
      },
      {
        api: h.makePageApi(521, xHref),
        document: xDom.document,
        window: xDom.window,
        getUrl: () => new URL(xHref),
        observerFactories: xDom.observerFactories,
        autoStart: false,
      },
    );
    await xRt?.controller.start();
    await h.openPopup(521, xHref);
    expect(xRt?.controller.getState().mode).toBe("inert");
    expect(xDom.metrics.activeObservers).toBe(0);

    // Toggle peer Instagram -> native bumps preferencesRevision and broadcasts On; broken X route MUST stay inert!
    await h.bg.popup.handlePopupMessage(
      {
        type: "PopupSetSiteFiltering",
        requestId: "req-toggle-peer-ig",
        siteId: "instagram",
        enabled: false,
        expectedRevision: 0,
        tabId: 522,
        tabUrl: "https://www.instagram.com/",
      },
      { id: "unpolar-ext-050" },
    );
    await new Promise((r) => setTimeout(r, 15));
    expect(xRt?.controller.getState().mode).toBe("inert");
    expect(xDom.metrics.activeObservers).toBe(0);

    // Navigating X to a healthy route still recovers cleanly.
    broken = false;
    xHref = "https://x.com/status/555";
    xDom.window.dispatch("popstate");
    await new Promise((r) => setTimeout(r, 15));
    expect(xRt?.controller.getState().mode).toBe("active");
    xRt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B1 B2 B5: route-bound degradation never taints healthy SPA routes, late same-tab activation installs token, and WINDOW_ID_NONE blocks background tokens", async () => {
    // 1. Route-bound health in bridgeAdapter: degraded on /home does NOT taint /status/601.
    let liveUrl601 = "https://x.com/home";
    const broadcasts601: unknown[] = [];
    const bg601 = createBackgroundBridgeAdapter({
      instanceId: "bg-route-health-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      api: {
        tabs: { query: () => Promise.resolve([{ id: 601, url: liveUrl601, active: true }]) },
      },
      transport: {
        send: (req) => {
          const deg =
            req.type === "GetSiteStatus" &&
            req.pluginHealth.some((p) => p.siteId === "x" && p.health.kind === "degraded");
          return Promise.resolve({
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
              sites: [
                {
                  siteId: "x",
                  status: deg ? { kind: "degraded", reason: "extractionBroken" } : { kind: "on" },
                  activeQuestions: 1,
                  isNew: false,
                },
              ],
              importedSites: [],
            },
          });
        },
      },
      onBroadcastToTab: (_tid, msg) => {
        broadcasts601.push(msg);
        return Promise.resolve();
      },
    });
    const sender601 = { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 601 } };
    await bg601.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-rh-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-rh-1",
      },
      sender601,
    );
    await bg601.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-rh-deg",
        type: "ReportPluginHealth",
        siteId: "x",
        pageSessionId: "sess-rh-1",
        health: { kind: "degraded", reason: "extractionBroken" },
      },
      sender601,
    );
    expect(bg601.getTabPluginHealth(601, "x", "https://x.com/home").kind).toBe("degraded");
    expect(bg601.getTabPluginHealth(601, "x", "https://x.com/status/601").kind).toBe("ok");

    // Live tab navigated to healthy /status/601 -> refreshTrackedTabs and same-session GetPageState stay On.
    liveUrl601 = "https://x.com/status/601";
    const sent = await bg601.refreshTrackedTabs("tabActivated", { tabId: 601 });
    expect(sent).toBe(0);
    expect(broadcasts601).toHaveLength(0);
    const healthyHs = (await bg601.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-rh-healthy-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-rh-1",
      },
      { id: "unpolar-ext-test", url: "https://x.com/status/601", tab: { id: 601 } },
    )) as { status?: unknown };
    expect(healthyHs.status).toEqual({ kind: "on" });

    // 2. Late same-tab tabs.onActivated reconciles with pending GetPageState; WINDOW_ID_NONE blocks background handshakes.
    const xUrl = "http://127.0.0.1:41973/fixture-045a/x/home";
    const nativeReqs: { requestId: string; type: string }[] = [];
    let releasePendingHs: (() => void) | undefined;
    let onMsg: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let onFocus: ((windowId: number) => void) | undefined;
    let onAct: ((info: { tabId: number; windowId: number }) => void) | undefined;

    const { initializeFixtureLifecycleBackground } =
      await import("../src/background/fixtureLifecycleBackground.js");
    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-late-act-050",
          onInstalled: { addListener: () => undefined },
          onMessage: {
            addListener: (fn) => {
              onMsg = fn as typeof onMsg;
            },
          },
        },
        windows: {
          WINDOW_ID_NONE: -1,
          onFocusChanged: {
            addListener: (fn) => {
              onFocus = fn;
            },
          },
        },
        tabs: {
          onActivated: {
            addListener: (fn) => {
              onAct = fn;
            },
          },
          onRemoved: { addListener: () => undefined },
        },
        permissions: { contains: () => Promise.resolve(true) },
      },
      {
        invokeNative: async (_app: string, raw: unknown) => {
          const req = raw as { requestId: string; type: string };
          nativeReqs.push(req);
          if (req.requestId === "req-late-act-hs") {
            await new Promise<void>((r) => {
              releasePendingHs = r;
            });
          }
          if (req.type === "ItemBatch") {
            return {
              schemaVersion: "1.0.0",
              requiredCapabilities: [],
              requestId: req.requestId,
              type: "ItemBatchResponse",
              token: (raw as { token: unknown }).token,
              effectiveRevision: REV_1,
              results: [
                {
                  itemId: "x:s1:status:1:1",
                  sightingId: "sg-1",
                  contentRevision: 1,
                  decision: { kind: "undecided", reason: "unavailable" },
                },
              ],
              stateTransition: null,
            };
          }
          return {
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
          };
        },
      },
      BUNDLED_SITE_CATALOG,
    );

    const sender611 = {
      id: "ext-late-act-050",
      url: xUrl,
      tab: { id: 611, url: xUrl, windowId: 1 },
    };
    const hsPromise = onMsg?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-late-act-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-611",
      },
      sender611,
    );
    await new Promise((r) => setTimeout(r, 5));
    // Late tabs.onActivated arrives FOR tab 611 while its handshake is pending.
    onAct?.({ tabId: 611, windowId: 1 });
    releasePendingHs?.();
    const hsReply = (await hsPromise) as {
      activationToken?: { instanceId: string; counter: number };
    };
    const tok611 = hsReply.activationToken;
    if (!tok611) throw new Error("expected token for tab 611");

    const mkBatch = (requestId: string, token: { instanceId: string; counter: number }) =>
      encodeContractMessageObject({
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId,
        type: "ItemBatch",
        token,
        siteId: "x",
        domain: "x.com",
        expectedEffectiveRevision: REV_1,
        windowSnapshot: { token, sequence: 1, visible: ["x:s1:status:1:1"], below: [] },
        items: [
          {
            itemId: "x:s1:status:1:1",
            sightingId: "sg-1",
            contentRevision: 1,
            domBindingId: "b-1",
            remainingMs: 4000,
            isVisible: true,
            item: {
              stateText: "Synthetic post",
              itemDigest: "c".repeat(64),
              contextRevision: 1,
              normalizationRevision: 1,
            },
          },
        ],
      });

    const okBatchReply = (await onMsg?.(mkBatch("req-batch-611-ok", tok611), sender611)) as {
      kind?: unknown;
      value?: { type?: unknown };
    };
    expect(okBatchReply.kind).toBe("ok");
    expect(okBatchReply.value?.type).toBe("ItemBatchResponse");
    expect(nativeReqs.some((r) => r.requestId === "req-batch-611-ok")).toBe(true);

    // Tab 613 finishes GetPageState BEFORE tabs.onActivated(613) arrives -> activation promotes tok613.
    const sender613 = {
      id: "ext-late-act-050",
      url: xUrl,
      tab: { id: 613, url: xUrl, windowId: 1 },
    };
    const earlyHs = (await onMsg?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-early-hs-613",
        type: "GetPageState",
        siteId: "x",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-613",
      },
      sender613,
    )) as { activationToken?: { instanceId: string; counter: number } };
    const tok613 = earlyHs.activationToken;
    if (!tok613) throw new Error("expected token for tab 613");
    onAct?.({ tabId: 613, windowId: 1 });
    await onMsg?.(mkBatch("req-batch-613-promoted", tok613), sender613);
    expect(nativeReqs.some((r) => r.requestId === "req-batch-613-promoted")).toBe(true);

    // Safari loses focus (WINDOW_ID_NONE): background handshake + tabs.onActivated MUST NOT restore foreground token.
    onFocus?.(-1);
    onAct?.({ tabId: 612, windowId: 1 });
    const sender612 = {
      id: "ext-late-act-050",
      url: xUrl,
      tab: { id: 612, url: xUrl, windowId: 1 },
    };
    const bgHs = (await onMsg?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-unfocused-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-612",
      },
      sender612,
    )) as { activationToken?: { instanceId: string; counter: number } };
    const tok612 = bgHs.activationToken;
    if (!tok612) throw new Error("expected wire token");
    const blockedReply = (await onMsg?.(mkBatch("req-batch-unfocused", tok612), sender612)) as {
      bridgeOutcome?: unknown;
      code?: unknown;
    };
    expect(blockedReply.bridgeOutcome).toBe("rejected");
    expect(blockedReply.code).toBe("cancelled");
    expect(nativeReqs.some((r) => r.requestId === "req-batch-unfocused")).toBe(false);
  });
});
