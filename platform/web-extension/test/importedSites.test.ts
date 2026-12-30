/**
 * Behavioral, isolation, and performance-host tests for Task 082a (`082a-bdd` B1–B8, A1–A5,
 * ADR-0098): imported declarative site documents running through the pinned engine,
 * `scripting.registerContentScripts`, popup Allow exact-origin permission requests,
 * inert removed bundled defaults, BUDGET-04 parity with X, and cross-site isolation.
 */

import {
  type ItemBatchRequestMessage,
  createSiteDocumentPluginFromJson,
  createValidatedHostPublicSuffixResolver,
} from "@unpolar/content-filtering/Composition";
import {
  type ImportedSiteWireEntry,
  type NativeRequestMessage,
  type NativeResponseMessage,
  type PluginHealth,
  type SafariAccessState,
  type SiteStatus,
  decodeControlNativeResponseObject,
} from "@unpolar/shared-contracts";
import * as xPluginModule from "@unpolar/sites/plugins/x";
import { describe, expect, it } from "vitest";

import { createSafariNativeTransportWithDecoder } from "../src/background/batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { BUNDLED_SITE_CATALOG } from "../src/background/bundledCatalog.js";
import { createPopupBackgroundController } from "../src/background/popupController.js";
import type { ExtensionRegisteredContentScript, SafariExtensionApi } from "../src/browserApi.js";
import { bootstrapImportedSiteContentScript } from "../src/content/importedSiteEntry.js";
import { bootstrapBundledSiteContentScript } from "../src/content/siteEntry.js";
import { initializeExtensionPopup } from "../src/popup/index.js";
import { isPopupRequest } from "../src/popupProtocol.js";
import {
  buildBrokenXDom,
  buildFixtureDom,
  buildSupportedXDom,
} from "./fixtures/bundledSitesDomHarness.js";
import { TestDocument, loadLocaleI18n } from "./fixtures/popupTestHarness.js";

const FORUM_SITE_ID = `imported-${"a".repeat(64)}`;
const FORUM_PATTERN = "https://forum.example.com/*";
const FORUM_URL = new URL("https://forum.example.com/feed");
const FORUM_DOC_JSON = JSON.stringify({
  format: 1,
  name: "Example Forum",
  matches: [FORUM_PATTERN],
  items: [{ container: "article.post", text: [".post-body"] }],
});

const REPLACEMENT_X_SITE_ID = `imported-${"b".repeat(64)}`;
const REPLACEMENT_X_DOC_JSON = JSON.stringify({
  format: 1,
  name: "Custom X",
  matches: ["https://x.com/*"],
  items: [{ container: "article", text: ['div[data-testid="tweetText"]'] }],
});

const DEFAULT_WAIT = {
  timeoutMs: 5000,
  lateDecisionAction: "keepVisibleCacheOnly",
  windowItems: 10,
  lookaheadItems: 3,
  maxVisibleItems: 8,
  classificationCapPerMinute: 60,
  cacheEntries: 2000,
} as const;

function buildForumDom(postTexts: readonly string[]) {
  return buildFixtureDom((el, txt) =>
    el(
      "body",
      {},
      el(
        "main",
        {},
        ...postTexts.map((body, idx) =>
          el(
            "article",
            { class: "post", "data-item-id": `forum-post-${String(idx + 1)}` },
            el("p", { class: "post-body" }, txt(body)),
          ),
        ),
      ),
    ),
  );
}

function createImportedRuntimeHarness(
  opts: {
    readonly importedDocs?: readonly ImportedSiteWireEntry[];
    readonly removedBundledIds?: readonly string[];
    readonly grantedOrigins?: Set<string>;
    readonly grantOnRequest?: boolean;
    readonly storedChoices?: Record<string, boolean>;
    readonly globalEnabled?: boolean;
  } = {},
) {
  const importedDocs = [...(opts.importedDocs ?? [])];
  const removedBundled = new Set<string>(opts.removedBundledIds ?? []);
  const grantedOrigins = opts.grantedOrigins ?? new Set<string>();
  const storedChoices = new Map<string, boolean>(Object.entries(opts.storedChoices ?? {}));
  let globalEnabled = opts.globalEnabled ?? true;
  let prefRev = 0;
  let importedRev = importedDocs.length > 0 || removedBundled.size > 0 ? 1 : 0;
  const requestedOriginCalls: (readonly string[])[] = [];
  const registeredScripts = new Map<string, ExtensionRegisteredContentScript>();
  const broadcastsByTab = new Map<number, Readonly<Record<string, unknown>>[]>();

  const api: SafariExtensionApi = {
    i18n: loadLocaleI18n("en"),
    runtime: { id: "ext-082a" },
    permissions: {
      contains: ({ origins }) =>
        Promise.resolve((origins ?? []).every((o) => grantedOrigins.has(o))),
      request: ({ origins }) => {
        const list = [...(origins ?? [])];
        requestedOriginCalls.push(list);
        if (opts.grantOnRequest === true) {
          for (const o of list) grantedOrigins.add(o);
          return Promise.resolve(true);
        }
        return Promise.resolve(false);
      },
    },
    scripting: {
      getRegisteredContentScripts: () => Promise.resolve([...registeredScripts.values()]),
      registerContentScripts: (scripts) => {
        for (const s of scripts) registeredScripts.set(s.id, s);
        return Promise.resolve();
      },
      unregisterContentScripts: (filter) => {
        for (const id of filter?.ids ?? []) registeredScripts.delete(id);
        return Promise.resolve();
      },
    },
  };

  const evaluateStatus = (
    siteId: string,
    access: SafariAccessState,
    health: PluginHealth,
  ): SiteStatus => {
    if (!globalEnabled) return { kind: "paused", reason: "filteringOff" };
    if (storedChoices.get(siteId) === false) return { kind: "off" };
    if (access === "notGranted") return { kind: "needsSafariAccess" };
    if (health.kind === "degraded") return { kind: "degraded", reason: health.reason };
    return { kind: "on" };
  };

  const transport = createSafariNativeTransportWithDecoder(
    decodeControlNativeResponseObject,
    undefined,
    {
      invokeNative: (_app, rawMsg) => {
        const msg = rawMsg as NativeRequestMessage;
        if (msg.type === "GetSiteStatus") {
          const accessById = new Map(msg.safariAccess.map((e) => [e.siteId, e.access] as const));
          const healthById = new Map(msg.pluginHealth.map((e) => [e.siteId, e.health] as const));
          const activeBundled = BUNDLED_SITE_CATALOG.sites.filter(
            (s) => !removedBundled.has(s.siteId),
          );
          const sites = [
            ...activeBundled.map((s) => ({
              siteId: s.siteId,
              status: evaluateStatus(
                s.siteId,
                accessById.get(s.siteId) ?? "granted",
                healthById.get(s.siteId) ?? { kind: "ok" },
              ),
              activeQuestions: 1,
              isNew: false,
            })),
            ...importedDocs.map((d) => ({
              siteId: d.siteId,
              status: evaluateStatus(
                d.siteId,
                accessById.get(d.siteId) ?? "notGranted",
                healthById.get(d.siteId) ?? { kind: "ok" },
              ),
              activeQuestions: 1,
              isNew: false,
            })),
          ];
          const reply: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: msg.requestId,
            type: "GetSiteStatusResponse",
            effectiveRevision: {
              preferencesRevision: prefRev,
              consentRevision: 1,
              filterRevision: 1,
              decisionSettingsRevision: 0,
              modelGeneration: 0,
              importedSiteRevision: importedRev,
            },
            consentStatus: "current",
            globalFilteringEnabled: globalEnabled,
            modelReadiness: { kind: "ready" },
            waitSettings: DEFAULT_WAIT,
            sites,
            importedSites: importedDocs,
          };
          return Promise.resolve(reply);
        }
        if (msg.type === "SetSiteFiltering") {
          storedChoices.set(msg.siteId, msg.enabled);
          prefRev += 1;
          return Promise.resolve({
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: msg.requestId,
            type: "SetFilteringResponse",
            committed: true,
            effectiveRevision: {
              preferencesRevision: prefRev,
              consentRevision: 1,
              filterRevision: 1,
              decisionSettingsRevision: 0,
              modelGeneration: 0,
              importedSiteRevision: importedRev,
            },
            conflictReason: null,
          });
        }
        if (msg.type === "SetFiltering") {
          globalEnabled = msg.enabled;
          prefRev += 1;
          return Promise.resolve({
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: msg.requestId,
            type: "SetFilteringResponse",
            committed: true,
            effectiveRevision: {
              preferencesRevision: prefRev,
              consentRevision: 1,
              filterRevision: 1,
              decisionSettingsRevision: 0,
              modelGeneration: 0,
              importedSiteRevision: importedRev,
            },
            conflictReason: null,
          });
        }
        return Promise.resolve({
          schemaVersion: "1.0.0",
          requiredCapabilities: [],
          requestId: msg.requestId,
          type: "MarkSeenAck",
          markedSiteIds: msg.type === "MarkSeen" ? msg.siteIds : [],
        });
      },
    },
  );

  const bridge = createBackgroundBridgeAdapter({
    transport,
    instanceId: "bg-082a",
    expectedExtensionId: "ext-082a",
    catalog: BUNDLED_SITE_CATALOG,
    api,
    onBroadcastToTab: (tabId, wire) => {
      const list = broadcastsByTab.get(tabId) ?? [];
      list.push(wire);
      broadcastsByTab.set(tabId, list);
      return Promise.resolve();
    },
  });

  const popupBg = createPopupBackgroundController({
    transport,
    instanceId: "bg-082a",
    expectedExtensionId: "ext-082a",
    api,
    catalog: BUNDLED_SITE_CATALOG,
    runner: bridge.runner,
    getTabPluginHealth: (t, s) => bridge.getTabPluginHealth(t, s),
    getImportedSites: () => bridge.getImportedSites(),
    hasTabPluginReport: (t, s) => bridge.hasTabPluginReport(t, s),
    onSiteStatusResponse: (r, o) => bridge.applyAuthoritativeStatus(r, o),
  });

  const routePopup = (req: unknown) =>
    isPopupRequest(req)
      ? popupBg.handlePopupMessage(req, { id: "ext-082a" })
      : Promise.resolve(undefined);

  return {
    api,
    bridge,
    popupBg,
    routePopup,
    grantedOrigins,
    requestedOriginCalls,
    registeredScripts,
    broadcastsByTab,
    setSiteChoice(siteId: string, enabled: boolean) {
      storedChoices.set(siteId, enabled);
      prefRev += 1;
    },
    setGlobalEnabled(enabled: boolean) {
      globalEnabled = enabled;
      prefRev += 1;
    },
    removeBundled(siteId: string) {
      removedBundled.add(siteId);
      importedRev += 1;
    },
    addImported(doc: ImportedSiteWireEntry) {
      importedDocs.push(doc);
      importedRev += 1;
    },
  };
}

describe("Task 082a: Imported site-document engine host and isolation (082a-bdd)", () => {
  it("@task-082a @REQ-IMPORTED-SITES @REQ-SITE-CHOICE @entry-platform-web-extension-20261230-03 @entry-perf-20261230-03 B4 B6: popup Allow and switch toggle request exact document patterns, register on grant with persistAcrossSessions, and unregister on Off", async () => {
    const forumEntry: ImportedSiteWireEntry = {
      siteId: FORUM_SITE_ID,
      name: "Example Forum",
      matches: [FORUM_PATTERN],
      domains: ["example.com"],
      format: 1,
      documentJson: FORUM_DOC_JSON,
    };

    // Declined permission leaves site NeedsSafariAccess with switch On and 0 registered scripts.
    const declined = createImportedRuntimeHarness({
      importedDocs: [forumEntry],
      grantOnRequest: false,
    });
    const declinedDoc = new TestDocument();
    const declinedPopup = await initializeExtensionPopup(
      declinedDoc as unknown as Document,
      declined.api,
      { sendMessage: (req) => declined.routePopup(req) as never, tabUrl: FORUM_URL.href },
    );
    const allowBtn = declinedDoc.querySelector(`[data-allow-site="${FORUM_SITE_ID}"]`);
    expect(allowBtn).not.toBeNull();
    expect(declined.registeredScripts.size).toBe(0);

    const grantedFlag = await declinedPopup.requestSiteAccess(FORUM_SITE_ID, [FORUM_PATTERN]);
    expect(grantedFlag).toBe(false);
    expect(declined.requestedOriginCalls).toEqual([[FORUM_PATTERN]]);
    expect(declined.registeredScripts.size).toBe(0);
    const declinedSite = declinedPopup
      .getCurrentState()
      ?.sites.find((s) => s.siteId === FORUM_SITE_ID);
    expect(declinedSite?.status).toEqual({ kind: "needsSafariAccess" });

    // Granted permission requests exact patterns only and registers content-imported.js with persistAcrossSessions.
    const granted = createImportedRuntimeHarness({
      importedDocs: [forumEntry],
      grantOnRequest: true,
    });
    const grantedDoc = new TestDocument();
    const grantedPopup = await initializeExtensionPopup(
      grantedDoc as unknown as Document,
      granted.api,
      { sendMessage: (req) => granted.routePopup(req) as never, tabUrl: FORUM_URL.href },
    );
    const okGrant = await grantedPopup.requestSiteAccess(FORUM_SITE_ID, [FORUM_PATTERN]);
    expect(okGrant).toBe(true);
    expect(granted.requestedOriginCalls).toEqual([[FORUM_PATTERN]]);
    expect(granted.requestedOriginCalls.flat()).not.toContain("https://*/*");
    const reg = granted.registeredScripts.get(`unpolar-imp-${FORUM_SITE_ID}`);
    expect(reg?.matches).toEqual([FORUM_PATTERN]);
    expect(reg?.js).toEqual(["content-imported.js"]);
    expect(reg?.persistAcrossSessions).toBe(true);

    // Turning imported site Off unregisters content-imported.js (B2/B6).
    await grantedPopup.toggleSite(FORUM_SITE_ID, false);
    expect(granted.registeredScripts.size).toBe(0);
  });

  it("@task-082a @REQ-IMPORTED-SITES @REQ-REVEAL-PRECEDENCE @REQ-USER-FILTERS B1 B3 B7: imported site runs through same host with identical BUDGET-04 bounded text as bundled X and isolated siteId/domain", async () => {
    const sharedPostText = "Exact same post text with Polish diacritics: żółć i ąęśźń.";
    const forumEntry: ImportedSiteWireEntry = {
      siteId: FORUM_SITE_ID,
      name: "Example Forum",
      matches: [FORUM_PATTERN],
      domains: ["example.com"],
      format: 1,
      documentJson: FORUM_DOC_JSON,
    };
    const harness = createImportedRuntimeHarness({
      importedDocs: [forumEntry],
      grantedOrigins: new Set([FORUM_PATTERN, "https://x.com/*"]),
    });
    // Seed background's ephemeral importedSites map via popup status check.
    await harness.routePopup({ type: "PopupGetState", requestId: "req-seed-b1" });

    const forumDom = buildForumDom([sharedPostText]);
    const forumBatches: ItemBatchRequestMessage[] = [];
    const forumSender = {
      id: "ext-082a",
      origin: FORUM_URL.origin,
      url: FORUM_URL.href,
      tab: { id: 101, url: FORUM_URL.href },
    };
    const forumRuntime = await bootstrapImportedSiteContentScript({
      api: {
        runtime: {
          sendMessage: (m) => harness.bridge.handleContentMessage(m, forumSender),
        },
      },
      document: forumDom.document,
      url: FORUM_URL,
      observerFactories: forumDom.observerFactories,
      sendItemBatch: (b) => {
        forumBatches.push(b);
      },
      autoStart: false,
    });
    expect(forumRuntime).not.toBeNull();
    if (!forumRuntime) return;
    await forumRuntime.controller.start();
    forumDom.triggerVisible();
    expect(forumBatches).toHaveLength(1);
    expect(forumBatches[0]?.siteId).toBe(FORUM_SITE_ID);
    expect(forumBatches[0]?.domain).toBe("example.com");

    // Extract identical text via bundled X plugin through the exact same host (B3 BUDGET-04 parity).
    const xDom = buildFixtureDom((el, txt) =>
      el(
        "body",
        {},
        el(
          "main",
          {},
          el(
            "article",
            { "data-testid": "tweet" },
            el("a", { href: "/alice/status/12345" }, txt("1m")),
            el("div", { "data-testid": "tweetText" }, txt(sharedPostText)),
          ),
        ),
      ),
    );
    const xBatches: ItemBatchRequestMessage[] = [];
    const xUrl = new URL("https://x.com/home");
    const xSender = {
      id: "ext-082a",
      origin: xUrl.origin,
      url: xUrl.href,
      tab: { id: 102, url: xUrl.href },
    };
    const xRuntime = bootstrapBundledSiteContentScript(xPluginModule, {
      api: {
        runtime: {
          sendMessage: (m) => harness.bridge.handleContentMessage(m, xSender),
        },
      },
      document: xDom.document,
      url: xUrl,
      observerFactories: xDom.observerFactories,
      sendItemBatch: (b) => {
        xBatches.push(b);
      },
      autoStart: false,
    });
    expect(xRuntime).not.toBeNull();
    if (!xRuntime) return;
    await xRuntime.controller.start();
    xDom.triggerVisible();
    expect(xBatches).toHaveLength(1);
    expect(xBatches[0]?.siteId).toBe("x");
    expect(xBatches[0]?.domain).toBe("x.com");
    expect(forumBatches[0]?.items[0]?.item.stateText).toBe(xBatches[0]?.items[0]?.item.stateText);
    expect(forumBatches[0]?.items[0]?.item.itemDigest).toBe(xBatches[0]?.items[0]?.item.itemDigest);
  });

  it("@task-082a @REQ-IMPORTED-SITES @REQ-SITE-CHOICE B5 B8: degraded imported site isolates X, broken X isolates imported site, and removed bundled X stays strictly inert while custom x.com import runs", async () => {
    const forumEntry: ImportedSiteWireEntry = {
      siteId: FORUM_SITE_ID,
      name: "Example Forum",
      matches: [FORUM_PATTERN],
      domains: ["example.com"],
      format: 1,
      documentJson: FORUM_DOC_JSON,
    };
    const harness = createImportedRuntimeHarness({
      importedDocs: [forumEntry],
      grantedOrigins: new Set([FORUM_PATTERN, "https://x.com/*"]),
    });
    await harness.routePopup({ type: "PopupGetState", requestId: "req-seed-b5" });

    // B5: Broken forum page reports Degraded while healthy X keeps extracting.
    const brokenForumDom = buildFixtureDom((el, txt) =>
      el("body", {}, el("main", {}, el("div", {}, txt("Unmatched forum markup")))),
    );
    const forumSender = {
      id: "ext-082a",
      origin: FORUM_URL.origin,
      url: FORUM_URL.href,
      tab: { id: 201, url: FORUM_URL.href },
    };
    const brokenForumRt = await bootstrapImportedSiteContentScript({
      api: {
        runtime: { sendMessage: (m) => harness.bridge.handleContentMessage(m, forumSender) },
      },
      document: brokenForumDom.document,
      url: FORUM_URL,
      observerFactories: brokenForumDom.observerFactories,
      autoStart: false,
    });
    expect(brokenForumRt).not.toBeNull();
    if (!brokenForumRt) return;
    await brokenForumRt.controller.start();
    expect(harness.bridge.getTabPluginHealth(201, FORUM_SITE_ID)).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });

    const healthyXDom = buildSupportedXDom();
    const xUrl = new URL("https://x.com/home");
    const xSender = {
      id: "ext-082a",
      origin: xUrl.origin,
      url: xUrl.href,
      tab: { id: 202, url: xUrl.href },
    };
    const xBatches: ItemBatchRequestMessage[] = [];
    const healthyXRt = bootstrapBundledSiteContentScript(xPluginModule, {
      api: {
        runtime: { sendMessage: (m) => harness.bridge.handleContentMessage(m, xSender) },
      },
      document: healthyXDom.document,
      url: xUrl,
      observerFactories: healthyXDom.observerFactories,
      sendItemBatch: (b) => {
        xBatches.push(b);
      },
      autoStart: false,
    });
    expect(healthyXRt).not.toBeNull();
    if (!healthyXRt) return;
    await healthyXRt.controller.start();
    healthyXDom.triggerVisible();
    expect(xBatches.length).toBeGreaterThan(0);

    // Reverse B5: broken X page reports Degraded without impacting healthy forum.
    const brokenXDom = buildBrokenXDom();
    const brokenXSender = {
      id: "ext-082a",
      origin: xUrl.origin,
      url: xUrl.href,
      tab: { id: 203, url: xUrl.href },
    };
    const brokenXRt = bootstrapBundledSiteContentScript(xPluginModule, {
      api: {
        runtime: { sendMessage: (m) => harness.bridge.handleContentMessage(m, brokenXSender) },
      },
      document: brokenXDom.document,
      url: xUrl,
      observerFactories: brokenXDom.observerFactories,
      autoStart: false,
    });
    expect(brokenXRt).not.toBeNull();
    if (!brokenXRt) return;
    await brokenXRt.controller.start();
    expect(harness.bridge.getTabPluginHealth(203, "x")).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });

    // ADR-0098 removed bundled X: static content-x.js receives explicit inert siteNotActive (0 DOM reads),
    // while replacement imported x.com document runs cleanly with zero double extraction.
    harness.removeBundled("x");
    harness.addImported({
      siteId: REPLACEMENT_X_SITE_ID,
      name: "Custom X",
      matches: ["https://x.com/*"],
      domains: ["x.com"],
      format: 1,
      documentJson: REPLACEMENT_X_DOC_JSON,
    });
    await harness.routePopup({ type: "PopupGetState", requestId: "req-after-remove-x" });

    const inertXDom = buildSupportedXDom();
    const inertXRt = bootstrapBundledSiteContentScript(xPluginModule, {
      api: {
        runtime: { sendMessage: (m) => harness.bridge.handleContentMessage(m, xSender) },
      },
      document: inertXDom.document,
      url: xUrl,
      observerFactories: inertXDom.observerFactories,
      autoStart: false,
    });
    expect(inertXRt).not.toBeNull();
    if (!inertXRt) return;
    const inertState = await inertXRt.controller.start();
    expect(inertState.mode).toBe("inert");
    expect(inertXDom.metrics.textReads).toBe(0);
    expect(inertXDom.metrics.activeObservers).toBe(0);

    const customXDom = buildSupportedXDom();
    const customXBatches: ItemBatchRequestMessage[] = [];
    const customXRt = await bootstrapImportedSiteContentScript({
      api: {
        runtime: { sendMessage: (m) => harness.bridge.handleContentMessage(m, xSender) },
      },
      document: customXDom.document,
      url: xUrl,
      observerFactories: customXDom.observerFactories,
      sendItemBatch: (b) => {
        customXBatches.push(b);
      },
      autoStart: false,
    });
    expect(customXRt).not.toBeNull();
    if (!customXRt) return;
    await customXRt.controller.start();
    customXDom.triggerVisible();
    expect(customXBatches).toHaveLength(1);
    expect(customXBatches[0]?.siteId).toBe(REPLACEMENT_X_SITE_ID);
  });

  it("@task-082a @REQ-IMPORTED-SITES PERF-06: worst allowed 8x4 document extracts 200-item synthetic feed cleanly within bounds", () => {
    const worstMatches = [
      "https://forum.example.com/*",
      "https://m.forum.example.com/*",
      "https://old.forum.example.com/*",
      "https://beta.forum.example.com/*",
    ] as const;
    const worstDoc = JSON.stringify({
      format: 1,
      name: "Worst Allowed 8x4 Feed",
      matches: worstMatches,
      items: Array.from({ length: 8 }, (_, idx) => ({
        container: `article.slot-${String(idx)}`,
        text: [".post-body", ".sub-a", ".sub-b", ".sub-c"],
      })),
    });
    const psl = createValidatedHostPublicSuffixResolver(worstMatches);
    const built = createSiteDocumentPluginFromJson(worstDoc, FORUM_SITE_ID, psl);
    expect(built.ok).toBe(true);
    if (!built.ok) return;

    const feedDom = buildFixtureDom((el, txt) =>
      el(
        "body",
        {},
        el(
          "main",
          {},
          ...Array.from({ length: 200 }, (_, i) =>
            el(
              "article",
              { class: `slot-${String(i % 8)}`, "data-item-id": `worst-${String(i + 1)}` },
              el("p", { class: "post-body" }, txt(`Synthetic feed item #${String(i + 1)} body.`)),
              el("span", { class: "sub-a" }, txt("part-a")),
              el("span", { class: "sub-b" }, txt("part-b")),
              el("span", { class: "sub-c" }, txt("part-c")),
            ),
          ),
        ),
      ),
    );
    const t0 = performance.now();
    const discovered = built.plugin.discoverItems(feedDom.document, feedDom.document);
    expect(discovered.kind).toBe("Items");
    if (discovered.kind !== "Items") return;
    expect(discovered.items).toHaveLength(200);
    for (const item of discovered.items) {
      const ext = built.plugin.extractText(item, { maxChars: 2000, maxUtf8Bytes: 8192 });
      expect(ext.kind).toBe("Extracted");
    }
    const elapsedMs = performance.now() - t0;
    expect(elapsedMs).toBeLessThan(1500);
  });

  it("@task-082a @REQ-IMPORTED-SITES @REQ-SITE-CHOICE regression: cold-start GetImportedSiteDocument, multi-label PSL domain, SPA teardown outside match path, inert bundled tab isolation, partial multi-host grant, and serialized script sync", async () => {
    // 1. Cold-start GetImportedSiteDocument hydrates from native GetSiteStatus + multi-label PSL domain (co.uk).
    const ukSiteId = `imported-${"c".repeat(64)}`;
    const ukPattern = "https://forum.example.co.uk/feed*";
    const ukFeedUrl = new URL("https://forum.example.co.uk/feed");
    const ukSettingsUrl = new URL("https://forum.example.co.uk/settings");
    const ukDocJson = JSON.stringify({
      format: 1,
      name: "UK Forum",
      matches: [ukPattern],
      items: [{ container: "article.post", text: [".post-body"] }],
    });
    const ukEntry: ImportedSiteWireEntry = {
      siteId: ukSiteId,
      name: "UK Forum",
      matches: [ukPattern],
      domains: ["example.co.uk"],
      format: 1,
      documentJson: ukDocJson,
    };
    const coldHarness = createImportedRuntimeHarness({
      importedDocs: [ukEntry],
      grantedOrigins: new Set([ukPattern]),
    });
    // NOTE: NO PopupGetState call before content script sends GetImportedSiteDocument!
    let liveUrl = ukFeedUrl;
    const ukDom = buildForumDom(["Hello UK feed"]);
    const ukBatches: ItemBatchRequestMessage[] = [];
    const ukSender = {
      id: "ext-082a",
      origin: ukFeedUrl.origin,
      url: ukFeedUrl.href,
      tab: { id: 301, url: ukFeedUrl.href },
    };
    const ukRt = await bootstrapImportedSiteContentScript({
      api: {
        runtime: { sendMessage: (m) => coldHarness.bridge.handleContentMessage(m, ukSender) },
      },
      document: ukDom.document,
      getUrl: () => liveUrl,
      observerFactories: ukDom.observerFactories,
      sendItemBatch: (b) => {
        ukBatches.push(b);
      },
      autoStart: false,
    });
    expect(ukRt).not.toBeNull();
    if (!ukRt) return;
    await ukRt.controller.start();
    ukDom.triggerVisible();
    expect(ukBatches).toHaveLength(1);
    expect(ukBatches[0]?.domain).toBe("example.co.uk");

    // 2. SPA navigation outside match path (/feed -> /settings) tears down observers immediately (0 batches).
    liveUrl = ukSettingsUrl;
    ukDom.triggerVisible();
    expect(ukDom.metrics.activeObservers).toBe(0);
    expect(ukBatches).toHaveLength(1);

    // 3. Inert bundled X handshake after live replacement X on the same tab must NOT displace tab tracking.
    const xUrl = new URL("https://x.com/home");
    const sharedTabSender = {
      id: "ext-082a",
      origin: xUrl.origin,
      url: xUrl.href,
      tab: { id: 302, url: xUrl.href },
    };
    const xHarness = createImportedRuntimeHarness({
      removedBundledIds: ["x"],
      importedDocs: [
        {
          siteId: REPLACEMENT_X_SITE_ID,
          name: "Custom X",
          matches: ["https://x.com/*"],
          domains: ["x.com"],
          format: 1,
          documentJson: REPLACEMENT_X_DOC_JSON,
        },
      ],
      grantedOrigins: new Set(["https://x.com/*"]),
    });
    const replacementDom = buildSupportedXDom();
    const replacementRt = await bootstrapImportedSiteContentScript({
      api: {
        runtime: {
          sendMessage: (m) => xHarness.bridge.handleContentMessage(m, sharedTabSender),
        },
      },
      document: replacementDom.document,
      url: xUrl,
      observerFactories: replacementDom.observerFactories,
      autoStart: false,
    });
    expect(replacementRt).not.toBeNull();
    if (!replacementRt) return;
    await replacementRt.controller.start();

    // Static content-x.js now sends GetPageState on the exact same tab 302 and gets inert siteNotActive.
    const inertXDom = buildSupportedXDom();
    const inertXRt = bootstrapBundledSiteContentScript(xPluginModule, {
      api: {
        runtime: {
          sendMessage: (m) => xHarness.bridge.handleContentMessage(m, sharedTabSender),
        },
      },
      document: inertXDom.document,
      url: xUrl,
      observerFactories: inertXDom.observerFactories,
      autoStart: false,
    });
    expect(inertXRt).not.toBeNull();
    if (!inertXRt) return;
    const inertState = await inertXRt.controller.start();
    expect(inertState.mode).toBe("inert");

    // Disabling replacement X must STILL broadcast SiteStateChanged (stopAndReveal) to tab 302.
    xHarness.setSiteChoice(REPLACEMENT_X_SITE_ID, false);
    await xHarness.routePopup({ type: "PopupGetState", requestId: "req-bcast-check" });
    const tab302Broadcasts = xHarness.broadcastsByTab.get(302) ?? [];
    expect(
      tab302Broadcasts.some(
        (m) => m["siteId"] === REPLACEMENT_X_SITE_ID && m["transition"] === "stopAndReveal",
      ),
    ).toBe(true);

    // 4. Multi-host document with partial grant registers ONLY the granted host pattern,
    //    and opening popup on the ungranted host (needsSafariAccess) preserves the granted host registration.
    const multiSiteId = `imported-${"d".repeat(64)}`;
    const patA = "https://a.example.org/*";
    const patB = "https://b.example.org/*";
    const multiDoc = JSON.stringify({
      format: 1,
      name: "Multi Host",
      matches: [patA, patB],
      items: [{ container: "article.post", text: [".post-body"] }],
    });
    const multiHarness = createImportedRuntimeHarness({
      importedDocs: [
        {
          siteId: multiSiteId,
          name: "Multi Host",
          matches: [patA, patB],
          domains: ["example.org"],
          format: 1,
          documentJson: multiDoc,
        },
      ],
      grantedOrigins: new Set([patA]),
    });
    await multiHarness.routePopup({ type: "PopupGetState", requestId: "req-partial-grant" });
    expect(multiHarness.registeredScripts.get(`unpolar-imp-${multiSiteId}`)?.matches).toEqual([
      patA,
    ]);
    await multiHarness.routePopup({
      type: "PopupGetState",
      requestId: "req-partial-ungranted-tab",
      tabUrl: "https://b.example.org/feed",
    });
    expect(multiHarness.registeredScripts.get(`unpolar-imp-${multiSiteId}`)?.matches).toEqual([
      patA,
    ]);

    // 4b. Cold-start GetPageState on an already-bootstrapped imported tab after background restart
    //     hydrates importedSites instead of rejecting with origin_mismatch.
    const coldPageStateHarness = createImportedRuntimeHarness({
      importedDocs: [ukEntry],
      grantedOrigins: new Set([ukPattern]),
    });
    const coldPageStateReply = await coldPageStateHarness.bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-cold-gps-1",
        type: "GetPageState",
        siteId: ukSiteId,
        origin: ukFeedUrl.origin,
        pageSessionId: "sess-cold-gps-1",
      },
      ukSender,
    );
    const coldReply = coldPageStateReply as Readonly<Record<string, unknown>>;
    expect(coldReply["type"]).toBe("PageStateResponse");
    expect(coldReply["status"]).toEqual({ kind: "on" });

    // 5. Serialized syncImportedScripts & syncToolbarBadge race: delayed older On response
    //    cannot re-register a removed site even when suspended on setBadgeText.
    let releaseSlowBadge: (() => void) | null = null;
    let firstBadgeCall = true;
    const raceScripts = new Map<string, ExtensionRegisteredContentScript>();
    const raceApi: SafariExtensionApi = {
      i18n: loadLocaleI18n("en"),
      runtime: { id: "ext-race" },
      action: {
        setBadgeText: () => {
          if (firstBadgeCall) {
            firstBadgeCall = false;
            return new Promise<void>((resolve) => {
              releaseSlowBadge = () => {
                resolve();
              };
            });
          }
          return Promise.resolve();
        },
      },
      permissions: {
        contains: () => Promise.resolve(true),
      },
      scripting: {
        getRegisteredContentScripts: () => Promise.resolve([...raceScripts.values()]),
        registerContentScripts: (scripts) => {
          for (const s of scripts) raceScripts.set(s.id, s);
          return Promise.resolve();
        },
        unregisterContentScripts: (filter) => {
          for (const id of filter?.ids ?? []) raceScripts.delete(id);
          return Promise.resolve();
        },
      },
    };
    const raceBridge = createBackgroundBridgeAdapter({
      transport: createSafariNativeTransportWithDecoder(decodeControlNativeResponseObject),
      instanceId: "bg-race",
      catalog: BUNDLED_SITE_CATALOG,
      api: raceApi,
    });
    const onResp: Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }> = {
      schemaVersion: "1.0.0",
      requiredCapabilities: [],
      requestId: "req-race-1",
      type: "GetSiteStatusResponse",
      effectiveRevision: {
        preferencesRevision: 0,
        consentRevision: 1,
        filterRevision: 1,
        decisionSettingsRevision: 0,
        modelGeneration: 0,
        importedSiteRevision: 1,
      },
      consentStatus: "current",
      globalFilteringEnabled: true,
      modelReadiness: { kind: "ready" },
      waitSettings: DEFAULT_WAIT,
      sites: [{ siteId: FORUM_SITE_ID, status: { kind: "on" }, activeQuestions: 1, isNew: false }],
      importedSites: [
        {
          siteId: FORUM_SITE_ID,
          name: "Example Forum",
          matches: [FORUM_PATTERN],
          domains: ["example.com"],
          format: 1,
          documentJson: FORUM_DOC_JSON,
        },
      ],
    };
    const removedResp: Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }> =
      {
        ...onResp,
        requestId: "req-race-2",
        effectiveRevision: { ...onResp.effectiveRevision, importedSiteRevision: 2 },
        sites: [],
        importedSites: [],
      };
    const p1 = raceBridge.applyAuthoritativeStatus(onResp);
    const p2 = raceBridge.applyAuthoritativeStatus(removedResp);
    await p2;
    const release = releaseSlowBadge as (() => void) | null;
    if (release !== null) release();
    await p1;
    expect(raceScripts.size).toBe(0);
  });
});
