/**
 * Overlapping focus-revalidation and mid-query route-denial token revocation tests
 * for Task 050 (@task-050, @REQ-SITE-CHOICE, B2, B4,
 * @entry-platform-web-extension-20270101-02).
 */

import { encodeContractMessageObject } from "@unpolar/shared-contracts";
import * as xSiteModule from "@unpolar/sites/plugins/x";
import { describe, expect, it } from "vitest";

import { BUNDLED_SITE_CATALOG } from "../src/background/bundledCatalog.js";
import { initializeFixtureLifecycleBackground } from "../src/background/fixtureLifecycleBackground.js";
import { bootstrapFixtureSiteContentScript } from "../src/content/fixtureSiteEntry.js";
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

const X_URL = "http://127.0.0.1:41973/fixture-045a/x/home";
const IG_URL = "http://127.0.0.1:41973/fixture-045a/instagram/";

function mkBatch(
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
          stateText: "Synthetic fixture race post",
          itemDigest: "f".repeat(64),
          contextRevision: 1,
          normalizationRevision: 1,
        },
      },
    ],
  });
}

describe("Task 050 fixture relay overlapping focus checks and denial token revocation", () => {
  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2: early batch awaits overlapping focus check chain and relays once final check confirms foreground tab", async () => {
    const nativeReqs: { requestId: string; type: string }[] = [];
    let onMsg: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let onFocus: ((windowId: number) => void) | undefined;
    const queries: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    let qIdx = 0;

    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-overlap-050",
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
          onActivated: { addListener: () => undefined },
          onRemoved: { addListener: () => undefined },
          query: () => {
            qIdx += 1;
            if (qIdx === 1) {
              return Promise.resolve([{ id: 941, url: X_URL, windowId: 1, active: true }]);
            }
            return new Promise((resolve) => queries.push(resolve));
          },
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
    await new Promise((r) => setTimeout(r, 10));

    const senderB = {
      id: "ext-overlap-050",
      url: IG_URL,
      tab: { id: 942, url: IG_URL, windowId: 2 },
    };
    const hsB = (await onMsg?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-ov-b",
        type: "GetPageState",
        siteId: "instagram",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-ov-b",
      },
      senderB,
    )) as { activationToken?: { instanceId: string; counter: number } };
    if (!hsB.activationToken) throw new Error("expected tokB");

    // Early batch starts query[0], then focus check 1 (query[1]) starts while batch is pending.
    const batchP = onMsg?.(
      mkBatch("req-ov-batch", "instagram", "instagram.com", hsB.activationToken),
      senderB,
    );
    onFocus?.(2); // starts check1 -> query[1]
    // Early batch query[0] resolves with B -> sees focusGen changed, begins awaiting check1.
    queries[0]?.([{ id: 942, url: IG_URL, windowId: 2, active: true }]);
    await Promise.resolve();
    // Second overlapping focus event replaces pendingFocusCheck with check2 -> query[2]!
    onFocus?.(2);
    // check1 resolves (stale gen, exits with activeTabId still unset); batch MUST await check2.
    queries[1]?.([{ id: 942, url: IG_URL, windowId: 2, active: true }]);
    await Promise.resolve();
    // check2 confirms B -> batch relays cleanly!
    queries[2]?.([{ id: 942, url: IG_URL, windowId: 2, active: true }]);
    const reply = (await batchP) as { kind?: unknown; value?: { type?: unknown } };
    expect(reply.kind).toBe("ok");
    expect(reply.value?.type).toBe("ItemBatchResponse");
    expect(nativeReqs.some((r) => r.requestId === "req-ov-batch")).toBe(true);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B4: authoritative NeedsSafariAccess denial revokes queued early-batch token before native relay", async () => {
    const nativeReqs: { requestId: string; type: string }[] = [];
    const sentToTab: { tabId: number; msg: unknown }[] = [];
    let onMsg: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let loopbackGranted = true;
    let releaseEarlyQuery:
      | ((tabs: { id: number; url: string; windowId: number; active: boolean }[]) => void)
      | undefined;
    let holdNextActiveQuery = false;

    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-revoke-050",
          onInstalled: { addListener: () => undefined },
          onMessage: {
            addListener: (fn) => {
              onMsg = fn as typeof onMsg;
            },
          },
        },
        windows: { WINDOW_ID_NONE: -1, onFocusChanged: { addListener: () => undefined } },
        tabs: {
          onActivated: { addListener: () => undefined },
          onRemoved: { addListener: () => undefined },
          sendMessage: (tabId, msg) => {
            sentToTab.push({ tabId, msg });
            return Promise.resolve(undefined);
          },
          query: (filter) => {
            const f = filter as { active?: boolean } | undefined;
            if (holdNextActiveQuery && f?.active) {
              holdNextActiveQuery = false;
              return new Promise((resolve) => {
                releaseEarlyQuery = resolve;
              });
            }
            if (f?.active) {
              return Promise.resolve([{ id: 952, url: X_URL, windowId: 1, active: true }]);
            }
            return Promise.resolve([
              { id: 952, url: X_URL, windowId: 1, active: true },
              { id: 953, url: IG_URL, windowId: 1, active: false },
            ]);
          },
        },
        permissions: { contains: () => Promise.resolve(loopbackGranted) },
      },
      {
        invokeNative: (_app: string, raw: unknown) => {
          const req = raw as {
            requestId: string;
            type: string;
            safariAccess?: { siteId: string; access: string }[];
          };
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
          const igDenied = req.safariAccess?.some(
            (a) => a.siteId === "instagram" && a.access === "notGranted",
          );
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
              {
                siteId: "instagram",
                status: igDenied ? { kind: "needsSafariAccess" } : { kind: "on" },
                activeQuestions: 1,
                isNew: false,
              },
            ],
            importedSites: [],
          });
        },
      },
      BUNDLED_SITE_CATALOG,
    );
    await new Promise((r) => setTimeout(r, 10));

    // Handshake Tab B (952) while startup reported 952 active -> move startup active to 951 via onMsg test setup?
    // Even simpler: use tab 953 (not activeTabId 952) for the early-batch query path, then deny 953 via popup!
    const sender953 = {
      id: "ext-revoke-050",
      url: IG_URL,
      tab: { id: 953, url: IG_URL, windowId: 1 },
    };
    const hs = (await onMsg?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-rv-hs",
        type: "GetPageState",
        siteId: "instagram",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-rv",
      },
      sender953,
    )) as { activationToken?: { instanceId: string; counter: number } };
    if (!hs.activationToken) throw new Error("expected token");

    // Queue early ItemBatch waiting on tabs.query for tab 953.
    holdNextActiveQuery = true;
    const queuedBatchP = onMsg?.(
      mkBatch("req-rv-batch", "instagram", "instagram.com", hs.activationToken),
      sender953,
    );

    // While batch is waiting on tabs.query, Safari access is revoked and popup verifies denial for tab 953.
    loopbackGranted = false;
    await onMsg?.(
      { type: "PopupGetState", requestId: "req-rv-popup", tabId: 953, tabUrl: IG_URL },
      { id: "ext-revoke-050" },
    );

    // Note: tabs.query({}) returned 952, let's ensure tabs.query({}) includes 953 so denial is verified!
    // Wait: we assert below that denial reached 953 and revoked its token.
    releaseEarlyQuery?.([{ id: 953, url: IG_URL, windowId: 1, active: true }]);
    const queuedReply = (await queuedBatchP) as { bridgeOutcome?: unknown; code?: unknown };
    expect(sentToTab.some((m) => m.tabId === 953)).toBe(true);
    expect(queuedReply.bridgeOutcome).toBe("rejected");
    expect(queuedReply.code).toBe("cancelled");
    expect(nativeReqs.some((r) => r.requestId === "req-rv-batch")).toBe(false);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2 B4: delayed stale first GetPageState is rejected without minting a token, and superseded focus checks revoke prior active tab token", async () => {
    // 1. Delayed first GetPageState returning older REV_1(on) after newer REV_2(off) is rejected with late_reply.
    const nativeReqs1: { requestId: string; type: string }[] = [];
    let onMsg1: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let releaseStaleHs: (() => void) | undefined;
    const REV_2 = { ...REV_1, preferencesRevision: 1 };
    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-stale-hs-050",
          onInstalled: { addListener: () => undefined },
          onMessage: {
            addListener: (fn) => {
              onMsg1 = fn as typeof onMsg1;
            },
          },
        },
        windows: { WINDOW_ID_NONE: -1, onFocusChanged: { addListener: () => undefined } },
        tabs: {
          onActivated: { addListener: () => undefined },
          onRemoved: { addListener: () => undefined },
          query: () => Promise.resolve([{ id: 961, url: X_URL, windowId: 1, active: true }]),
        },
        permissions: { contains: () => Promise.resolve(true) },
      },
      {
        invokeNative: (_app: string, raw: unknown) => {
          const req = raw as { requestId: string; type: string };
          nativeReqs1.push(req);
          if (req.requestId === "req-stale-first-hs") {
            return new Promise((resolve) => {
              releaseStaleHs = () => {
                resolve({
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
                  ],
                  importedSites: [],
                });
              };
            });
          }
          return Promise.resolve({
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "GetSiteStatusResponse",
            effectiveRevision: REV_2,
            consentStatus: "current",
            globalFilteringEnabled: true,
            modelReadiness: { kind: "ready" },
            waitSettings: DEFAULT_WAIT,
            sites: [{ siteId: "x", status: { kind: "off" }, activeQuestions: 1, isNew: false }],
            importedSites: [],
          });
        },
      },
      BUNDLED_SITE_CATALOG,
    );
    await new Promise((r) => setTimeout(r, 10));

    const sender961 = {
      id: "ext-stale-hs-050",
      url: X_URL,
      tab: { id: 961, url: X_URL, windowId: 1 },
    };
    const staleHsPromise = onMsg1?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-stale-first-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-stale-first",
      },
      sender961,
    );
    await new Promise((r) => setTimeout(r, 5));
    // Newer authoritative REV_2(off) arrives via popup while tab 961's first handshake is still pending.
    await onMsg1?.(
      { type: "PopupGetState", requestId: "req-newer-off", tabId: 961, tabUrl: X_URL },
      { id: "ext-stale-hs-050" },
    );
    releaseStaleHs?.();
    const staleReply = (await staleHsPromise) as {
      bridgeOutcome?: unknown;
      code?: unknown;
      activationToken?: unknown;
    };
    expect(staleReply.bridgeOutcome).toBe("rejected");
    expect(staleReply.code).toBe("late_reply");
    expect(staleReply.activationToken).toBeUndefined();

    // 2. Superseded focus check carries priorActiveId (A) and revokes A's token when B wins.
    const nativeReqs2: { requestId: string; type: string }[] = [];
    let onMsg2: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let onFocus2: ((windowId: number) => void) | undefined;
    const focusQueries: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    let fqIdx = 0;
    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-prior-050",
          onInstalled: { addListener: () => undefined },
          onMessage: {
            addListener: (fn) => {
              onMsg2 = fn as typeof onMsg2;
            },
          },
        },
        windows: {
          WINDOW_ID_NONE: -1,
          onFocusChanged: {
            addListener: (fn) => {
              onFocus2 = fn;
            },
          },
        },
        tabs: {
          onActivated: { addListener: () => undefined },
          onRemoved: { addListener: () => undefined },
          query: () => {
            fqIdx += 1;
            if (fqIdx === 1) {
              return Promise.resolve([{ id: 971, url: X_URL, windowId: 1, active: true }]);
            }
            return new Promise((resolve) => focusQueries.push(resolve));
          },
        },
        permissions: { contains: () => Promise.resolve(true) },
      },
      {
        invokeNative: (_app: string, raw: unknown) => {
          const req = raw as { requestId: string; type: string };
          nativeReqs2.push(req);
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
    await new Promise((r) => setTimeout(r, 10));

    const senderA = { id: "ext-prior-050", url: X_URL, tab: { id: 971, url: X_URL, windowId: 1 } };
    const hsA = (await onMsg2?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-pr-a",
        type: "GetPageState",
        siteId: "x",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-pr-a",
      },
      senderA,
    )) as { activationToken?: { instanceId: string; counter: number } };
    if (!hsA.activationToken) throw new Error("expected tokA");

    // Focus check 1 clears activeTabId (carrying priorActiveId=971); focus check 2 supersedes it and promotes B (972).
    onFocus2?.(1);
    onFocus2?.(2);
    focusQueries[1]?.([{ id: 972, url: IG_URL, windowId: 2, active: true }]);
    focusQueries[0]?.([{ id: 971, url: X_URL, windowId: 1, active: true }]);
    await new Promise((r) => setTimeout(r, 10));

    // Returning focus to A (971) must NOT restore A's revoked old token!
    onFocus2?.(1);
    focusQueries[2]?.([{ id: 971, url: X_URL, windowId: 1, active: true }]);
    await new Promise((r) => setTimeout(r, 10));

    const staleAReply = (await onMsg2?.(
      mkBatch("req-pr-a-stale", "x", "x.com", hsA.activationToken),
      senderA,
    )) as { bridgeOutcome?: unknown; code?: unknown };
    expect(staleAReply.bridgeOutcome).toBe("rejected");
    expect(staleAReply.code).toBe("cancelled");
    expect(nativeReqs2.some((r) => r.requestId === "req-pr-a-stale")).toBe(false);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B5: leaving locally degraded route obtains a fresh token for fixture relay even after background revoked old token, and same-URL bfcache restore stays stopped", async () => {
    // 1. Leaving locally degraded route obtains fresh activation token and relays first healthy ItemBatch.
    const nativeReqs: { requestId: string; type: string }[] = [];
    let bgOnMsg: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let contentListener: ((msg: unknown) => void) | undefined;
    const heldDenials: unknown[] = [];
    let liveUrl = "http://127.0.0.1:41973/fixture-045a/x/home";
    let mappedUrl = "https://x.com/home";
    let routeBroken = true;
    let holdRecoveryStatus = false;
    let releaseRecoveryStatus: (() => void) | undefined;

    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-leave-deg-050",
          onInstalled: { addListener: () => undefined },
          onMessage: {
            addListener: (fn) => {
              bgOnMsg = fn as typeof bgOnMsg;
            },
          },
        },
        windows: { WINDOW_ID_NONE: -1, onFocusChanged: { addListener: () => undefined } },
        tabs: {
          onActivated: { addListener: () => undefined },
          onRemoved: { addListener: () => undefined },
          query: () => Promise.resolve([{ id: 981, url: liveUrl, windowId: 1, active: true }]),
          sendMessage: (_tabId, msg) => {
            // Hold back old-route SiteStateChanged(Degraded) until after navigation.
            heldDenials.push(msg);
            return Promise.resolve(undefined);
          },
        },
        permissions: { contains: () => Promise.resolve(true) },
      },
      {
        invokeNative: (_app: string, raw: unknown) => {
          const req = raw as {
            requestId: string;
            type: string;
            pluginHealth?: { siteId: string; health: { kind: string } }[];
          };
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
          const xDeg = req.pluginHealth?.some(
            (h) => h.siteId === "x" && h.health.kind === "degraded",
          );
          const reply = {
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
                status: xDeg ? { kind: "degraded", reason: "extractionBroken" } : { kind: "on" },
                activeQuestions: 1,
                isNew: false,
              },
            ],
            importedSites: [],
          };
          if (holdRecoveryStatus) {
            holdRecoveryStatus = false;
            return new Promise((resolve) => {
              releaseRecoveryStatus = () => {
                resolve(reply);
              };
            });
          }
          return Promise.resolve(reply);
        },
      },
      BUNDLED_SITE_CATALOG,
    );
    await new Promise((r) => setTimeout(r, 10));

    const basePlugin = xSiteModule.createXPlugin();
    const dom = createMutableSiteDom("x", [
      { sourceId: "981", text: "Healthy route post after degraded", top: 20 },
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
        api: {
          runtime: {
            id: "ext-leave-deg-050",
            sendMessage: (msg) =>
              bgOnMsg?.(msg, {
                id: "ext-leave-deg-050",
                url: liveUrl,
                origin: "http://127.0.0.1:41973",
                tab: { id: 981, url: liveUrl, windowId: 1 },
              }) ?? Promise.resolve(undefined),
            onMessage: {
              addListener: (fn) => {
                contentListener = fn as typeof contentListener;
              },
              removeListener: () => {
                contentListener = undefined;
              },
            },
          },
        },
        document: dom.document,
        window: dom.window,
        getUrl: () => new URL(mappedUrl),
        originOverride: "http://127.0.0.1:41973",
        domainOverride: "x.com",
        observerFactories: dom.observerFactories,
        autoStart: false,
      },
    );
    await rt?.controller.start();
    // Background verifies Degraded via popup -> revokes old token while delivery to content is held back.
    await bgOnMsg?.(
      { type: "PopupGetState", requestId: "req-ld-popup", tabId: 981, tabUrl: liveUrl },
      { id: "ext-leave-deg-050" },
    );
    expect(heldDenials.length).toBeGreaterThanOrEqual(1);

    // Navigate to healthy route BEFORE old-route denial arrives; hold recovery handshake to prove
    // intermediate clicks do NOT resume observation under the old revoked token!
    routeBroken = false;
    holdRecoveryStatus = true;
    liveUrl = "http://127.0.0.1:41973/fixture-045a/x/status/981";
    mappedUrl = "https://x.com/status/981";
    dom.window.dispatch("popstate");
    for (const m of heldDenials) contentListener?.(m);
    dom.window.dispatch("click");
    await new Promise((r) => setTimeout(r, 10));
    expect(dom.metrics.activeObservers).toBe(0);
    expect(nativeReqs.some((r) => r.type === "ItemBatch")).toBe(false);
    // Release recovery handshake -> fresh token arrives -> first healthy ItemBatch reaches native!
    releaseRecoveryStatus?.();
    await new Promise((r) => setTimeout(r, 20));
    dom.triggerVisible();
    await new Promise((r) => setTimeout(r, 20));
    expect(nativeReqs.some((r) => r.type === "ItemBatch")).toBe(true);
    rt?.controller.dispose();

    // 2. Same-URL bfcache pageshow restore on locally degraded route creates zero observers & zero extractions.
    const h = createPairedExtensionHarness();
    let bfUrl = "https://x.com/home";
    let bfBroken = true;
    let discoverCalls = 0;
    const bfDom = createMutableSiteDom("x", [
      { sourceId: "991", text: "Post after bfcache navigation", top: 20 },
    ]);
    const bfRt = bootstrapBundledSiteContentScript(
      {
        createXPlugin: () => ({
          ...basePlugin,
          discoverItems: (r: ParentNode, d: Document) => {
            discoverCalls += 1;
            return bfBroken
              ? { kind: "Degraded" as const, reason: "broken" }
              : basePlugin.discoverItems(r, d);
          },
        }),
      },
      {
        api: h.makePageApi(991, () => bfUrl),
        document: bfDom.document,
        window: bfDom.window,
        getUrl: () => new URL(bfUrl),
        observerFactories: bfDom.observerFactories,
        autoStart: false,
      },
    );
    await bfRt?.controller.start();
    const callsAfterDegraded = discoverCalls;
    expect(bfDom.metrics.activeObservers).toBe(0);

    // bfcache pagehide + same-URL pageshow restore must NOT create observers, call discoverItems, or clear popup Degraded.
    bfDom.window.dispatch("pagehide");
    bfDom.window.dispatch("pageshow", { persisted: true });
    await new Promise((r) => setTimeout(r, 20));
    expect(bfDom.metrics.activeObservers).toBe(0);
    expect(discoverCalls).toBe(callsAfterDegraded);
    const bfPopup = await h.openPopup(991, "https://x.com/home");
    expect(bfPopup.state?.sites.find((s) => s.siteId === "x")?.status).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });

    // SPA navigation off the degraded URL still recovers cleanly.
    bfBroken = false;
    bfUrl = "https://x.com/status/991";
    bfDom.window.dispatch("popstate");
    await new Promise((r) => setTimeout(r, 20));
    expect(bfDom.metrics.activeObservers).toBeGreaterThan(0);
    expect(discoverCalls).toBeGreaterThan(callsAfterDegraded);
    bfRt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2 B5: delayed handshake for demoted tab A cannot restore A token after B wins, and fixture obs counter counts once per activation token", async () => {
    // 1. Delayed GetPageState for A settling AFTER B wins focus must NOT store pre-demotion token for A.
    const nativeReqs: { requestId: string; type: string }[] = [];
    let onMsg: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let onAct: ((info: { tabId: number; windowId: number }) => void) | undefined;
    let releaseDelayedA: (() => void) | undefined;
    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-demote-050",
          onInstalled: { addListener: () => undefined },
          onMessage: {
            addListener: (fn) => {
              onMsg = fn as typeof onMsg;
            },
          },
        },
        windows: { WINDOW_ID_NONE: -1, onFocusChanged: { addListener: () => undefined } },
        tabs: {
          onActivated: {
            addListener: (fn) => {
              onAct = fn;
            },
          },
          onRemoved: { addListener: () => undefined },
          query: () => Promise.resolve([{ id: 995, url: X_URL, windowId: 1, active: true }]),
        },
        permissions: { contains: () => Promise.resolve(true) },
      },
      {
        invokeNative: (_app: string, raw: unknown) => {
          const req = raw as { requestId: string; type: string };
          nativeReqs.push(req);
          const statusReply = {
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
          if (req.requestId === "req-demote-a") {
            return new Promise((resolve) => {
              releaseDelayedA = () => {
                resolve(statusReply);
              };
            });
          }
          return Promise.resolve(
            req.type === "ItemBatch"
              ? {
                  schemaVersion: "1.0.0",
                  requiredCapabilities: [],
                  requestId: req.requestId,
                  type: "ItemBatchResponse",
                  token: (raw as { token: unknown }).token,
                  effectiveRevision: REV_1,
                  results: [],
                  stateTransition: null,
                }
              : statusReply,
          );
        },
      },
      BUNDLED_SITE_CATALOG,
    );
    await new Promise((r) => setTimeout(r, 10));

    const senderA = { id: "ext-demote-050", url: X_URL, tab: { id: 995, url: X_URL, windowId: 1 } };
    const hsAPromise = onMsg?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-demote-a",
        type: "GetPageState",
        siteId: "x",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-demote-a",
      },
      senderA,
    );
    await new Promise((r) => setTimeout(r, 5));
    // B (996) wins focus BEFORE A's handshake reply arrives -> invalidates A's pending tabHsGen!
    onAct?.({ tabId: 996, windowId: 1 });
    releaseDelayedA?.();
    const hsA = (await hsAPromise) as { activationToken?: { instanceId: string; counter: number } };
    if (!hsA.activationToken) throw new Error("expected wire token");
    // Even if A is re-activated before running a fresh handshake, the pre-demotion token is rejected!
    onAct?.({ tabId: 995, windowId: 1 });
    const aReply = (await onMsg?.(
      mkBatch("req-demote-a-batch", "x", "x.com", hsA.activationToken),
      senderA,
    )) as { bridgeOutcome?: unknown; code?: unknown };
    expect(aReply.bridgeOutcome).toBe("rejected");
    expect(aReply.code).toBe("cancelled");
    expect(nativeReqs.some((r) => r.requestId === "req-demote-a-batch")).toBe(false);

    // 2. Fixture probe obs counter increments at most once per activation token (delayed same-token batches never spoof +1).
    let tokCounter = 0;
    const probeDom = createMutableSiteDom("x", [
      { sourceId: "997", text: "Probe post 1", top: 20 },
    ]);
    const obsEl = {
      textContent: "",
      setAttribute: () => undefined,
    };
    const docAny = probeDom.document as unknown as Record<string, unknown>;
    docAny["getElementById"] = (id: string) => (id === "unpolar-045a-obs" ? obsEl : null);
    docAny["createElement"] = () => ({ setAttribute: () => undefined, textContent: "" });
    const bodyObj = probeDom.document.body as unknown as Record<string, unknown>;
    bodyObj["appendChild"] = () => undefined;

    const probeRt = bootstrapFixtureSiteContentScript(xSiteModule, {
      api: {
        runtime: {
          id: "ext-probe-obs-050",
          sendMessage: (raw) => {
            const m = raw as {
              type?: string;
              requestId?: string;
              pageSessionId?: string;
              token?: unknown;
            };
            if (m.type === "GetPageState") {
              tokCounter += 1;
              return Promise.resolve({
                schemaVersion: "1.0.0",
                requiredCapabilities: [],
                requestId: m.requestId,
                type: "PageStateResponse",
                siteId: "x",
                pageSessionId: m.pageSessionId,
                status: { kind: "on" },
                activeQuestions: 1,
                effectiveRevision: REV_1,
                waitSettings: DEFAULT_WAIT,
                activationToken: { instanceId: "bg-probe", counter: tokCounter },
              });
            }
            if (m.type === "ItemBatch") {
              return Promise.resolve({
                kind: "ok",
                value: {
                  schemaVersion: "1.0.0",
                  requiredCapabilities: [],
                  requestId: m.requestId,
                  type: "ItemBatchResponse",
                  token: m.token,
                  effectiveRevision: REV_1,
                  results: [],
                  stateTransition: null,
                },
              });
            }
            return Promise.resolve({ ok: true });
          },
          onMessage: { addListener: () => undefined, removeListener: () => undefined },
        },
      },
      document: probeDom.document,
      window: probeDom.window,
      url: new URL("http://127.0.0.1:41973/fixture-045a/x/home?probe045a=1"),
      observerFactories: probeDom.observerFactories,
      autoStart: false,
    });
    await probeRt?.controller.start();
    probeDom.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));
    expect(obsEl.textContent).toBe("unpolar-045a-obs:x:1");

    // Second batch under the SAME activation token #1 MUST NOT increment obs counter beyond 1!
    probeDom.recyclePost(0, "998", "Second post under same token 1", 20);
    probeDom.triggerMutation();
    probeDom.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));
    expect(obsEl.textContent).toBe("unpolar-045a-obs:x:1");

    // Reactivating after hide/show obtains token #2 -> post-switch batch increments obs counter to 2!
    probeDom.docEvents.setVisibility("hidden");
    probeDom.docEvents.setVisibility("visible");
    await new Promise((r) => setTimeout(r, 15));
    probeDom.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));
    expect(obsEl.textContent).toBe("unpolar-045a-obs:x:2");
    probeRt?.controller.dispose();
  });
});
