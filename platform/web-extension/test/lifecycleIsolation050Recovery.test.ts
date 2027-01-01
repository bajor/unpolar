/**
 * Degraded-route recovery handshake gating, window-switch revocation, and applied-token
 * fixture counter tests for Task 050 (@task-050, @REQ-SITE-CHOICE, B2, B5,
 * @entry-platform-web-extension-20270101-02).
 */

import { encodeContractMessageObject } from "@unpolar/shared-contracts";
import * as instagramSiteModule from "@unpolar/sites/plugins/instagram";
import * as xSiteModule from "@unpolar/sites/plugins/x";
import { describe, expect, it } from "vitest";

import { BUNDLED_SITE_CATALOG } from "../src/background/bundledCatalog.js";
import { initializeFixtureLifecycleBackground } from "../src/background/fixtureLifecycleBackground.js";
import { bootstrapFixtureSiteContentScript } from "../src/content/fixtureSiteEntry.js";
import { bootstrapBundledSiteContentScript } from "../src/content/siteEntry.js";
import {
  SENTINEL_IG,
  SENTINEL_X,
  createMutableSiteDom,
  createRealFixtureBackgroundHarness,
  serializeDiagnosticArg,
} from "./fixtures/lifecycleIsolation050Harness.js";

const REV_1 = {
  preferencesRevision: 0,
  consentRevision: 1,
  filterRevision: 1,
  decisionSettingsRevision: 1,
  modelGeneration: 1,
  importedSiteRevision: 0,
} as const;

const REV_2 = { ...REV_1, preferencesRevision: 1 } as const;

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

describe("Task 050 degraded-route recovery, window-switch revocation, and applied-token fixture probe", () => {
  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B5: On SiteStateChanged during pending degraded-route recovery does not resume with old token, and failed recovery keeps SPA route listeners armed", async () => {
    const basePlugin = xSiteModule.createXPlugin();
    let liveHref = "https://x.com/home";
    let broken = true;
    let tokNum = 0;
    let mode: "ok" | "hold" | "fail" = "ok";
    let releaseHold: (() => void) | undefined;
    let pageStateCalls = 0;
    const batches: unknown[] = [];
    let onMsgListener: ((msg: unknown) => void) | undefined;

    const dom = createMutableSiteDom("x", [
      { sourceId: "1001", text: "Healthy recovery post", top: 20 },
    ]);
    const rt = bootstrapBundledSiteContentScript(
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
        api: {
          runtime: {
            id: "ext-rec-gate-050",
            sendMessage: (raw) => {
              const m = raw as { type?: string; requestId?: string; pageSessionId?: string };
              if (m.type === "ItemBatch") {
                batches.push(m);
                return Promise.resolve({ kind: "ok" });
              }
              if (m.type === "GetPageState") {
                pageStateCalls += 1;
                if (mode === "fail") {
                  return Promise.resolve({
                    bridgeOutcome: "rejected",
                    code: "timeout",
                    field: null,
                    requestId: m.requestId ?? null,
                    retryable: false,
                  });
                }
                const makeReply = (rev: typeof REV_1 | typeof REV_2 = REV_1) => {
                  tokNum += 1;
                  return {
                    schemaVersion: "1.0.0",
                    requiredCapabilities: [],
                    requestId: m.requestId,
                    type: "PageStateResponse",
                    siteId: "x",
                    pageSessionId: m.pageSessionId,
                    status: { kind: "on" },
                    activeQuestions: 1,
                    effectiveRevision: rev,
                    waitSettings: DEFAULT_WAIT,
                    activationToken: { instanceId: "bg-rec", counter: tokNum },
                  };
                };
                if (mode === "hold") {
                  return new Promise((resolve) => {
                    releaseHold = () => {
                      resolve(makeReply(REV_2));
                    };
                  });
                }
                return Promise.resolve(makeReply());
              }
              return Promise.resolve({ ok: true });
            },
            onMessage: {
              addListener: (fn) => {
                onMsgListener = fn as typeof onMsgListener;
              },
              removeListener: () => {
                onMsgListener = undefined;
              },
            },
          },
        },
        document: dom.document,
        window: dom.window,
        getUrl: () => new URL(liveHref),
        observerFactories: dom.observerFactories,
        autoStart: false,
      },
    );

    // 1. Start on broken route -> local Degraded stops observers (no background denial sent).
    await rt?.controller.start();
    expect(dom.metrics.activeObservers).toBe(0);

    // Leave broken route with recovery handshake held; an On SiteStateChanged broadcast arrives
    // carrying REV_2 (reusing old token #1) -> observation MUST stay stopped until recovery replies!
    broken = false;
    mode = "hold";
    liveHref = "https://x.com/status/1001";
    dom.window.dispatch("popstate");
    onMsgListener?.({
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId: "req-on-bcast",
      type: "SiteStateChanged",
      siteId: "x",
      status: { kind: "on" },
      activeQuestions: 1,
      effectiveRevision: REV_2,
      transition: "reClassify",
      waitSettings: DEFAULT_WAIT,
      reSubmitVisibleItems: true,
    });
    await new Promise((r) => setTimeout(r, 15));
    expect(dom.metrics.activeObservers).toBe(0);
    expect(batches).toHaveLength(0);

    // Releasing recovery reply (fresh token #2) resumes observation cleanly and emits under token #2.
    releaseHold?.();
    await new Promise((r) => setTimeout(r, 15));
    expect(dom.metrics.activeObservers).toBeGreaterThan(0);
    dom.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));
    expect(batches).toHaveLength(1);
    rt?.controller.dispose();

    // 2. Failed recovery handshake after leaving locally degraded route keeps route listeners armed
    // for the next SPA navigation without retrying on same-URL clicks.
    liveHref = "https://x.com/home";
    broken = true;
    mode = "ok";
    pageStateCalls = 0;
    const dom2 = createMutableSiteDom("x", [
      { sourceId: "1002", text: "Post after failed recovery", top: 20 },
    ]);
    const rt2 = bootstrapBundledSiteContentScript(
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
        api: {
          runtime: {
            id: "ext-rec-fail-050",
            sendMessage: (raw) => {
              const m = raw as { type?: string; requestId?: string; pageSessionId?: string };
              if (m.type === "GetPageState") {
                pageStateCalls += 1;
                if (mode === "fail") {
                  return Promise.resolve({
                    bridgeOutcome: "rejected",
                    code: "timeout",
                    field: null,
                    requestId: m.requestId ?? null,
                    retryable: false,
                  });
                }
                tokNum += 1;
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
                  activationToken: { instanceId: "bg-rec2", counter: tokNum },
                });
              }
              return Promise.resolve({ ok: true });
            },
            onMessage: { addListener: () => undefined, removeListener: () => undefined },
          },
        },
        document: dom2.document,
        window: dom2.window,
        getUrl: () => new URL(liveHref),
        observerFactories: dom2.observerFactories,
        autoStart: false,
      },
    );
    await rt2?.controller.start();
    expect(dom2.metrics.activeObservers).toBe(0);

    // Leave broken route -> recovery handshake times out (controller becomes inert).
    broken = false;
    mode = "fail";
    liveHref = "https://x.com/status/1002a";
    dom2.window.dispatch("popstate");
    await new Promise((r) => setTimeout(r, 15));
    expect(rt2?.controller.getState().mode).toBe("inert");
    const callsAfterFail = pageStateCalls;

    // Same-URL click must NOT retry!
    dom2.window.dispatch("click");
    await new Promise((r) => setTimeout(r, 15));
    expect(pageStateCalls).toBe(callsAfterFail);

    // Next SPA navigation to a new URL DOES retry and recovers cleanly!
    mode = "ok";
    liveHref = "https://x.com/status/1002b";
    dom2.window.dispatch("popstate");
    await new Promise((r) => setTimeout(r, 15));
    expect(rt2?.controller.getState().mode).toBe("active");
    expect(dom2.metrics.activeObservers).toBeGreaterThan(0);
    rt2?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2 B5: rapid A->B->A window switch revokes A token before queries settle, and fixture obs counter follows controller-applied token on reversed handshakes", async () => {
    // 1. Rapid window switch 1 -> 2 -> 1 before either query settles revokes A's pre-switch token.
    const nativeReqs: { requestId: string; type: string }[] = [];
    let onMsg: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let onFocus: ((windowId: number) => void) | undefined;
    const queries: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    let qCall = 0;
    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-aba-050",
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
            qCall += 1;
            if (qCall === 1) {
              return Promise.resolve([{ id: 1011, url: X_URL, windowId: 1, active: true }]);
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
            sites: [{ siteId: "x", status: { kind: "on" }, activeQuestions: 1, isNew: false }],
            importedSites: [],
          });
        },
      },
      BUNDLED_SITE_CATALOG,
    );
    await new Promise((r) => setTimeout(r, 10));

    const senderA = { id: "ext-aba-050", url: X_URL, tab: { id: 1011, url: X_URL, windowId: 1 } };
    const hsA = (await onMsg?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-aba-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-aba",
      },
      senderA,
    )) as { activationToken?: { instanceId: string; counter: number } };
    if (!hsA.activationToken) throw new Error("expected tokA");

    // Window 1 -> Window 2 -> Window 1 BEFORE either focus query settles!
    onFocus?.(2);
    onFocus?.(1);
    queries[1]?.([{ id: 1011, url: X_URL, windowId: 1, active: true }]);
    queries[0]?.([{ id: 1012, url: X_URL, windowId: 2, active: true }]);
    await new Promise((r) => setTimeout(r, 10));

    const staleBatch = (await onMsg?.(
      encodeContractMessageObject({
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-aba-stale-batch",
        type: "ItemBatch",
        token: hsA.activationToken,
        siteId: "x",
        domain: "x.com",
        expectedEffectiveRevision: REV_1,
        windowSnapshot: {
          token: hsA.activationToken,
          sequence: 1,
          visible: ["x:s1:p:1:1"],
          below: [],
        },
        items: [
          {
            itemId: "x:s1:p:1:1",
            sightingId: "sg-1",
            contentRevision: 1,
            domBindingId: "b-1",
            remainingMs: 4000,
            isVisible: true,
            item: {
              stateText: "Synthetic A->B->A post",
              itemDigest: "a".repeat(64),
              contextRevision: 1,
              normalizationRevision: 1,
            },
          },
        ],
      }),
      senderA,
    )) as { bridgeOutcome?: unknown; code?: unknown };
    expect(staleBatch.bridgeOutcome).toBe("rejected");
    expect(staleBatch.code).toBe("cancelled");
    expect(nativeReqs.some((r) => r.requestId === "req-aba-stale-batch")).toBe(false);

    // 2. Reversed handshake replies with a held ItemBatch response still count against applied token B.
    const probeDom = createMutableSiteDom("x", [
      { sourceId: "1021", text: "Reversed handshake probe post", top: 20 },
    ]);
    const obsEl = { textContent: "", setAttribute: () => undefined };
    const docAny = probeDom.document as unknown as Record<string, unknown>;
    docAny["getElementById"] = (id: string) => (id === "unpolar-045a-obs" ? obsEl : null);
    docAny["createElement"] = () => ({ setAttribute: () => undefined, textContent: "" });
    (probeDom.document.body as unknown as Record<string, unknown>)["appendChild"] = () => undefined;

    let hsCount = 0;
    let releaseHsA: (() => void) | undefined;
    let releaseBatchB: (() => void) | undefined;
    const probeRt = bootstrapFixtureSiteContentScript(xSiteModule, {
      api: {
        runtime: {
          id: "ext-rev-probe-050",
          sendMessage: (raw) => {
            const m = raw as {
              type?: string;
              requestId?: string;
              pageSessionId?: string;
              token?: unknown;
            };
            if (m.type === "GetPageState") {
              hsCount += 1;
              const counter = hsCount;
              const reply = {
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
                activationToken: { instanceId: "bg-revp", counter },
              };
              if (counter === 1) {
                return new Promise((resolve) => {
                  releaseHsA = () => {
                    resolve(reply);
                  };
                });
              }
              return Promise.resolve(reply);
            }
            if (m.type === "ItemBatch") {
              return new Promise((resolve) => {
                releaseBatchB = () => {
                  resolve({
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
                };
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

    // Handshake A (token 1) starts and is held; hide+show supersedes A with Handshake B (token 2) which activates first!
    const pHsA = probeRt?.controller.start();
    probeDom.docEvents.setVisibility("hidden");
    probeDom.docEvents.setVisibility("visible");
    await new Promise((r) => setTimeout(r, 15));
    probeDom.triggerVisible();
    await new Promise((r) => setTimeout(r, 10));
    // Delayed Handshake A reply arrives BEFORE B's held ItemBatch response resolves!
    releaseHsA?.();
    await pHsA;
    releaseBatchB?.();
    await new Promise((r) => setTimeout(r, 15));
    expect(obsEl.textContent).toBe("unpolar-045a-obs:x:1");
    probeRt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B2 B4 B5 A2: recovery context-invalidation settles inert, unpromoted window candidate is revoked on switch, and 020a fixture isolates bidirectional site access and logs zero raw text", async () => {
    // 1. Synchronous Extension context invalidated inside updateActivationToken settles inert without TypeError.
    const basePlugin = xSiteModule.createXPlugin();
    let liveHref = "https://x.com/home";
    let broken = true;
    let throwInvalidOnHealth = false;
    let tokSeq = 0;
    const domInv = createMutableSiteDom("x", [
      { sourceId: "1031", text: "Post triggering invalidation on recovery", top: 20 },
    ]);
    const rtInv = bootstrapBundledSiteContentScript(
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
        api: {
          runtime: {
            id: "ext-sync-inv-050",
            sendMessage: (raw) => {
              const m = raw as { type?: string; requestId?: string; pageSessionId?: string };
              if (m.type === "ReportPluginHealth" && throwInvalidOnHealth) {
                throw new Error("Extension context invalidated.");
              }
              if (m.type === "GetPageState") {
                tokSeq += 1;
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
                  activationToken: { instanceId: "bg-inv", counter: tokSeq },
                });
              }
              return Promise.resolve({ ok: true });
            },
            onMessage: { addListener: () => undefined, removeListener: () => undefined },
          },
        },
        document: domInv.document,
        window: domInv.window,
        getUrl: () => new URL(liveHref),
        observerFactories: domInv.observerFactories,
        autoStart: false,
      },
    );
    await rtInv?.controller.start();
    // Leave broken route so recovery calls updateActivationToken on same REV_1 -> synchronous throw inside startSession!
    broken = false;
    throwInvalidOnHealth = true;
    liveHref = "https://x.com/status/1031";
    rtInv?.recheckRoute(new URL(liveHref));
    await new Promise((r) => setTimeout(r, 15));
    expect(rtInv?.controller.getState().mode).toBe("inert");
    expect(domInv.metrics.activeObservers).toBe(0);
    rtInv?.controller.dispose();

    // 2. Unpromoted candidate token cached in Window 2 before Window 2's query settles is revoked on 2 -> 1 -> 2.
    const nativeReqs2: { requestId: string; type: string }[] = [];
    let onMsg2: ((msg: unknown, sender: unknown) => Promise<unknown> | undefined) | undefined;
    let onFocus2: ((windowId: number) => void) | undefined;
    const wQueries: ((
      tabs: { id: number; url: string; windowId: number; active: boolean }[],
    ) => void)[] = [];
    let wqCall = 0;
    initializeFixtureLifecycleBackground(
      {
        runtime: {
          id: "ext-cand-win-050",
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
            wqCall += 1;
            if (wqCall === 1) {
              return Promise.resolve([{ id: 1041, url: X_URL, windowId: 1, active: true }]);
            }
            return new Promise((resolve) => wQueries.push(resolve));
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
            sites: [{ siteId: "x", status: { kind: "on" }, activeQuestions: 1, isNew: false }],
            importedSites: [],
          });
        },
      },
      BUNDLED_SITE_CATALOG,
    );
    await new Promise((r) => setTimeout(r, 10));

    // Switch to Window 2 (query[0] pending); Tab B (1042, win 2) caches candidate token BEFORE query[0] resolves.
    onFocus2?.(2);
    const senderB2 = {
      id: "ext-cand-win-050",
      url: X_URL,
      tab: { id: 1042, url: X_URL, windowId: 2 },
    };
    const hsB2 = (await onMsg2?.(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-cand-b2",
        type: "GetPageState",
        siteId: "x",
        origin: "http://127.0.0.1:41973",
        pageSessionId: "sess-cand-b2",
      },
      senderB2,
    )) as { activationToken?: { instanceId: string; counter: number } };
    if (!hsB2.activationToken) throw new Error("expected B2 candidate token");

    // Leave Window 2 -> Window 1 -> return to Window 2; Window 2's candidate token MUST have been revoked!
    onFocus2?.(1);
    onFocus2?.(2);
    wQueries[2]?.([{ id: 1042, url: X_URL, windowId: 2, active: true }]);
    await new Promise((r) => setTimeout(r, 10));
    const b2Reply = (await onMsg2?.(
      encodeContractMessageObject({
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-cand-b2-batch",
        type: "ItemBatch",
        token: hsB2.activationToken,
        siteId: "x",
        domain: "x.com",
        expectedEffectiveRevision: REV_1,
        windowSnapshot: {
          token: hsB2.activationToken,
          sequence: 1,
          visible: ["x:s1:p:1:1"],
          below: [],
        },
        items: [
          {
            itemId: "x:s1:p:1:1",
            sightingId: "sg-1",
            contentRevision: 1,
            domBindingId: "b-1",
            remainingMs: 4000,
            isVisible: true,
            item: {
              stateText: "Synthetic B2 candidate post",
              itemDigest: "b".repeat(64),
              contextRevision: 1,
              normalizationRevision: 1,
            },
          },
        ],
      }),
      senderB2,
    )) as { bridgeOutcome?: unknown; code?: unknown };
    expect(b2Reply.bridgeOutcome).toBe("rejected");
    expect(b2Reply.code).toBe("cancelled");
    expect(nativeReqs2.some((r) => r.requestId === "req-cand-b2-batch")).toBe(false);

    // 3. Bidirectional 020a site-specific permission revocation + A2 console capture through real 020a relay.
    const capturedLogs: string[] = [];
    const orig = {
      log: console.log,
      warn: console.warn,
      error: console.error,
      info: console.info,
      debug: console.debug,
    };
    const sink = (...args: unknown[]) => {
      capturedLogs.push(args.map(serializeDiagnosticArg).join(" "));
    };
    console.log = sink;
    console.warn = sink;
    console.error = sink;
    console.info = sink;
    console.debug = sink;
    try {
      const real = createRealFixtureBackgroundHarness();
      const xFixUrl = "http://127.0.0.1:41973/fixture-045a/x/home";
      const igFixUrl = "http://127.0.0.1:41973/fixture-045a/instagram/";
      const xDom = createMutableSiteDom("x", [{ sourceId: "1051", text: SENTINEL_X, top: 20 }]);
      const igDom = createMutableSiteDom("instagram", [
        { sourceId: "ig1051", text: SENTINEL_IG, top: 20 },
      ]);
      const xRt = bootstrapFixtureSiteContentScript(xSiteModule, {
        api: real.makeTabApi(1051, xFixUrl),
        document: xDom.document,
        window: xDom.window,
        url: new URL(xFixUrl),
        observerFactories: xDom.observerFactories,
        autoStart: false,
      });
      const igRt = bootstrapFixtureSiteContentScript(instagramSiteModule, {
        api: real.makeTabApi(1052, igFixUrl),
        document: igDom.document,
        window: igDom.window,
        url: new URL(igFixUrl),
        observerFactories: igDom.observerFactories,
        autoStart: false,
      });
      const batchCount = (siteId: "x" | "instagram") =>
        real.nativeRequests.filter((r) => r.type === "ItemBatch" && r.siteId === siteId).length;

      real.activateTab(1051, xFixUrl);
      await xRt?.controller.start();
      xDom.triggerVisible();
      await new Promise((r) => setTimeout(r, 15));
      expect(batchCount("x")).toBeGreaterThanOrEqual(1);

      real.activateTab(1052, igFixUrl);
      await igRt?.controller.start();
      igDom.triggerVisible();
      await new Promise((r) => setTimeout(r, 15));
      expect(batchCount("instagram")).toBeGreaterThanOrEqual(1);

      // Direction 1: Revoke X only -> X stops with switch ON, Instagram completes fresh 020a ItemBatch!
      real.setSiteAccess("x", false);
      real.activateTab(1051, xFixUrl);
      await new Promise((r) => setTimeout(r, 15));
      expect(xRt?.controller.getState().mode).toBe("inert");
      const popXRev = await real.openPopup(1051, xFixUrl);
      expect(popXRev.state?.sites.find((s) => s.siteId === "x")?.status.kind).toBe(
        "needsSafariAccess",
      );
      expect(popXRev.doc.getElementById("switch-site-x")?.checked).toBe(true);
      expect(popXRev.state?.sites.find((s) => s.siteId === "instagram")?.status.kind).toBe("on");

      const igBefore = batchCount("instagram");
      real.activateTab(1052, igFixUrl);
      igDom.window.dispatch("focus");
      await new Promise((r) => setTimeout(r, 15));
      igDom.recyclePost(0, "ig1052", `${SENTINEL_IG}_FRESH`, 20);
      igDom.triggerMutation();
      igDom.triggerVisible();
      await new Promise((r) => setTimeout(r, 15));
      expect(batchCount("instagram")).toBeGreaterThan(igBefore);

      // Direction 2: Restore X, revoke Instagram only -> Instagram stops with switch ON, X completes fresh 020a ItemBatch!
      real.setSiteAccess("x", true);
      real.setSiteAccess("instagram", false);
      real.activateTab(1052, igFixUrl);
      await new Promise((r) => setTimeout(r, 15));
      expect(igRt?.controller.getState().mode).toBe("inert");
      const popIgRev = await real.openPopup(1052, igFixUrl);
      expect(popIgRev.state?.sites.find((s) => s.siteId === "instagram")?.status.kind).toBe(
        "needsSafariAccess",
      );
      expect(popIgRev.doc.getElementById("switch-site-instagram")?.checked).toBe(true);
      expect(popIgRev.state?.sites.find((s) => s.siteId === "x")?.status.kind).toBe("on");

      const xBefore = batchCount("x");
      real.activateTab(1051, xFixUrl);
      xDom.window.dispatch("focus");
      await new Promise((r) => setTimeout(r, 15));
      xDom.recyclePost(0, "1052", `${SENTINEL_X}_FRESH`, 20);
      xDom.triggerMutation();
      xDom.triggerVisible();
      await new Promise((r) => setTimeout(r, 15));
      expect(batchCount("x")).toBeGreaterThan(xBefore);

      const joinedLogs = capturedLogs.join("\n");
      expect(joinedLogs).not.toContain(SENTINEL_X);
      expect(joinedLogs).not.toContain(SENTINEL_IG);
      xRt?.controller.dispose();
      igRt?.controller.dispose();
    } finally {
      console.log = orig.log;
      console.warn = orig.warn;
      console.error = orig.error;
      console.info = orig.info;
      console.debug = orig.debug;
    }
  });
});
