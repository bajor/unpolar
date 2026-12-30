/**
 * End-to-end behavioral tests for Task 045a: Bundle X and Instagram
 * (@task-045a, @REQ-SITE-CHOICE, B1-B6, EmptyText vs Degraded, Instagram Explore/Profile Idle,
 * and seeded deviations for B1, B3, B5, B6;
 * @entry-platform-web-extension-20261229-03 @entry-content-filtering-20261229-02).
 *
 * Drives the real bundled `@unpolar/sites/plugins/x` and `@unpolar/sites/plugins/instagram`
 * plugins through `bootstrapBundledSiteContentScript`, `createContentObservationHost`,
 * `createPageActivationController`, `createBackgroundBridgeAdapter`, `createPopupBackgroundController`,
 * and `initializeExtensionPopup` with real generated `BUNDLED_SITE_CATALOG`.
 */

import type { ItemBatchRequestMessage } from "@unpolar/content-filtering/Composition";
import {
  type NativeRequestMessage,
  type NativeResponseMessage,
  type PluginHealth,
  type SafariAccessState,
  type SiteCatalog,
  type SiteStatus,
  decodeContractMessage,
  decodeControlNativeResponseObject,
  encodeContractMessageObject,
  encodeStrictUtf8,
} from "@unpolar/shared-contracts";
import * as instagramSiteModule from "@unpolar/sites/plugins/instagram";
import * as xSiteModule from "@unpolar/sites/plugins/x";
import { describe, expect, it } from "vitest";

import { createSafariNativeTransportWithDecoder } from "../src/background/batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { BUNDLED_SITE_CATALOG } from "../src/background/bundledCatalog.js";
import {
  matchFixtureTabUrlToSiteId,
  resolveFixtureSafariAccess,
} from "../src/background/fixtureLifecycleBackground.js";
import { createPopupBackgroundController } from "../src/background/popupController.js";
import type { ExtensionMessageSender, SafariExtensionApi } from "../src/browserApi.js";
import {
  bootstrapFixtureSiteContentScript,
  mapLoopbackFixtureUrlToPluginUrl,
} from "../src/content/fixtureSiteEntry.js";
import {
  bootstrapBundledSiteContentScript,
  resolveCanonicalDomainForPlugin,
} from "../src/content/siteEntry.js";
import { initializeExtensionPopup } from "../src/popup/index.js";
import { isPopupRequest } from "../src/popupProtocol.js";
import {
  buildBrokenInstagramDom,
  buildBrokenXDom,
  buildEmptyCaptionInstagramDom,
  buildLiveInstagramModalCommentsDom,
  buildLiveXdsXDom,
  buildSupportedInstagramDom,
  buildSupportedXDom,
} from "./fixtures/bundledSitesDomHarness.js";
import { TestDocument, loadLocaleI18n } from "./fixtures/popupTestHarness.js";

const DEFAULT_WAIT = {
  timeoutMs: 5000,
  lateDecisionAction: "keepVisibleCacheOnly",
  windowItems: 10,
  lookaheadItems: 3,
  maxVisibleItems: 16,
  classificationCapPerMinute: 60,
  cacheEntries: 2000,
} as const;

interface NativeFixtureConfig {
  readonly storedChoices?: Readonly<Record<string, boolean>> | undefined;
  readonly safariAccessBySite?: Readonly<Record<string, SafariAccessState>> | undefined;
  readonly grantedOrigins?: ReadonlySet<string> | undefined;
  readonly fixtureLoopbackMode?: boolean | undefined;
  readonly catalog?: SiteCatalog | undefined;
}

function createSiteRuntimeHarness(config: NativeFixtureConfig = {}) {
  const catalog = config.catalog ?? BUNDLED_SITE_CATALOG;
  const storedChoices = new Map<string, boolean>(Object.entries(config.storedChoices ?? {}));
  let prefRev = storedChoices.size > 0 ? 1 : 0;
  const broadcastsByTab = new Map<number, Readonly<Record<string, unknown>>[]>();

  const evaluateSiteStatus = (
    siteId: string,
    access: SafariAccessState,
    health: PluginHealth,
  ): SiteStatus => {
    const enabled = storedChoices.get(siteId) ?? true;
    if (!enabled) return { kind: "off" };
    if (access === "notGranted") return { kind: "needsSafariAccess" };
    if (health.kind === "degraded") return { kind: "degraded", reason: health.reason };
    return { kind: "on" };
  };

  const transport = createSafariNativeTransportWithDecoder(
    decodeControlNativeResponseObject,
    undefined,
    {
      invokeNative: (_app, rawMsg) => {
        const decoded = decodeContractMessage(encodeStrictUtf8(JSON.stringify(rawMsg)));
        if (!decoded.ok)
          return Promise.reject(new Error(`Invalid CON-01 request: ${decoded.error.code}`));
        const req = decoded.value as NativeRequestMessage;

        if (req.type === "GetSiteStatus") {
          const healthById = new Map(req.pluginHealth.map((h) => [h.siteId, h.health] as const));
          const accessById = new Map(req.safariAccess.map((a) => [a.siteId, a.access] as const));
          const sites = catalog.sites.map((site) => {
            const access =
              accessById.get(site.siteId) ?? config.safariAccessBySite?.[site.siteId] ?? "granted";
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
            consentStatus: "current",
            globalFilteringEnabled: true,
            modelReadiness: { kind: "ready" },
            effectiveRevision: {
              preferencesRevision: prefRev,
              consentRevision: 1,
              filterRevision: 1,
              decisionSettingsRevision: 1,
              modelGeneration: 1,
              importedSiteRevision: 0,
            },
            waitSettings: DEFAULT_WAIT,
            sites,
            importedSites: [],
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
            effectiveRevision: {
              preferencesRevision: prefRev,
              consentRevision: 1,
              filterRevision: 1,
              decisionSettingsRevision: 1,
              modelGeneration: 1,
              importedSiteRevision: 0,
            },
            conflictReason: null,
          };
          return Promise.resolve(encodeContractMessageObject(resp));
        }
        return Promise.reject(new Error(`Unexpected request type: ${req.type}`));
      },
    },
  );

  const bgApi: SafariExtensionApi = {
    runtime: { id: "unpolar-ext-045a" },
    i18n: loadLocaleI18n("en"),
    permissions: {
      contains: ({ origins }) => {
        const list = origins ?? [];
        if (config.grantedOrigins !== undefined) {
          return Promise.resolve(
            list.length > 0 && list.every((o) => config.grantedOrigins?.has(o) === true),
          );
        }
        const matchedSite = catalog.sites.find((s) =>
          s.matches.some((m) => list.includes(m.pattern)),
        );
        const access =
          matchedSite !== undefined
            ? (config.safariAccessBySite?.[matchedSite.siteId] ?? "granted")
            : "granted";
        return Promise.resolve(access === "granted");
      },
    },
  };
  const bridge = createBackgroundBridgeAdapter({
    transport,
    instanceId: "bg-045a-test",
    expectedExtensionId: "unpolar-ext-045a",
    catalog,
    api: bgApi,
    resolveSiteAccess:
      config.fixtureLoopbackMode === true
        ? (siteId, pageUrl) => {
            const site = catalog.sites.find((s) => s.siteId === siteId);
            return site !== undefined
              ? resolveFixtureSafariAccess(site, bgApi, pageUrl)
              : Promise.resolve("unknown");
          }
        : undefined,
    onBroadcastToTab: (tabId, message) => {
      const list = broadcastsByTab.get(tabId) ?? [];
      list.push(message);
      broadcastsByTab.set(tabId, list);
      return Promise.resolve();
    },
  });
  const popupController = createPopupBackgroundController({
    transport,
    instanceId: "bg-045a-test",
    expectedExtensionId: "unpolar-ext-045a",
    catalog,
    api: bgApi,
    runner: bridge.runner,
    getTabPluginHealth: (tabId, siteId) => bridge.getTabPluginHealth(tabId, siteId),
    hasTabPluginReport: (tabId, siteId) => bridge.hasTabPluginReport(tabId, siteId),
    resolveCurrentSiteId:
      config.fixtureLoopbackMode === true ? matchFixtureTabUrlToSiteId : undefined,
    resolveSafariAccess:
      config.fixtureLoopbackMode === true ? resolveFixtureSafariAccess : undefined,
    onSiteStatusResponse: (resp) => bridge.applyAuthoritativeStatus(resp),
  });

  const makePageApi = (tabId: number, pageUrl: string): SafariExtensionApi => {
    const sender: ExtensionMessageSender = {
      id: "unpolar-ext-045a",
      url: pageUrl,
      origin: new URL(pageUrl).origin,
      tab: { id: tabId, url: pageUrl },
    };
    return {
      runtime: {
        sendMessage: (msg: unknown) =>
          isPopupRequest(msg)
            ? popupController.handlePopupMessage(msg, { id: "unpolar-ext-045a" })
            : bridge.handleContentMessage(msg, sender),
        onMessage: { addListener: () => undefined, removeListener: () => undefined },
      },
    };
  };

  const openPopup = async (tabId: number, tabUrl: string) => {
    const doc = new TestDocument();
    const ctrl = await initializeExtensionPopup(doc as unknown as Document, bgApi, {
      tabId,
      tabUrl,
      sendMessage: (req) => popupController.handlePopupMessage(req, { id: "unpolar-ext-045a" }),
    });
    return { doc, state: ctrl.getCurrentState(), ctrl };
  };

  return { bridge, popupController, makePageApi, openPopup, storedChoices, broadcastsByTab };
}

const SITE_CASES = [
  {
    siteId: "x",
    name: "X",
    module: xSiteModule as Readonly<Record<string, unknown>>,
    supportedUrl: "https://x.com/home",
    aliasUrl: "https://twitter.com/home",
    canonicalDomain: "x.com",
    buildSupported: buildSupportedXDom,
    buildBroken: buildBrokenXDom,
  },
  {
    siteId: "instagram",
    name: "Instagram",
    module: instagramSiteModule as Readonly<Record<string, unknown>>,
    supportedUrl: "https://www.instagram.com/",
    aliasUrl: "https://instagram.com/p/SYNTH101/",
    canonicalDomain: "instagram.com",
    buildSupported: buildSupportedInstagramDom,
    buildBroken: buildBrokenInstagramDom,
  },
] as const;

describe("Task 045a: Bundle X and Instagram (045a-bdd B1-B6)", () => {
  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 B1: fresh profile and existing profile with no stored choice list both X and Instagram with switches on (and defaulting either off fails B1)", async () => {
    expect(BUNDLED_SITE_CATALOG.sites.map((s) => s.siteId)).toEqual(["x", "instagram"]);

    for (const siteCase of SITE_CASES) {
      // Fresh profile (empty choices) and existing profile with choice stored only for another site.
      const otherSiteId = siteCase.siteId === "x" ? "instagram" : "x";
      for (const storedChoices of [{}, { [otherSiteId]: false }]) {
        const harness = createSiteRuntimeHarness({ storedChoices });
        const { doc, state } = await harness.openPopup(10, siteCase.supportedUrl);
        expect(state?.catalogEmpty).toBe(false);
        const siteEntry = state?.sites.find((s) => s.siteId === siteCase.siteId);
        expect(siteEntry?.status).toEqual({ kind: "on" });
        const switchEl = doc.getElementById(`switch-site-${siteCase.siteId}`);
        expect(switchEl?.checked).toBe(true);
      }
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 B2: site off reads zero post text and adds zero DOM controls for both X and Instagram", async () => {
    for (const siteCase of SITE_CASES) {
      const harness = createSiteRuntimeHarness({ storedChoices: { [siteCase.siteId]: false } });
      const dom = siteCase.buildSupported();
      const batches: ItemBatchRequestMessage[] = [];
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(20, siteCase.supportedUrl),
        document: dom.document,
        url: new URL(siteCase.supportedUrl),
        observerFactories: dom.observerFactories,
        sendItemBatch: (b) => {
          batches.push(b);
        },
        autoStart: false,
      });
      expect(runtime).not.toBeNull();
      const state = await runtime?.controller.start();
      dom.triggerVisible();

      expect(state?.mode).toBe("inert");
      expect(dom.metrics.activeObservers).toBe(0);
      expect(dom.metrics.textReads).toBe(0);
      expect(dom.metrics.addedControls).toBe(0);
      expect(batches).toHaveLength(0);
      runtime?.controller.dispose();
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 @entry-content-filtering-20261229-02 B3: broken post markup reports Degraded in popup for that site without degrading the other (and reporting On fails B3)", async () => {
    for (const siteCase of SITE_CASES) {
      const otherSiteId = siteCase.siteId === "x" ? "instagram" : "x";
      const harness = createSiteRuntimeHarness();
      const dom = siteCase.buildBroken();
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(30, siteCase.supportedUrl),
        document: dom.document,
        url: new URL(siteCase.supportedUrl),
        observerFactories: dom.observerFactories,
        autoStart: false,
      });
      expect(runtime).not.toBeNull();
      expect((await runtime?.controller.start())?.mode).toBe("active");
      await new Promise((resolve) => setTimeout(resolve, 10));

      const { state } = await harness.openPopup(30, siteCase.supportedUrl);
      const thisSite = state?.sites.find((s) => s.siteId === siteCase.siteId);
      const otherSite = state?.sites.find((s) => s.siteId === otherSiteId);
      expect(thisSite?.status).toEqual({ kind: "degraded", reason: "extractionBroken" });
      expect(thisSite?.statusText).toContain("cannot read this page");
      expect(otherSite?.status).toEqual({ kind: "on" });
      runtime?.controller.dispose();
    }
  });

  it("@task-045a @entry-platform-web-extension-20261229-03 @entry-content-filtering-20261229-02 B4: supported X/Instagram fixtures (plus twitter.com alias, EmptyText photo posts, and Instagram Explore/Profile idle views) show On, not Degraded", async () => {
    for (const siteCase of SITE_CASES) {
      const harness = createSiteRuntimeHarness();
      const dom = siteCase.buildSupported();
      const batches: ItemBatchRequestMessage[] = [];
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(40, siteCase.aliasUrl),
        document: dom.document,
        url: new URL(siteCase.aliasUrl),
        observerFactories: dom.observerFactories,
        sendItemBatch: (b) => {
          batches.push(b);
        },
        autoStart: false,
      });
      expect(runtime).not.toBeNull();
      if (runtime === null) throw new Error("Expected bundled site runtime");
      expect(
        resolveCanonicalDomainForPlugin(runtime.plugin, new URL(siteCase.aliasUrl).hostname),
      ).toBe(siteCase.canonicalDomain);
      expect((await runtime.controller.start()).mode).toBe("active");
      dom.triggerVisible();
      await new Promise((resolve) => setTimeout(resolve, 10));

      expect(batches.length).toBeGreaterThanOrEqual(1);
      expect(batches[0]?.domain).toBe(siteCase.canonicalDomain);
      const { state } = await harness.openPopup(40, siteCase.aliasUrl);
      const entry = state?.sites.find((s) => s.siteId === siteCase.siteId);
      expect(entry?.status).toEqual({ kind: "on" });
      runtime.controller.dispose();
    }

    // ADR-0064 decision 13: Instagram EmptyText photo post skips inference without Degraded.
    const emptyHarness = createSiteRuntimeHarness();
    const emptyDom = buildEmptyCaptionInstagramDom();
    const emptyBatches: ItemBatchRequestMessage[] = [];
    const emptyRuntime = bootstrapBundledSiteContentScript(instagramSiteModule, {
      api: emptyHarness.makePageApi(41, "https://www.instagram.com/"),
      document: emptyDom.document,
      url: new URL("https://www.instagram.com/"),
      observerFactories: emptyDom.observerFactories,
      sendItemBatch: (b) => {
        emptyBatches.push(b);
      },
      autoStart: false,
    });
    await emptyRuntime?.controller.start();
    emptyDom.triggerVisible();
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(emptyBatches).toHaveLength(0);
    const { state: emptyState } = await emptyHarness.openPopup(41, "https://www.instagram.com/");
    expect(emptyState?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({ kind: "on" });
    emptyRuntime?.controller.dispose();

    // ADR-0064 decision 13: Out-of-scope Instagram Explore and Profile grids stay idle without Degraded.
    for (const idleUrl of [
      "https://www.instagram.com/explore/",
      "https://www.instagram.com/some_profile/",
    ]) {
      const idleHarness = createSiteRuntimeHarness();
      const idleDom = buildBrokenInstagramDom();
      const idleBatches: ItemBatchRequestMessage[] = [];
      const idleRuntime = bootstrapBundledSiteContentScript(instagramSiteModule, {
        api: idleHarness.makePageApi(42, idleUrl),
        document: idleDom.document,
        url: new URL(idleUrl),
        observerFactories: idleDom.observerFactories,
        sendItemBatch: (b) => {
          idleBatches.push(b);
        },
        autoStart: false,
      });
      await idleRuntime?.controller.start();
      await new Promise((resolve) => setTimeout(resolve, 10));
      expect(idleDom.metrics.activeObservers).toBe(0);
      expect(idleBatches).toHaveLength(0);
      const { state: idleState } = await idleHarness.openPopup(42, idleUrl);
      expect(idleState?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({
        kind: "on",
      });
      idleRuntime?.controller.dispose();
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 B5: denied Safari access shows NeedsSafariAccess with switch on and reads zero text without affecting the other site (and turning site off fails B5)", async () => {
    for (const siteCase of SITE_CASES) {
      const otherSiteId = siteCase.siteId === "x" ? "instagram" : "x";
      const harness = createSiteRuntimeHarness({
        safariAccessBySite: { [siteCase.siteId]: "notGranted", [otherSiteId]: "granted" },
      });
      const dom = siteCase.buildSupported();
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(50, siteCase.supportedUrl),
        document: dom.document,
        url: new URL(siteCase.supportedUrl),
        observerFactories: dom.observerFactories,
        autoStart: false,
      });
      const actState = await runtime?.controller.start();
      expect(actState?.mode).toBe("inert");
      expect(dom.metrics.textReads).toBe(0);
      expect(dom.metrics.activeObservers).toBe(0);

      const { doc, state } = await harness.openPopup(50, siteCase.supportedUrl);
      const deniedEntry = state?.sites.find((s) => s.siteId === siteCase.siteId);
      const otherEntry = state?.sites.find((s) => s.siteId === otherSiteId);
      expect(deniedEntry?.status).toEqual({ kind: "needsSafariAccess" });
      expect(doc.getElementById(`switch-site-${siteCase.siteId}`)?.checked).toBe(true);
      expect(otherEntry?.status).toEqual({ kind: "on" });
      runtime?.controller.dispose();
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 B6: stored off persists across a bumped @unpolar/sites catalog update and reads zero text (and replacing off with on fails B6)", async () => {
    const bumpedCatalog: SiteCatalog = {
      schema: 1,
      sites: [
        ...BUNDLED_SITE_CATALOG.sites,
        {
          siteId: "example-new",
          name: "Example New",
          matches: [
            {
              pattern: "https://example-new.invalid/*",
              registrableDomain: "example-new.invalid",
              canonicalDomain: "example-new.invalid",
            },
          ],
          reads: ["post text"],
        },
      ],
    };

    for (const siteCase of SITE_CASES) {
      const harness = createSiteRuntimeHarness({
        storedChoices: { [siteCase.siteId]: false },
        catalog: bumpedCatalog,
      });
      const { doc, state } = await harness.openPopup(60, siteCase.supportedUrl);
      expect(state?.sites.find((s) => s.siteId === siteCase.siteId)?.status).toEqual({
        kind: "off",
      });
      expect(doc.getElementById(`switch-site-${siteCase.siteId}`)?.checked).toBe(false);
      expect(state?.sites.find((s) => s.siteId === "example-new")?.status).toEqual({ kind: "on" });

      const dom = siteCase.buildSupported();
      const runtime = bootstrapBundledSiteContentScript(siteCase.module, {
        api: harness.makePageApi(60, siteCase.supportedUrl),
        document: dom.document,
        url: new URL(siteCase.supportedUrl),
        observerFactories: dom.observerFactories,
        autoStart: false,
      });
      expect((await runtime?.controller.start())?.mode).toBe("inert");
      expect(dom.metrics.textReads).toBe(0);
      runtime?.controller.dispose();
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261229-03 @entry-content-filtering-20261229-02 Review regressions: per-host Safari access, reload health reset, sibling tab isolation, Instagram SPA route recheck, and 020a loopback fixture route", async () => {
    // 1. Per-host Safari access + host-local isolation + popup off broadcast to active tab.
    const perHost = createSiteRuntimeHarness({ grantedOrigins: new Set(["https://x.com/*"]) });
    const xDom = buildSupportedXDom();
    const xRuntime = bootstrapBundledSiteContentScript(xSiteModule, {
      api: perHost.makePageApi(70, "https://x.com/home"),
      document: xDom.document,
      url: new URL("https://x.com/home"),
      observerFactories: xDom.observerFactories,
      autoStart: false,
    });
    expect((await xRuntime?.controller.start())?.mode).toBe("active");
    const { state: xPopup } = await perHost.openPopup(70, "https://x.com/home");
    expect(xPopup?.sites.find((s) => s.siteId === "x")?.status).toEqual({ kind: "on" });
    // Opening popup on ungranted twitter.com alias must NOT broadcast needsSafariAccess to x.com tab 70.
    const { state: twPopup } = await perHost.openPopup(79, "https://twitter.com/home");
    expect(twPopup?.sites.find((s) => s.siteId === "x")?.status).toEqual({
      kind: "needsSafariAccess",
    });
    expect(perHost.broadcastsByTab.get(70) ?? []).toHaveLength(0);
    // Turning filtering OFF in popup MUST broadcast stopAndReveal to active tab 70.
    await perHost.popupController.handlePopupMessage(
      {
        type: "PopupSetSiteFiltering",
        requestId: "req-pop-off-70",
        siteId: "x",
        enabled: false,
        expectedRevision: 0,
        tabId: 70,
        tabUrl: "https://x.com/home",
      },
      { id: "unpolar-ext-045a" },
    );
    expect(perHost.broadcastsByTab.get(70)?.some((m) => m["transition"] === "stopAndReveal")).toBe(
      true,
    );
    xRuntime?.controller.dispose();

    // 2. Same-tab reload resets stale Degraded health; sibling tab stays unaffected when degraded tab opens popup.
    const iso = createSiteRuntimeHarness();
    const healthySibling = bootstrapBundledSiteContentScript(xSiteModule, {
      api: iso.makePageApi(72, "https://x.com/home"),
      document: buildSupportedXDom().document,
      url: new URL("https://x.com/home"),
      observerFactories: buildSupportedXDom().observerFactories,
      autoStart: false,
    });
    expect((await healthySibling?.controller.start())?.mode).toBe("active");
    const brokenTab = bootstrapBundledSiteContentScript(xSiteModule, {
      api: iso.makePageApi(71, "https://x.com/home"),
      document: buildBrokenXDom().document,
      url: new URL("https://x.com/home"),
      observerFactories: buildBrokenXDom().observerFactories,
      autoStart: false,
    });
    await brokenTab?.controller.start();
    await new Promise((resolve) => setTimeout(resolve, 10));
    const { state: degradedPopup } = await iso.openPopup(71, "https://x.com/home");
    expect(degradedPopup?.sites.find((s) => s.siteId === "x")?.status).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });
    expect(iso.broadcastsByTab.get(72) ?? []).toHaveLength(0);
    brokenTab?.controller.dispose();
    const reloaded = bootstrapBundledSiteContentScript(xSiteModule, {
      api: iso.makePageApi(71, "https://x.com/home"),
      document: buildSupportedXDom().document,
      url: new URL("https://x.com/home"),
      observerFactories: buildSupportedXDom().observerFactories,
      autoStart: false,
    });
    expect((await reloaded?.controller.start())?.mode).toBe("active");
    const { state: recoveredPopup } = await iso.openPopup(71, "https://x.com/home");
    expect(recoveredPopup?.sites.find((s) => s.siteId === "x")?.status).toEqual({ kind: "on" });
    reloaded?.controller.dispose();
    healthySibling?.controller.dispose();

    // 3. Instagram SPA navigation via browser-facing mutation + popstate (no direct recheckRoute call).
    const spa = createSiteRuntimeHarness();
    let liveHref = "https://www.instagram.com/";
    const winListeners = new Map<string, Set<() => void>>();
    const fakeWin = {
      addEventListener: (type: string, fn: () => void) => {
        const set = winListeners.get(type) ?? new Set<() => void>();
        set.add(fn);
        winListeners.set(type, set);
      },
      removeEventListener: (type: string, fn: () => void) => {
        winListeners.get(type)?.delete(fn);
      },
    };
    const spaDom = buildSupportedInstagramDom();
    const spaRuntime = bootstrapBundledSiteContentScript(instagramSiteModule, {
      api: spa.makePageApi(73, liveHref),
      document: spaDom.document,
      window: fakeWin,
      getUrl: () => new URL(liveHref),
      observerFactories: spaDom.observerFactories,
      autoStart: false,
    });
    expect((await spaRuntime?.controller.start())?.mode).toBe("active");
    expect(spaDom.metrics.activeObservers).toBeGreaterThan(0);
    // Async pushState to /explore/ + DOM mutation (no popstate): mutation scan reads live URL -> Idle.
    liveHref = "https://www.instagram.com/explore/";
    spaDom.triggerMutation();
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(spaDom.metrics.activeObservers).toBe(0);
    const { state: explorePopup } = await spa.openPopup(73, liveHref);
    expect(explorePopup?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({
      kind: "on",
    });
    // Browser popstate back to Home re-activates observation.
    liveHref = "https://www.instagram.com/";
    for (const fn of winListeners.get("popstate") ?? []) fn();
    expect(spaDom.metrics.activeObservers).toBeGreaterThan(0);
    spaRuntime?.controller.dispose();

    // 4. Isolated 020a loopback fixture route runs real bundled X and Instagram plugins end-to-end.
    const loopback = createSiteRuntimeHarness({
      grantedOrigins: new Set(["http://127.0.0.1/*"]),
      fixtureLoopbackMode: true,
    });
    for (const siteCase of SITE_CASES) {
      const sitePath = new URL(siteCase.supportedUrl).pathname;
      const loopbackUrl = `http://127.0.0.1:41973/fixture-045a/${siteCase.siteId}${sitePath}`;
      const brokenDom = siteCase.buildBroken();
      const fixRuntime = bootstrapFixtureSiteContentScript(siteCase.module, {
        api: loopback.makePageApi(80, loopbackUrl),
        document: brokenDom.document,
        url: new URL(loopbackUrl),
        observerFactories: brokenDom.observerFactories,
        autoStart: false,
      });
      expect(fixRuntime).not.toBeNull();
      if (fixRuntime === null) throw new Error("Expected fixture site runtime");
      expect(
        mapLoopbackFixtureUrlToPluginUrl(fixRuntime.plugin, new URL(loopbackUrl))?.protocol,
      ).toBe("https:");
      expect((await fixRuntime.controller.start()).mode).toBe("active");
      await new Promise((resolve) => setTimeout(resolve, 10));
      const { state: fixPopup } = await loopback.openPopup(80, loopbackUrl);
      expect(fixPopup?.currentSiteId).toBe(siteCase.siteId);
      expect(fixPopup?.sites.find((s) => s.siteId === siteCase.siteId)?.status).toEqual({
        kind: "degraded",
        reason: "extractionBroken",
      });
      fixRuntime.controller.dispose();
    }
  });

  it("@task-045a @REQ-SITE-CHOICE @entry-platform-web-extension-20261230-01 wires @unpolar/sites v1.2.0 live XDS X and Instagram expanded modal comment DOM cleanly", async () => {
    const xHarness = createSiteRuntimeHarness();
    const xDom = buildLiveXdsXDom();
    const xBatches: ItemBatchRequestMessage[] = [];
    const xRuntime = bootstrapBundledSiteContentScript(xSiteModule, {
      api: xHarness.makePageApi(91, "https://x.com/home"),
      document: xDom.document,
      url: new URL("https://x.com/home"),
      observerFactories: xDom.observerFactories,
      sendItemBatch: (b) => {
        xBatches.push(b);
      },
      autoStart: false,
    });
    expect((await xRuntime?.controller.start())?.mode).toBe("active");
    xDom.triggerVisible();
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(xBatches.flatMap((b) => b.items).map((i) => i.item.stateText)).toContain(
      "Live XDS timeline update",
    );
    xRuntime?.controller.dispose();

    const igHarness = createSiteRuntimeHarness();
    const igDom = buildLiveInstagramModalCommentsDom();
    const igBatches: ItemBatchRequestMessage[] = [];
    const igRuntime = bootstrapBundledSiteContentScript(instagramSiteModule, {
      api: igHarness.makePageApi(92, "https://www.instagram.com/p/MODLIVE1/"),
      document: igDom.document,
      url: new URL("https://www.instagram.com/p/MODLIVE1/"),
      observerFactories: igDom.observerFactories,
      sendItemBatch: (b) => {
        igBatches.push(b);
      },
      autoStart: false,
    });
    expect((await igRuntime?.controller.start())?.mode).toBe("active");
    igDom.triggerVisible();
    await new Promise((resolve) => setTimeout(resolve, 10));
    const igItems = igBatches.flatMap((b) => b.items);
    expect(new Set(igItems.map((i) => i.item.stateText))).toEqual(
      new Set(["Synthetic live modal post caption", "Synthetic expanded modal comment"]),
    );
    expect(igItems.some((i) => i.itemId.includes(":c:18000000000000101:"))).toBe(true);
    igRuntime?.controller.dispose();
  });
});
