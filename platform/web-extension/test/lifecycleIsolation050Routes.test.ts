/**
 * Targeted route-binding, late-activation batch promotion, and cross-site stale-health tests
 * for Task 050 (@task-050, @REQ-SITE-CHOICE, B1, B2, B4, B5,
 * @entry-platform-web-extension-20270101-02).
 */

import { encodeContractMessageObject } from "@unpolar/shared-contracts";
import * as instagramSiteModule from "@unpolar/sites/plugins/instagram";
import * as xSiteModule from "@unpolar/sites/plugins/x";
import { describe, expect, it } from "vitest";

import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { BUNDLED_SITE_CATALOG } from "../src/background/bundledCatalog.js";
import { initializeFixtureLifecycleBackground } from "../src/background/fixtureLifecycleBackground.js";
import { createPopupBackgroundController } from "../src/background/popupController.js";
import { bootstrapBundledSiteContentScript } from "../src/content/siteEntry.js";
import {
  createMutableSiteDom,
  createPairedExtensionHarness,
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

const X_FIXTURE_URL = "http://127.0.0.1:41973/fixture-045a/x/home";
const IG_FIXTURE_URL = "http://127.0.0.1:41973/fixture-045a/instagram/";

function mkFixtureBatch(
  requestId: string,
  siteId: "x" | "instagram",
  domain: string,
  token: { instanceId: string; counter: number },
) {
  return encodeContractMessageObject({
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
          stateText: "Synthetic race batch post",
          itemDigest: "e".repeat(64),
          contextRevision: 1,
          normalizationRevision: 1,
        },
      },
    ],
  });
}

function createFixtureBgHarness(
  extId: string,
  queryFn: () => Promise<{ id: number; url: string; windowId: number; active: boolean }[]>,
) {
  const nativeReqs: { requestId: string; type: string }[] = [];
  let onMsg: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
  let onAct: ((info: { tabId: number; windowId: number }) => void) | undefined;
  let onFocus: ((windowId: number) => void) | undefined;
  initializeFixtureLifecycleBackground(
    {
      runtime: {
        id: extId,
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
        query: queryFn,
      },
      permissions: { contains: () => Promise.resolve(true) },
    },
    {
      invokeNative: (_app: string, raw: unknown) => {
        const req = raw as { requestId: string; type: string };
        nativeReqs.push(req);
        if (req.type === "ItemBatch") {
          return Promise.resolve({
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "ItemBatchResponse",
            token: (raw as { token: unknown }).token,
            effectiveRevision: REV_1,
            results: [],
            stateTransition: null,
          });
        }
        return Promise.resolve({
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
        });
      },
    },
    BUNDLED_SITE_CATALOG,
  );
  const handshake = async (
    requestId: string,
    siteId: "x" | "instagram",
    tabId: number,
    windowId = 1,
  ) => {
    const url = siteId === "x" ? X_FIXTURE_URL : IG_FIXTURE_URL;
    const sender = { id: extId, url, tab: { id: tabId, url, windowId } };
    const reply = (await onMsg?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId,
        type: "GetPageState",
        siteId,
        origin: "http://127.0.0.1:41973",
        pageSessionId: `sess-${requestId}`,
      },
      sender,
    )) as { activationToken?: { instanceId: string; counter: number } };
    if (!reply.activationToken) throw new Error(`expected token for ${requestId}`);
    return { sender, token: reply.activationToken };
  };
  return {
    nativeReqs,
    send: (msg: unknown, sender: unknown) => onMsg?.(msg, sender),
    activate: (tabId: number, windowId = 1) => onAct?.({ tabId, windowId }),
    focus: (windowId: number) => onFocus?.(windowId),
    handshake,
  };
}

describe("Task 050 route-bound denials, stale health isolation, and late-activation batch relay", () => {
  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2: Tab B initial ItemBatch beating tabs.onActivated(B) is verified against live tabs.query and relayed while inactive Tab C stays rejected", async () => {
    let liveActiveTab = { id: 701, url: X_FIXTURE_URL, windowId: 1, active: true };
    const bg = createFixtureBgHarness("ext-early-batch-050", () =>
      Promise.resolve([liveActiveTab]),
    );
    await new Promise((r) => setTimeout(r, 10));

    // Switch Safari foreground to Tab B (702) WITHOUT firing tabs.onActivated(702) yet.
    liveActiveTab = { id: 702, url: IG_FIXTURE_URL, windowId: 1, active: true };
    const b = await bg.handshake("req-b-hs", "instagram", 702);
    const bReply = (await bg.send(
      mkFixtureBatch("req-b-early-batch", "instagram", "instagram.com", b.token),
      b.sender,
    )) as { kind?: unknown; value?: { type?: unknown } };
    expect(bReply.kind).toBe("ok");
    expect(bReply.value?.type).toBe("ItemBatchResponse");
    expect(bg.nativeReqs.some((r) => r.requestId === "req-b-early-batch")).toBe(true);

    // Truly inactive Tab C (703) completes GetPageState while Tab B (702) is live-active -> rejected!
    const c = await bg.handshake("req-c-hs", "x", 703);
    const cReply = (await bg.send(
      mkFixtureBatch("req-c-bg-batch", "x", "x.com", c.token),
      c.sender,
    )) as { bridgeOutcome?: unknown; code?: unknown };
    expect(cReply.bridgeOutcome).toBe("rejected");
    expect(cReply.code).toBe("cancelled");
    expect(bg.nativeReqs.some((r) => r.requestId === "req-c-bg-batch")).toBe(false);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B4 B5: stale X health report after X-to-Instagram navigation cannot overwrite tracked tab route, and stale Degraded broadcast after broken-to-healthy SPA navigation is ignored", async () => {
    // 1. Stale X health report after tab 711 navigated X -> Instagram must NOT clobber t.siteId.
    const broadcasts: { tabId: number; msg: unknown }[] = [];
    const bg = createBackgroundBridgeAdapter({
      instanceId: "bg-stale-health-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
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
      onBroadcastToTab: (tabId, msg) => {
        broadcasts.push({ tabId, msg });
        return Promise.resolve();
      },
    });

    await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-nav-x",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-x-old",
      },
      { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 711 } },
    );
    await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-nav-ig",
        type: "GetPageState",
        siteId: "instagram",
        origin: "https://www.instagram.com",
        pageSessionId: "sess-ig-new",
      },
      { id: "unpolar-ext-test", url: "https://www.instagram.com/", tab: { id: 711 } },
    );
    // Late stale X health report arrives after tab 711 is already on Instagram.
    await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-late-x-health",
        type: "ReportPluginHealth",
        siteId: "x",
        pageSessionId: "sess-x-old",
        health: { kind: "degraded", reason: "extractionBroken" },
      },
      { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 711 } },
    );

    // Disabling Instagram MUST still broadcast to tab 711 (t.siteId stayed "instagram").
    const sentOff = await bg.applyAuthoritativeStatus({
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId: "req-ig-off",
      type: "GetSiteStatusResponse",
      effectiveRevision: { ...REV_1, preferencesRevision: 2 },
      consentStatus: "current",
      globalFilteringEnabled: true,
      modelReadiness: { kind: "ready" },
      waitSettings: DEFAULT_WAIT,
      sites: [
        { siteId: "x", status: { kind: "on" }, activeQuestions: 1, isNew: false },
        { siteId: "instagram", status: { kind: "off" }, activeQuestions: 1, isNew: false },
      ],
      importedSites: [],
    });
    expect(sentOff).toBe(1);
    expect(broadcasts.some((b) => b.tabId === 711)).toBe(true);

    // 2. Late SiteStateChanged(Degraded) after SPA nav from broken /home to healthy /status/721 is ignored.
    const h = createPairedExtensionHarness();
    let liveHref = "https://x.com/home";
    let routeBroken = true;
    const basePlugin = xSiteModule.createXPlugin();
    const dom = createMutableSiteDom("x", [
      { sourceId: "721", text: "Healthy route post", top: 20 },
    ]);
    const rt = bootstrapBundledSiteContentScript(
      {
        createXPlugin: () => ({
          ...basePlugin,
          discoverItems: (r: ParentNode, d: Document) =>
            routeBroken
              ? { kind: "Degraded" as const, reason: "broken" }
              : basePlugin.discoverItems(r, d),
        }),
      },
      {
        api: h.makePageApi(721, () => liveHref),
        document: dom.document,
        window: dom.window,
        getUrl: () => new URL(liveHref),
        observerFactories: dom.observerFactories,
        autoStart: false,
      },
    );
    expect((await rt?.controller.start())?.mode).toBe("active");

    // Navigate to healthy route /status/721 BEFORE asynchronous SiteStateChanged(Degraded) arrives.
    routeBroken = false;
    liveHref = "https://x.com/status/721";
    dom.window.dispatch("popstate");
    await new Promise((r) => setTimeout(r, 10));

    // Late SiteStateChanged(Degraded) from old /home route arrives -> MUST NOT tear down healthy /status/721!
    rt?.controller.handleRuntimeMessage({
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId: "req-late-deg-bcast",
      type: "SiteStateChanged",
      siteId: "x",
      status: { kind: "degraded", reason: "extractionBroken" },
      activeQuestions: 1,
      effectiveRevision: REV_1,
      transition: "stopAndReveal",
      waitSettings: DEFAULT_WAIT,
      reSubmitVisibleItems: false,
    });
    expect(rt?.controller.getState().mode).toBe("active");
    expect(dom.metrics.activeObservers).toBeGreaterThan(0);
    rt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2: stale early-batch tabs.query superseded by tabs.onActivated(C) cannot promote inactive B or wipe C, pending startup query blocks background claim, and delayed same-window focus preserves verified token", async () => {
    // 1. B's early batch starts tabs.query, then tabs.onActivated(C) fires before tabs.query resolves.
    let resolvePendingQuery:
      | ((tabs: { id: number; url: string; windowId: number; active: boolean }[]) => void)
      | undefined;
    let qCall = 0;
    const bg1 = createFixtureBgHarness("ext-p21-050", () => {
      qCall += 1;
      if (qCall === 1) {
        return Promise.resolve([{ id: 801, url: X_FIXTURE_URL, windowId: 1, active: true }]);
      }
      return new Promise((resolve) => {
        resolvePendingQuery = resolve;
      });
    });
    await new Promise((r) => setTimeout(r, 10));

    const b1 = await bg1.handshake("req-p21-b", "instagram", 802);
    const c1 = await bg1.handshake("req-p21-c", "x", 803);
    const bBatchPromise = bg1.send(
      mkFixtureBatch("req-p21-b-batch", "instagram", "instagram.com", b1.token),
      b1.sender,
    );
    bg1.activate(803, 1);
    resolvePendingQuery?.([{ id: 802, url: IG_FIXTURE_URL, windowId: 1, active: true }]);
    const bOut = (await bBatchPromise) as { bridgeOutcome?: unknown; code?: unknown };
    expect(bOut.bridgeOutcome).toBe("rejected");
    expect(bOut.code).toBe("cancelled");
    expect(bg1.nativeReqs.some((r) => r.requestId === "req-p21-b-batch")).toBe(false);

    const cOut = (await bg1.send(
      mkFixtureBatch("req-p21-c-batch", "x", "x.com", c1.token),
      c1.sender,
    )) as { kind?: unknown; value?: { type?: unknown } };
    expect(cOut.kind).toBe("ok");
    expect(cOut.value?.type).toBe("ItemBatchResponse");
    expect(bg1.nativeReqs.some((r) => r.requestId === "req-p21-c-batch")).toBe(true);

    // 2. While startup tabs.query is pending, background tab GetPageState cannot claim activeTabId.
    const pending2: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    const bg2 = createFixtureBgHarness(
      "ext-p22-050",
      () => new Promise((resolve) => pending2.push(resolve)),
    );
    const bgTab = await bg2.handshake("req-p22-bg", "instagram", 812);
    const bgBatchPromise = bg2.send(
      mkFixtureBatch("req-p22-bg-batch", "instagram", "instagram.com", bgTab.token),
      bgTab.sender,
    );
    for (const resolve of pending2) {
      resolve([{ id: 811, url: X_FIXTURE_URL, windowId: 1, active: true }]);
    }
    const bgBatchOut = (await bgBatchPromise) as { bridgeOutcome?: unknown; code?: unknown };
    expect(bgBatchOut.bridgeOutcome).toBe("rejected");
    expect(bgBatchOut.code).toBe("cancelled");
    expect(bg2.nativeReqs.some((r) => r.requestId === "req-p22-bg-batch")).toBe(false);

    // 3. Delayed windows.onFocusChanged(2) after early batch verified window 2 preserves B's token.
    let liveTab3 = { id: 821, url: X_FIXTURE_URL, windowId: 1, active: true };
    const bg3 = createFixtureBgHarness("ext-p23-050", () => Promise.resolve([liveTab3]));
    await new Promise((r) => setTimeout(r, 10));
    liveTab3 = { id: 822, url: IG_FIXTURE_URL, windowId: 2, active: true };
    const w2 = await bg3.handshake("req-p23-w2", "instagram", 822, 2);
    const w2First = (await bg3.send(
      mkFixtureBatch("req-p23-b1", "instagram", "instagram.com", w2.token),
      w2.sender,
    )) as { kind?: unknown };
    expect(w2First.kind).toBe("ok");

    bg3.focus(2);
    await new Promise((r) => setTimeout(r, 10));
    const w2Second = (await bg3.send(
      mkFixtureBatch("req-p23-b2", "instagram", "instagram.com", w2.token),
      w2.sender,
    )) as { kind?: unknown; value?: { type?: unknown } };
    expect(w2Second.kind).toBe("ok");
    expect(w2Second.value?.type).toBe("ItemBatchResponse");
    expect(bg3.nativeReqs.some((r) => r.requestId === "req-p23-b2")).toBe(true);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2: reverse-order tab queries cannot undo B promotion, startup background-window onActivated cannot claim focus, and same-window focus suspends A fast path during reconciliation", async () => {
    // 1. Reverse-order resolution: early-batch query confirms B first, then delayed startup query returns A.
    const qRev: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    const bgRev = createFixtureBgHarness(
      "ext-rev-050",
      () => new Promise((resolve) => qRev.push(resolve)),
    );
    const bRev = await bgRev.handshake("req-rev-b", "instagram", 842);
    const bFirstP = bgRev.send(
      mkFixtureBatch("req-rev-b1", "instagram", "instagram.com", bRev.token),
      bRev.sender,
    );
    // Resolve early-batch query (index 1) FIRST with B, then delayed startup query (index 0) with A.
    qRev[1]?.([{ id: 842, url: IG_FIXTURE_URL, windowId: 1, active: true }]);
    expect(((await bFirstP) as { kind?: unknown }).kind).toBe("ok");
    qRev[0]?.([{ id: 841, url: X_FIXTURE_URL, windowId: 1, active: true }]);
    await new Promise((r) => setTimeout(r, 10));
    // B remains promoted and its next batch still succeeds.
    const bSecond = (await bgRev.send(
      mkFixtureBatch("req-rev-b2", "instagram", "instagram.com", bRev.token),
      bRev.sender,
    )) as { kind?: unknown };
    expect(bSecond.kind).toBe("ok");
    expect(bgRev.nativeReqs.some((r) => r.requestId === "req-rev-b2")).toBe(true);

    // 2. Background window tabs.onActivated during pending startup query must NOT claim foreground window.
    const qWin: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    const bgWin = createFixtureBgHarness(
      "ext-bgwin-050",
      () => new Promise((resolve) => qWin.push(resolve)),
    );
    bgWin.activate(852, 2);
    const bgWinTab = await bgWin.handshake("req-bgwin", "instagram", 852, 2);
    const bgWinBatchP = bgWin.send(
      mkFixtureBatch("req-bgwin-batch", "instagram", "instagram.com", bgWinTab.token),
      bgWinTab.sender,
    );
    for (const resolve of qWin) {
      resolve([{ id: 851, url: X_FIXTURE_URL, windowId: 1, active: true }]);
    }
    const bgWinOut = (await bgWinBatchP) as { bridgeOutcome?: unknown; code?: unknown };
    expect(bgWinOut.bridgeOutcome).toBe("rejected");
    expect(bgWinOut.code).toBe("cancelled");
    expect(bgWin.nativeReqs.some((r) => r.requestId === "req-bgwin-batch")).toBe(false);

    // 3. Same-window windows.onFocusChanged suspends A's fast path while reconciliation query is pending.
    let qCountRec = 0;
    const pendingRec: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    const bgRec = createFixtureBgHarness("ext-rec-050", () => {
      qCountRec += 1;
      if (qCountRec === 1) {
        return Promise.resolve([{ id: 861, url: X_FIXTURE_URL, windowId: 1, active: true }]);
      }
      return new Promise((resolve) => pendingRec.push(resolve));
    });
    await new Promise((r) => setTimeout(r, 10));
    const aRec = await bgRec.handshake("req-rec-a", "x", 861, 1);
    bgRec.focus(1);
    // Without waiting for reconciliation, A sends a queued batch while B (862) is actually selected.
    const aPendingBatchP = bgRec.send(
      mkFixtureBatch("req-rec-a-batch", "x", "x.com", aRec.token),
      aRec.sender,
    );
    for (const resolve of pendingRec) {
      resolve([{ id: 862, url: IG_FIXTURE_URL, windowId: 1, active: true }]);
    }
    const aRecOut = (await aPendingBatchP) as { bridgeOutcome?: unknown; code?: unknown };
    expect(aRecOut.bridgeOutcome).toBe("rejected");
    expect(aRecOut.code).toBe("cancelled");
    expect(bgRec.nativeReqs.some((r) => r.requestId === "req-rec-a-batch")).toBe(false);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B4: popup NeedsSafariAccess superseded by a fresh handshake is discarded, and unverified tabs.query failure skips route-local denial", async () => {
    // 1. Popup samples notGranted, access is restored & fresh GetPageState completes before popup reply -> zero denial broadcast.
    const broadcasts1: { tabId: number; msg: unknown }[] = [];
    let releasePopupNative: (() => void) | undefined;
    let xAccess: "granted" | "notGranted" = "granted";
    const mkStatus = (requestId: string, kind: "on" | "needsSafariAccess") => ({
      schemaVersion: "1.0.0" as const,
      requiredCapabilities: [] as const,
      requestId,
      type: "GetSiteStatusResponse" as const,
      effectiveRevision: REV_1,
      consentStatus: "current" as const,
      globalFilteringEnabled: true,
      modelReadiness: { kind: "ready" as const },
      waitSettings: DEFAULT_WAIT,
      sites: [{ siteId: "x", status: { kind }, activeQuestions: 1, isNew: false }],
      importedSites: [],
    });
    const transport1 = {
      send: (req: { requestId: string; type: string }) => {
        if (req.requestId === "req-popup-stale") {
          return new Promise<{
            kind: "ok";
            attempts: number;
            value: ReturnType<typeof mkStatus>;
          }>((resolve) => {
            releasePopupNative = () => {
              resolve({
                kind: "ok",
                attempts: 1,
                value: mkStatus(req.requestId, "needsSafariAccess"),
              });
            };
          });
        }
        return Promise.resolve({
          kind: "ok" as const,
          attempts: 1,
          value: mkStatus(req.requestId, xAccess === "granted" ? "on" : "needsSafariAccess"),
        });
      },
    };
    const bridge1 = createBackgroundBridgeAdapter({
      instanceId: "bg-popup-race-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      transport: transport1,
      resolveSiteAccess: () => Promise.resolve(xAccess),
      onBroadcastToTab: (tabId, msg) => {
        broadcasts1.push({ tabId, msg });
        return Promise.resolve();
      },
    });
    const popup1 = createPopupBackgroundController({
      instanceId: "bg-popup-race-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      transport: transport1,
      runner: bridge1.runner,
      getTabPluginHealth: bridge1.getTabPluginHealth,
      hasTabPluginReport: bridge1.hasTabPluginReport,
      bumpTabGen: bridge1.bumpTabGen,
      resolveSafariAccess: () => Promise.resolve(xAccess),
      onSiteStatusResponse: bridge1.applyAuthoritativeStatus,
    });
    await bridge1.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-init-871",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-871-1",
      },
      { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 871 } },
    );
    xAccess = "notGranted";
    const popupPromise = popup1.handlePopupMessage(
      {
        type: "PopupGetState",
        requestId: "req-popup-stale",
        tabId: 871,
        tabUrl: "https://x.com/home",
      },
      { id: "unpolar-ext-test" },
    );
    await new Promise((r) => setTimeout(r, 10));
    // Access restored and fresh page handshake runs BEFORE stale popup reply resolves.
    xAccess = "granted";
    await bridge1.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-fresh-871",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-871-2",
      },
      { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 871 } },
    );
    broadcasts1.length = 0;
    releasePopupNative?.();
    await popupPromise;
    expect(broadcasts1.filter((b) => b.tabId === 871)).toHaveLength(0);

    // 2. When api.tabs.query rejects or omits the tab URL, route-local denial must NOT use cached URL.
    for (const mode of ["reject", "omitUrl"] as const) {
      const broadcasts2: { tabId: number; msg: unknown }[] = [];
      const bg2 = createBackgroundBridgeAdapter({
        instanceId: `bg-unverified-${mode}`,
        expectedExtensionId: "unpolar-ext-test",
        catalog: BUNDLED_SITE_CATALOG,
        api: {
          tabs: {
            query: () =>
              mode === "reject"
                ? Promise.reject(new Error("tabs unavailable"))
                : Promise.resolve([{ id: 881 }]),
          },
        },
        transport: {
          send: (req) =>
            Promise.resolve({ kind: "ok", attempts: 1, value: mkStatus(req.requestId, "on") }),
        },
        onBroadcastToTab: (tabId, msg) => {
          broadcasts2.push({ tabId, msg });
          return Promise.resolve();
        },
      });
      await bg2.handleContentMessage(
        {
          schemaVersion: "1.0.0",
          requiredCapabilities: [],
          requestId: `req-unv-hs-${mode}`,
          type: "GetPageState",
          siteId: "x",
          origin: "https://twitter.com",
          pageSessionId: `sess-unv-${mode}`,
        },
        { id: "unpolar-ext-test", url: "https://twitter.com/home", tab: { id: 881 } },
      );
      broadcasts2.length = 0;
      const sent = await bg2.applyAuthoritativeStatus(
        mkStatus(`req-unv-deny-${mode}`, "needsSafariAccess"),
        {
          sourceTabId: 881,
          sourceUrl: "https://twitter.com/home",
        },
      );
      expect(sent).toBe(0);
      expect(broadcasts2).toHaveLength(0);
    }
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B4: out-of-order delayed ReportPluginHealth in the same pageSessionId cannot overwrite newer route Degraded state", async () => {
    const bg = createBackgroundBridgeAdapter({
      instanceId: "bg-ooo-health-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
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
              sites: [{ siteId: "x", status: { kind: "on" }, activeQuestions: 1, isNew: false }],
              importedSites: [],
            },
          }),
      },
    });

    await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-ooo-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-ooo",
      },
      { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 831 } },
    );

    // Newer sequence (2, Degraded on Route B) arrives BEFORE older sequence (1, ok on Route A).
    await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-health-sess-ooo-2",
        type: "ReportPluginHealth",
        siteId: "x",
        pageSessionId: "sess-ooo",
        health: { kind: "degraded", reason: "extractionBroken" },
      },
      { id: "unpolar-ext-test", url: "https://x.com/status/2", tab: { id: 831 } },
    );
    await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-health-sess-ooo-1",
        type: "ReportPluginHealth",
        siteId: "x",
        pageSessionId: "sess-ooo",
        health: { kind: "ok" },
      },
      { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 831 } },
    );

    // Delayed Route A ok report was ignored: Route B remains Degraded.
    expect(bg.getTabPluginHealth(831, "x", "https://x.com/status/2")).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });

    // Subsequent newer sequence (3, ok on Route C) cleanly updates health.
    await bg.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-health-sess-ooo-3",
        type: "ReportPluginHealth",
        siteId: "x",
        pageSessionId: "sess-ooo",
        health: { kind: "ok" },
      },
      { id: "unpolar-ext-test", url: "https://x.com/status/3", tab: { id: 831 } },
    );
    expect(bg.getTabPluginHealth(831, "x", "https://x.com/status/3")).toEqual({ kind: "ok" });
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B1: bidirectional independent Safari access revocation isolates NeedsSafariAccess per site while peer site keeps emitting fresh ItemBatches", async () => {
    const h = createPairedExtensionHarness();
    const xDom = createMutableSiteDom("x", [
      { sourceId: "901", text: "Synthetic X live post 1", top: 20 },
    ]);
    const igDom = createMutableSiteDom("instagram", [
      { sourceId: "ig901", text: "Synthetic IG live caption 1", top: 20 },
    ]);

    const xRt = bootstrapBundledSiteContentScript(xSiteModule, {
      api: h.makePageApi(901, "https://x.com/home"),
      document: xDom.document,
      window: xDom.window,
      getUrl: () => new URL("https://x.com/home"),
      observerFactories: xDom.observerFactories,
      autoStart: false,
    });
    const igRt = bootstrapBundledSiteContentScript(instagramSiteModule, {
      api: h.makePageApi(902, "https://www.instagram.com/"),
      document: igDom.document,
      window: igDom.window,
      getUrl: () => new URL("https://www.instagram.com/"),
      observerFactories: igDom.observerFactories,
      autoStart: false,
    });
    expect((await xRt?.controller.start())?.mode).toBe("active");
    expect((await igRt?.controller.start())?.mode).toBe("active");
    xDom.triggerVisible();
    igDom.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));

    const countBatches = (siteId: "x" | "instagram") =>
      h.nativeRequests.filter((r) => r.type === "ItemBatch" && r.siteId === siteId).length;
    expect(countBatches("x")).toBeGreaterThanOrEqual(1);
    expect(countBatches("instagram")).toBeGreaterThanOrEqual(1);

    // Direction 1: Revoke X Safari access only; Instagram must stay active and emit a fresh ItemBatch.
    h.setSafariAccess("x", "notGranted");
    await h.bg.bridge.refreshTrackedTabs("tabActivated", { tabId: 901 });
    expect(xRt?.controller.getState().mode).toBe("inert");
    expect(xDom.metrics.activeObservers).toBe(0);
    expect(igRt?.controller.getState().mode).toBe("active");
    expect(igDom.metrics.activeObservers).toBeGreaterThan(0);

    const xBeforeRevoked = countBatches("x");
    const igBeforeFresh = countBatches("instagram");
    xDom.recyclePost(0, "902", "Synthetic X ignored while revoked", 20);
    xDom.triggerMutation();
    xDom.triggerVisible();
    igDom.recyclePost(0, "ig902", "Synthetic IG fresh post while X revoked", 20);
    igDom.triggerMutation();
    igDom.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));
    expect(countBatches("x")).toBe(xBeforeRevoked);
    expect(countBatches("instagram")).toBeGreaterThan(igBeforeFresh);

    const popupIg = await h.openPopup(902, "https://www.instagram.com/");
    expect(popupIg.state?.sites.find((s) => s.siteId === "x")?.status.kind).toBe(
      "needsSafariAccess",
    );
    expect(popupIg.state?.sites.find((s) => s.siteId === "instagram")?.status.kind).toBe("on");

    // Direction 2: Restore X, revoke Instagram only; X must recover and emit a fresh ItemBatch while Instagram stops.
    h.setSafariAccess("x", "granted");
    h.setSafariAccess("instagram", "notGranted");
    xDom.window.dispatch("focus");
    await new Promise((r) => setTimeout(r, 15));
    await h.bg.bridge.refreshTrackedTabs("tabActivated", { tabId: 902 });
    expect(xRt?.controller.getState().mode).toBe("active");
    expect(xDom.metrics.activeObservers).toBeGreaterThan(0);
    expect(igRt?.controller.getState().mode).toBe("inert");
    expect(igDom.metrics.activeObservers).toBe(0);

    const xBeforeFresh = countBatches("x");
    const igBeforeRevoked = countBatches("instagram");
    xDom.recyclePost(0, "903", "Synthetic X fresh post while IG revoked", 20);
    xDom.triggerMutation();
    xDom.triggerVisible();
    igDom.recyclePost(0, "ig903", "Synthetic IG ignored while revoked", 20);
    igDom.triggerMutation();
    igDom.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));
    expect(countBatches("x")).toBeGreaterThan(xBeforeFresh);
    expect(countBatches("instagram")).toBe(igBeforeRevoked);

    const popupX = await h.openPopup(901, "https://x.com/home");
    expect(popupX.state?.sites.find((s) => s.siteId === "x")?.status.kind).toBe("on");
    expect(popupX.state?.sites.find((s) => s.siteId === "instagram")?.status.kind).toBe(
      "needsSafariAccess",
    );

    xRt?.controller.dispose();
    igRt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2 B4: startup activation revalidates stale query, concurrent early batches from B both relay, and popup lookup without tab URL skips route-local denial", async () => {
    // 1. Startup onActivated(B) invalidates stale startup query for A and re-queries live owner -> B batch relays.
    const qStart: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    const bgStart = createFixtureBgHarness(
      "ext-start-reval-050",
      () => new Promise((resolve) => qStart.push(resolve)),
    );
    const bStart = await bgStart.handshake("req-sr-b", "instagram", 912);
    const bStartBatchP = bgStart.send(
      mkFixtureBatch("req-sr-b1", "instagram", "instagram.com", bStart.token),
      bStart.sender,
    );
    bgStart.activate(912, 1);
    // Delayed initial startup query (0) resolves with A -> ignored; early-batch (1) & revalidation (2) confirm B.
    qStart[0]?.([{ id: 911, url: X_FIXTURE_URL, windowId: 1, active: true }]);
    qStart[1]?.([{ id: 912, url: IG_FIXTURE_URL, windowId: 1, active: true }]);
    qStart[2]?.([{ id: 912, url: IG_FIXTURE_URL, windowId: 1, active: true }]);
    expect(((await bStartBatchP) as { kind?: unknown }).kind).toBe("ok");
    expect(bgStart.nativeReqs.some((r) => r.requestId === "req-sr-b1")).toBe(true);

    // 2. Concurrent early batches B1 and B2 from verified foreground Tab B before onActivated(B) both relay.
    let qConcCount = 0;
    const qConc: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    const bgConc = createFixtureBgHarness("ext-conc-050", () => {
      qConcCount += 1;
      if (qConcCount === 1) {
        return Promise.resolve([{ id: 921, url: X_FIXTURE_URL, windowId: 1, active: true }]);
      }
      return new Promise((resolve) => qConc.push(resolve));
    });
    await new Promise((r) => setTimeout(r, 10));
    const bConc = await bgConc.handshake("req-conc-b", "instagram", 922);
    const pB1 = bgConc.send(
      mkFixtureBatch("req-conc-b1", "instagram", "instagram.com", bConc.token),
      bConc.sender,
    );
    const pB2 = bgConc.send(
      mkFixtureBatch("req-conc-b2", "instagram", "instagram.com", bConc.token),
      bConc.sender,
    );
    for (const resolve of qConc) {
      resolve([{ id: 922, url: IG_FIXTURE_URL, windowId: 1, active: true }]);
    }
    expect(((await pB1) as { kind?: unknown }).kind).toBe("ok");
    expect(((await pB2) as { kind?: unknown }).kind).toBe("ok");
    expect(bgConc.nativeReqs.some((r) => r.requestId === "req-conc-b1")).toBe(true);
    expect(bgConc.nativeReqs.some((r) => r.requestId === "req-conc-b2")).toBe(true);

    // 3. Popup initial active-tab lookup omits URL -> sourceUrl is undefined -> route-local denial is skipped.
    const broadcasts: { tabId: number; msg: unknown }[] = [];
    const mkStatus = (requestId: string, kind: "on" | "needsSafariAccess") => ({
      schemaVersion: "1.0.0" as const,
      requiredCapabilities: [] as const,
      requestId,
      type: "GetSiteStatusResponse" as const,
      effectiveRevision: REV_1,
      consentStatus: "current" as const,
      globalFilteringEnabled: true,
      modelReadiness: { kind: "ready" as const },
      waitSettings: DEFAULT_WAIT,
      sites: [{ siteId: "x", status: { kind }, activeQuestions: 1, isNew: false }],
      importedSites: [],
    });
    let statusKind: "on" | "needsSafariAccess" = "on";
    const transport = {
      send: (req: { requestId: string }) =>
        Promise.resolve({
          kind: "ok" as const,
          attempts: 1,
          value: mkStatus(req.requestId, statusKind),
        }),
    };
    const apiNoUrl = { tabs: { query: () => Promise.resolve([{ id: 931, active: true }]) } };
    const bridge = createBackgroundBridgeAdapter({
      instanceId: "bg-popup-nourl-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      api: apiNoUrl,
      transport,
      onBroadcastToTab: (tabId, msg) => {
        broadcasts.push({ tabId, msg });
        return Promise.resolve();
      },
    });
    const popup = createPopupBackgroundController({
      instanceId: "bg-popup-nourl-050",
      expectedExtensionId: "unpolar-ext-test",
      catalog: BUNDLED_SITE_CATALOG,
      api: apiNoUrl,
      transport,
      runner: bridge.runner,
      getTabPluginHealth: bridge.getTabPluginHealth,
      hasTabPluginReport: bridge.hasTabPluginReport,
      bumpTabGen: bridge.bumpTabGen,
      resolveSafariAccess: () => Promise.resolve("notGranted"),
      onSiteStatusResponse: bridge.applyAuthoritativeStatus,
    });
    await bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-nourl-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-nourl",
      },
      { id: "unpolar-ext-test", url: "https://x.com/home", tab: { id: 931 } },
    );
    broadcasts.length = 0;
    statusKind = "needsSafariAccess";
    await popup.handlePopupMessage(
      { type: "PopupGetState", requestId: "req-popup-nourl" },
      { id: "unpolar-ext-test" },
    );
    expect(broadcasts).toHaveLength(0);
  });
});
