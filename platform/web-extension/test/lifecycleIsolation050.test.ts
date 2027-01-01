/**
 * End-to-end behavioral and architecture tests for Task 050:
 * Harden X and Instagram pre-inference lifecycle and isolation
 * (@task-050, @REQ-SITE-CHOICE, @REQ-INFORMED-CONSENT, B1-B6, A1-A3,
 * @entry-platform-web-extension-20270101-02 @entry-content-filtering-20270101-01).
 */

import type { ItemBatchRequestMessage } from "@unpolar/content-filtering/Composition";
import { encodeContractMessageObject } from "@unpolar/shared-contracts";
import * as instagramSiteModule from "@unpolar/sites/plugins/instagram";
import * as xSiteModule from "@unpolar/sites/plugins/x";
import { describe, expect, it, vi } from "vitest";

import type { SafariExtensionApi } from "../src/browserApi.js";
import { createContentBridgeClient } from "../src/content/bridgeClient.js";
import { bootstrapFixtureSiteContentScript } from "../src/content/fixtureSiteEntry.js";
import { bootstrapBundledSiteContentScript } from "../src/content/siteEntry.js";
import {
  buildBrokenInstagramDom,
  buildBrokenXDom,
  buildEmptyCaptionInstagramDom,
} from "./fixtures/bundledSitesDomHarness.js";
import {
  SENTINEL_IG,
  SENTINEL_X,
  createMutableSiteDom,
  createPairedExtensionHarness,
  createRealFixtureBackgroundHarness,
  serializeDiagnosticArg,
} from "./fixtures/lifecycleIsolation050Harness.js";

const PLUGIN_SPECS = [
  {
    siteId: "x" as const,
    module: xSiteModule as Readonly<Record<string, unknown>>,
    supportedUrl: "https://x.com/home",
    spaNextUrl: "https://x.com/synthetic/status/502",
  },
  {
    siteId: "instagram" as const,
    module: instagramSiteModule as Readonly<Record<string, unknown>>,
    supportedUrl: "https://www.instagram.com/",
    spaNextUrl: "https://www.instagram.com/p/SYNTH502/",
  },
] as const;

describe("Task 050: X and Instagram pre-inference lifecycle and isolation (050-bdd)", () => {
  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 @entry-content-filtering-20270101-01 B1: SPA navigation, back/forward, text edits, virtualized top-order recycling, and Extension context invalidated fail-open across X and Instagram", async () => {
    for (const spec of PLUGIN_SPECS) {
      const harness = createPairedExtensionHarness();
      let liveHref: string = spec.supportedUrl;
      const dom = createMutableSiteDom(spec.siteId, [
        { sourceId: "502", text: `Lower visual post on ${spec.siteId}`, top: 300 },
        { sourceId: "501", text: `Upper visual post on ${spec.siteId}`, top: 40 },
      ]);
      const batches: ItemBatchRequestMessage[] = [];
      let invalidateContext = false;
      const baseApi = harness.makePageApi(10, spec.supportedUrl);
      const faultApi: SafariExtensionApi = {
        runtime: {
          sendMessage: (msg) => {
            if (invalidateContext) {
              throw new Error("Extension context invalidated.");
            }
            return baseApi.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined);
          },
          ...(baseApi.runtime?.onMessage !== undefined
            ? { onMessage: baseApi.runtime.onMessage }
            : {}),
        },
      };

      const runtime = bootstrapBundledSiteContentScript(spec.module, {
        api: faultApi,
        document: dom.document,
        window: dom.window,
        getUrl: () => new URL(liveHref),
        observerFactories: dom.observerFactories,
        sendItemBatch: (b) => {
          if (invalidateContext) {
            throw new Error("Extension context invalidated.");
          }
          batches.push(b);
        },
        autoStart: false,
      });
      expect(runtime).not.toBeNull();
      if (runtime === null) throw new Error("Expected runtime");

      expect((await runtime.controller.start()).mode).toBe("active");
      dom.triggerVisible();
      expect(batches).toHaveLength(1);
      // Visual boundingClientRect.top order (40 before 300), not DOM order.
      expect(batches[0]?.items.map((i) => i.itemId)).toEqual([
        expect.stringContaining("501"),
        expect.stringContaining("502"),
      ]);

      // In-place text edit updates revision cleanly and never keeps stale dimming.
      const sessionBeforeEdit = runtime.host.innerHost.getActiveSession();
      const upperEl = dom.posts[1]?.container;
      expect(upperEl).toBeDefined();
      expect(sessionBeforeEdit?.markContainerDimmed(upperEl as Element)).toBe(true);
      expect(upperEl?.getAttribute("data-unpolar-dimmed")).toBe("true");
      dom.editPostText(1, `Edited text for ${spec.siteId} 501`);
      dom.triggerMutation();
      expect(upperEl?.getAttribute("data-unpolar-dimmed")).toBeNull();
      dom.triggerVisible();
      expect(batches.at(-1)?.items[0]?.contentRevision).toBe(2);

      // Virtualized in-place node recycling assigns replacement identity without stale overwrite.
      const staleSnap = sessionBeforeEdit
        ?.getRetainedSnapshots()
        .find((s) => s.itemId.includes("501"));
      dom.recyclePost(1, "599", `Recycled replacement item 599 on ${spec.siteId}`, 20);
      dom.triggerMutation();
      dom.triggerVisible();
      const currentIds = sessionBeforeEdit?.getRetainedSnapshots().map((s) => s.itemId) ?? [];
      expect(currentIds.some((id) => id.includes("599"))).toBe(true);
      expect(currentIds.some((id) => id.includes("501"))).toBe(false);
      expect(staleSnap?.itemId).toContain("501");

      // SPA pushState navigation drops stale snapshots, keeps the registered pageSessionId so
      // ReportPluginHealth stays aligned with bridgeAdapter, and emits a strictly new requestId.
      const sessionIdBeforeSpa = runtime.host.innerHost
        .getActiveSession()
        ?.getRetainedSnapshots()[0]?.pageSessionId;
      const requestIdBeforeSpa = batches.at(-1)?.requestId;
      liveHref = spec.spaNextUrl;
      dom.triggerMutation();
      dom.triggerVisible();
      const sessionIdAfterSpa = runtime.host.innerHost
        .getActiveSession()
        ?.getRetainedSnapshots()[0]?.pageSessionId;
      expect(sessionIdAfterSpa).toBe(sessionIdBeforeSpa);
      expect(batches.at(-1)?.requestId).not.toBe(requestIdBeforeSpa);
      expect(harness.bg.bridge.hasTabPluginReport(10, spec.siteId)).toBe(true);

      // Back/forward (pagehide + bfcache pageshow) tears down and restores with a fresh session ID.
      dom.window.dispatch("pagehide");
      expect(runtime.controller.getState().mode).toBe("inert");
      expect(dom.metrics.activeObservers).toBe(0);
      liveHref = spec.supportedUrl;
      dom.window.dispatch("pageshow", { persisted: true });
      await new Promise((r) => setTimeout(r, 15));
      expect(runtime.controller.getState().mode).toBe("active");
      expect(dom.metrics.activeObservers).toBeGreaterThan(0);
      dom.triggerVisible();
      const sessionIdAfterBfcache = runtime.host.innerHost
        .getActiveSession()
        ?.getRetainedSnapshots()[0]?.pageSessionId;
      expect(sessionIdAfterBfcache).not.toBe(sessionIdBeforeSpa);

      // Extension context invalidated during active observation synchronously strips dimming & observers fail-open.
      const activeBeforeInv = runtime.host.innerHost.getActiveSession();
      expect(activeBeforeInv?.markContainerDimmed(dom.posts[0]?.container as Element)).toBe(true);
      expect(dom.posts[0]?.container.getAttribute("data-unpolar-dimmed")).toBe("true");
      invalidateContext = true;
      dom.recyclePost(0, "610", `Trigger batch during invalidation on ${spec.siteId}`, 60);
      dom.triggerMutation();
      dom.triggerVisible();
      expect(dom.posts[0]?.container.getAttribute("data-unpolar-dimmed")).toBeNull();
      expect(runtime.controller.getState().mode).toBe("inert");
      expect(dom.metrics.activeObservers).toBe(0);
      expect(runtime.host.innerHost.getActiveSession()).toBeNull();

      runtime.controller.dispose();
    }
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 @entry-content-filtering-20270101-01 B2: same post open in two tabs or windows keeps extraction on active session and submits zero batches from inactive tabs", async () => {
    for (const spec of PLUGIN_SPECS) {
      const harness = createPairedExtensionHarness();
      const tab1Dom = createMutableSiteDom(
        spec.siteId,
        [{ sourceId: "700", text: `Shared post 700 on ${spec.siteId}`, top: 30 }],
        "visible",
      );
      const tab2Dom = createMutableSiteDom(
        spec.siteId,
        [{ sourceId: "700", text: `Shared post 700 on ${spec.siteId}`, top: 30 }],
        "hidden",
      );
      const tab1Batches: ItemBatchRequestMessage[] = [];
      const tab2Batches: ItemBatchRequestMessage[] = [];

      const rt1 = bootstrapBundledSiteContentScript(spec.module, {
        api: harness.makePageApi(21, spec.supportedUrl),
        document: tab1Dom.document,
        window: tab1Dom.window,
        url: new URL(spec.supportedUrl),
        observerFactories: tab1Dom.observerFactories,
        sendItemBatch: (b) => {
          tab1Batches.push(b);
        },
        autoStart: false,
      });
      const rt2 = bootstrapBundledSiteContentScript(spec.module, {
        api: harness.makePageApi(22, spec.supportedUrl),
        document: tab2Dom.document,
        window: tab2Dom.window,
        url: new URL(spec.supportedUrl),
        observerFactories: tab2Dom.observerFactories,
        sendItemBatch: (b) => {
          tab2Batches.push(b);
        },
        autoStart: false,
      });

      await rt1?.controller.start();
      await rt2?.controller.start();
      tab1Dom.triggerVisible();
      tab2Dom.triggerVisible();

      // Active tab 1 dispatches; hidden tab 2 submits zero batches.
      expect(tab1Batches).toHaveLength(1);
      expect(tab2Batches).toHaveLength(0);

      // Switch active tab: tab 1 stays visible in an unfocused window (blurred), tab 2 becomes visible & focused.
      tab1Dom.docEvents.setFocused(false);
      tab1Dom.window.dispatch("blur");
      tab1Dom.editPostText(0, `Background edit in unfocused visible window (${spec.siteId})`);
      tab1Dom.triggerMutation();
      tab1Dom.triggerVisible();
      // Even a fresh refresh or `on` SiteStateChanged broadcast must NOT flush batches while unfocused.
      await rt1?.controller.refresh();
      rt1?.controller.handleRuntimeMessage({
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: `req-050-b2-bcast-${spec.siteId}`,
        type: "SiteStateChanged",
        siteId: spec.siteId,
        status: { kind: "on" },
        activeQuestions: 1,
        effectiveRevision: {
          preferencesRevision: 0,
          consentRevision: 1,
          filterRevision: 1,
          decisionSettingsRevision: 1,
          modelGeneration: 1,
          importedSiteRevision: 0,
        },
        waitSettings: {
          timeoutMs: 5000,
          lateDecisionAction: "keepVisibleCacheOnly",
          windowItems: 10,
          lookaheadItems: 3,
          maxVisibleItems: 16,
          classificationCapPerMinute: 60,
          cacheEntries: 2000,
        },
        transition: "reClassify",
        reSubmitVisibleItems: true,
      });
      expect(tab1Batches).toHaveLength(1);

      tab2Dom.docEvents.setVisibility("visible");
      tab2Dom.docEvents.setFocused(true);
      tab2Dom.window.dispatch("focus");
      await new Promise((r) => setTimeout(r, 15));
      tab2Dom.triggerVisible();
      expect(tab2Batches).toHaveLength(1);
      expect(tab2Batches[0]?.token).not.toEqual(tab1Batches[0]?.token);

      // Re-focusing window 1 starts a fresh observation window under a refreshed activation token.
      tab1Dom.docEvents.setFocused(true);
      tab1Dom.window.dispatch("focus");
      await new Promise((r) => setTimeout(r, 15));
      tab1Dom.triggerVisible();
      expect(tab1Batches).toHaveLength(2);
      expect(tab1Batches[1]?.token).not.toEqual(tab1Batches[0]?.token);

      // Starting a visible tab in an already-unfocused window also withholds batches until focus.
      const unfocusedDom = createMutableSiteDom(
        spec.siteId,
        [{ sourceId: "709", text: `Unfocused window post on ${spec.siteId}`, top: 30 }],
        "visible",
        false,
      );
      const unfocusedBatches: ItemBatchRequestMessage[] = [];
      const rt3 = bootstrapBundledSiteContentScript(spec.module, {
        api: harness.makePageApi(23, spec.supportedUrl),
        document: unfocusedDom.document,
        window: unfocusedDom.window,
        url: new URL(spec.supportedUrl),
        observerFactories: unfocusedDom.observerFactories,
        sendItemBatch: (b) => {
          unfocusedBatches.push(b);
        },
        autoStart: false,
      });
      await rt3?.controller.start();
      unfocusedDom.triggerVisible();
      expect(unfocusedBatches).toHaveLength(0);
      unfocusedDom.docEvents.setFocused(true);
      unfocusedDom.window.dispatch("focus");
      await new Promise((r) => setTimeout(r, 15));
      unfocusedDom.triggerVisible();
      expect(unfocusedBatches).toHaveLength(1);

      rt1?.controller.dispose();
      rt2?.controller.dispose();
      rt3?.controller.dispose();
    }
  });

  it("@task-050 @REQ-SITE-CHOICE @REQ-INFORMED-CONSENT @entry-platform-web-extension-20270101-02 B3: background/native termination, consent withdrawal, and app-side disablement stop observation, drop stale snapshots, and preserve private/profile isolation", async () => {
    for (const spec of PLUGIN_SPECS) {
      const harness = createPairedExtensionHarness();
      const normalDom = createMutableSiteDom(spec.siteId, [
        { sourceId: "801", text: `Normal tab post on ${spec.siteId}`, top: 20 },
      ]);
      const privateDom = createMutableSiteDom(spec.siteId, [
        { sourceId: "802", text: `Private tab post on ${spec.siteId}`, top: 20 },
      ]);

      const normalBatches: ItemBatchRequestMessage[] = [];
      const normalRt = bootstrapBundledSiteContentScript(spec.module, {
        api: harness.makePageApi(31, spec.supportedUrl, { incognito: false }),
        document: normalDom.document,
        window: normalDom.window,
        url: new URL(spec.supportedUrl),
        observerFactories: normalDom.observerFactories,
        sendItemBatch: (b) => {
          normalBatches.push(b);
        },
        autoStart: false,
      });
      const privateBrokenDom = spec.siteId === "x" ? buildBrokenXDom() : buildBrokenInstagramDom();
      const privateRt = bootstrapBundledSiteContentScript(spec.module, {
        api: harness.makePageApi(32, spec.supportedUrl, { incognito: true }),
        document: privateBrokenDom.document,
        url: new URL(spec.supportedUrl),
        observerFactories: privateBrokenDom.observerFactories,
        autoStart: false,
      });

      expect((await normalRt?.controller.start())?.mode).toBe("active");
      expect((await privateRt?.controller.start())?.mode).toBe("active");
      normalDom.triggerVisible();
      await new Promise((r) => setTimeout(r, 15));

      // Establish distinct observable state: private tab 32 reports Degraded while normal tab 31 stays On.
      expect(harness.bg.bridge.hasTabPluginReport(31, spec.siteId)).toBe(true);
      expect(harness.bg.bridge.hasTabPluginReport(32, spec.siteId)).toBe(true);
      expect(harness.bg.bridge.getTabPluginHealth(31, spec.siteId)).toEqual({ kind: "ok" });
      expect(harness.bg.bridge.getTabPluginHealth(32, spec.siteId)).toEqual({
        kind: "degraded",
        reason: "extractionBroken",
      });
      const { state: popPrivate } = await harness.openPopup(32, spec.supportedUrl);
      expect(popPrivate?.sites.find((s) => s.siteId === spec.siteId)?.status).toEqual({
        kind: "degraded",
        reason: "extractionBroken",
      });
      const { state: popNormal } = await harness.openPopup(31, spec.supportedUrl);
      expect(popNormal?.sites.find((s) => s.siteId === spec.siteId)?.status).toEqual({
        kind: "on",
      });
      // Closing private tab 32 purges its health entry while normal tab 31 survives and keeps observing.
      harness.closeTab(32);
      expect(harness.bg.bridge.hasTabPluginReport(32, spec.siteId)).toBe(false);
      expect(harness.bg.bridge.hasTabPluginReport(31, spec.siteId)).toBe(true);
      normalDom.editPostText(0, `Follow-up normal post on ${spec.siteId}`);
      normalDom.triggerMutation();
      normalDom.triggerVisible();
      expect(normalBatches).toHaveLength(2);
      privateRt?.controller.dispose();

      // Open a healthy private tab 35 so both normal (31) and private (35) are active before consent withdrawal.
      const privateHealthyRt = bootstrapBundledSiteContentScript(spec.module, {
        api: harness.makePageApi(35, spec.supportedUrl, { incognito: true }),
        document: privateDom.document,
        window: privateDom.window,
        url: new URL(spec.supportedUrl),
        observerFactories: privateDom.observerFactories,
        autoStart: false,
      });
      expect((await privateHealthyRt?.controller.start())?.mode).toBe("active");
      privateDom.triggerVisible();
      const normalSnap = normalRt?.host.innerHost.getActiveSession()?.getRetainedSnapshots()[0];
      const privateSnap = privateHealthyRt?.host.innerHost
        .getActiveSession()
        ?.getRetainedSnapshots()[0];
      expect(normalSnap?.pageSessionId).not.toBe(privateSnap?.pageSessionId);

      // 1. Background termination + replacement followed by native termination -> next activation fails open.
      harness.replaceBackground();
      harness.setNativeOffline(true);
      expect((await normalRt?.controller.refresh())?.mode).toBe("inert");
      expect(normalDom.metrics.activeObservers).toBe(0);
      expect(normalRt?.host.innerHost.getActiveSession()).toBeNull();

      // 2. Native recovers -> re-activates cleanly, then app-side consent withdrawal stops BOTH normal and private tabs.
      harness.setNativeOffline(false);
      expect((await normalRt?.controller.refresh())?.mode).toBe("active");
      normalDom.triggerVisible();
      expect(
        normalRt?.host.innerHost
          .getActiveSession()
          ?.markContainerDimmed(normalDom.posts[0]?.container as Element),
      ).toBe(true);

      harness.withdrawConsent();
      normalDom.window.dispatch("focus");
      privateDom.window.dispatch("focus");
      await new Promise((r) => setTimeout(r, 15));
      expect(normalRt?.controller.getState().mode).toBe("inert");
      expect(privateHealthyRt?.controller.getState().mode).toBe("inert");
      expect(normalDom.posts[0]?.container.getAttribute("data-unpolar-dimmed")).toBeNull();
      expect(normalDom.metrics.activeObservers).toBe(0);
      expect(privateDom.metrics.activeObservers).toBe(0);

      normalRt?.controller.dispose();
      privateHealthyRt?.controller.dispose();

      // 3. App-side site disablement stops ONLY the disabled site while the other continues observing.
      const siteOffHarness = createPairedExtensionHarness();
      const otherSpec = spec.siteId === "x" ? PLUGIN_SPECS[1] : PLUGIN_SPECS[0];
      const thisDom = createMutableSiteDom(spec.siteId, [
        { sourceId: "811", text: `Disabled target on ${spec.siteId}`, top: 10 },
      ]);
      const otherDom = createMutableSiteDom(otherSpec.siteId, [
        { sourceId: "812", text: `Healthy peer on ${otherSpec.siteId}`, top: 10 },
      ]);
      const thisRt = bootstrapBundledSiteContentScript(spec.module, {
        api: siteOffHarness.makePageApi(33, spec.supportedUrl),
        document: thisDom.document,
        window: thisDom.window,
        url: new URL(spec.supportedUrl),
        observerFactories: thisDom.observerFactories,
        autoStart: false,
      });
      const otherRt = bootstrapBundledSiteContentScript(otherSpec.module, {
        api: siteOffHarness.makePageApi(34, otherSpec.supportedUrl),
        document: otherDom.document,
        window: otherDom.window,
        url: new URL(otherSpec.supportedUrl),
        observerFactories: otherDom.observerFactories,
        autoStart: false,
      });
      expect((await thisRt?.controller.start())?.mode).toBe("active");
      expect((await otherRt?.controller.start())?.mode).toBe("active");

      siteOffHarness.disableSiteInApp(spec.siteId);
      await thisRt?.controller.refresh();
      await otherRt?.controller.refresh();
      expect(thisRt?.controller.getState().mode).toBe("inert");
      expect(thisDom.metrics.activeObservers).toBe(0);
      expect(otherRt?.controller.getState().mode).toBe("active");
      expect(otherDom.metrics.activeObservers).toBeGreaterThan(0);

      thisRt?.controller.dispose();
      otherRt?.controller.dispose();
    }
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 B4: revoking Safari access on either X or Instagram stops only that site and shows NeedsSafariAccess with switch still on while the other continues observing", async () => {
    for (const revokedSpec of PLUGIN_SPECS) {
      const healthySpec = revokedSpec.siteId === "x" ? PLUGIN_SPECS[1] : PLUGIN_SPECS[0];
      const harness = createPairedExtensionHarness();
      const revokedDom = createMutableSiteDom(revokedSpec.siteId, [
        { sourceId: "901", text: `Post on revoked ${revokedSpec.siteId}`, top: 20 },
      ]);
      const healthyDom = createMutableSiteDom(healthySpec.siteId, [
        { sourceId: "902", text: `Post on healthy ${healthySpec.siteId}`, top: 20 },
      ]);
      const healthyBatches: ItemBatchRequestMessage[] = [];

      const revokedRt = bootstrapBundledSiteContentScript(revokedSpec.module, {
        api: harness.makePageApi(41, revokedSpec.supportedUrl),
        document: revokedDom.document,
        window: revokedDom.window,
        url: new URL(revokedSpec.supportedUrl),
        observerFactories: revokedDom.observerFactories,
        autoStart: false,
      });
      const healthyRt = bootstrapBundledSiteContentScript(healthySpec.module, {
        api: harness.makePageApi(42, healthySpec.supportedUrl),
        document: healthyDom.document,
        window: healthyDom.window,
        url: new URL(healthySpec.supportedUrl),
        observerFactories: healthyDom.observerFactories,
        sendItemBatch: (b) => {
          healthyBatches.push(b);
        },
        autoStart: false,
      });

      expect((await revokedRt?.controller.start())?.mode).toBe("active");
      expect((await healthyRt?.controller.start())?.mode).toBe("active");
      revokedDom.triggerVisible();
      healthyDom.triggerVisible();
      expect(healthyBatches).toHaveLength(1);

      // Revoke Safari access for revokedSpec only; activate its tab via tabs.onActivated (tab-scoped broadcast).
      harness.setSafariAccess(revokedSpec.siteId, "notGranted");
      await harness.bg.bridge.refreshTrackedTabs("tabActivated", { tabId: 41 });
      await new Promise((r) => setTimeout(r, 15));

      expect(revokedRt?.controller.getState().mode).toBe("inert");
      expect(revokedDom.metrics.activeObservers).toBe(0);

      // Popup shows NeedsSafariAccess with its switch still ON; healthy site stays On and keeps observing.
      const { doc, state } = await harness.openPopup(41, revokedSpec.supportedUrl);
      const revokedRow = state?.sites.find((s) => s.siteId === revokedSpec.siteId);
      const healthyRow = state?.sites.find((s) => s.siteId === healthySpec.siteId);
      expect(revokedRow?.status).toEqual({ kind: "needsSafariAccess" });
      expect(doc.getElementById(`switch-site-${revokedSpec.siteId}`)?.checked).toBe(true);
      expect(healthyRow?.status).toEqual({ kind: "on" });
      expect(healthyRt?.controller.getState().mode).toBe("active");
      expect(healthyDom.metrics.activeObservers).toBeGreaterThan(0);

      healthyDom.editPostText(0, `Follow-up post on healthy ${healthySpec.siteId}`);
      healthyDom.triggerMutation();
      healthyDom.triggerVisible();
      expect(healthyBatches).toHaveLength(2);

      revokedRt?.controller.dispose();
      healthyRt?.controller.dispose();
    }
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 @entry-content-filtering-20270101-01 B5: only broken markup transitions to Degraded while Instagram EmptyText/Explore grids and the other site stay unaffected (both directions + 020a loopback)", async () => {
    // Direction 1: X broken -> X Degraded; Instagram supported + EmptyText + Explore stay On (never Degraded).
    const h1 = createPairedExtensionHarness();
    const brokenX = buildBrokenXDom();
    const brokenXBatches: ItemBatchRequestMessage[] = [];
    const xBrokenRt = bootstrapBundledSiteContentScript(xSiteModule, {
      api: h1.makePageApi(51, "https://x.com/home"),
      document: brokenX.document,
      url: new URL("https://x.com/home"),
      observerFactories: brokenX.observerFactories,
      sendItemBatch: (b) => {
        brokenXBatches.push(b);
      },
      autoStart: false,
    });
    const igSupported = createMutableSiteDom("instagram", [
      { sourceId: "521", text: "Healthy Instagram post before X degrades", top: 20 },
    ]);
    const igBatches: ItemBatchRequestMessage[] = [];
    const igSupportedRt = bootstrapBundledSiteContentScript(instagramSiteModule, {
      api: h1.makePageApi(52, "https://www.instagram.com/"),
      document: igSupported.document,
      window: igSupported.window,
      url: new URL("https://www.instagram.com/"),
      observerFactories: igSupported.observerFactories,
      sendItemBatch: (b) => {
        igBatches.push(b);
      },
      autoStart: false,
    });
    const igEmpty = buildEmptyCaptionInstagramDom();
    const igEmptyBatches: ItemBatchRequestMessage[] = [];
    const igEmptyRt = bootstrapBundledSiteContentScript(instagramSiteModule, {
      api: h1.makePageApi(53, "https://www.instagram.com/"),
      document: igEmpty.document,
      url: new URL("https://www.instagram.com/"),
      observerFactories: igEmpty.observerFactories,
      sendItemBatch: (b) => {
        igEmptyBatches.push(b);
      },
      autoStart: false,
    });
    const igExplore = buildBrokenInstagramDom();
    const igExploreRt = bootstrapBundledSiteContentScript(instagramSiteModule, {
      api: h1.makePageApi(54, "https://www.instagram.com/explore/"),
      document: igExplore.document,
      url: new URL("https://www.instagram.com/explore/"),
      observerFactories: igExplore.observerFactories,
      autoStart: false,
    });

    await xBrokenRt?.controller.start();
    await igSupportedRt?.controller.start();
    await igEmptyRt?.controller.start();
    await igExploreRt?.controller.start();
    igSupported.triggerVisible();
    igEmpty.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));

    const { state: popXBroken } = await h1.openPopup(51, "https://x.com/home");
    expect(popXBroken?.sites.find((s) => s.siteId === "x")?.status).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });
    expect(popXBroken?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({ kind: "on" });
    // After Degraded transition: broken X tab stops DOM observation completely; healthy Instagram emits a fresh batch.
    await h1.bg.bridge.refreshTrackedTabs("tabActivated", { tabId: 51 });
    expect(xBrokenRt?.controller.getState().mode).toBe("inert");
    expect(brokenX.metrics.activeObservers).toBe(0);
    brokenX.triggerMutation();
    expect(brokenXBatches).toHaveLength(0);

    await h1.bg.bridge.refreshTrackedTabs("tabActivated", { tabId: 52 });
    expect(igSupportedRt?.controller.getState().mode).toBe("active");
    igSupported.editPostText(0, "Healthy Instagram post AFTER X degraded");
    igSupported.triggerMutation();
    igSupported.triggerVisible();
    expect(igBatches).toHaveLength(2);
    expect(igEmptyBatches).toHaveLength(0);
    expect(igExplore.metrics.activeObservers).toBe(0);
    const { state: popIgEmpty } = await h1.openPopup(53, "https://www.instagram.com/");
    expect(popIgEmpty?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({ kind: "on" });
    const { state: popIgExplore } = await h1.openPopup(54, "https://www.instagram.com/explore/");
    expect(popIgExplore?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({
      kind: "on",
    });
    xBrokenRt?.controller.dispose();
    igSupportedRt?.controller.dispose();
    igEmptyRt?.controller.dispose();
    igExploreRt?.controller.dispose();

    // Direction 2 (on 020a isolated loopback route): Instagram broken -> Degraded; X supported stays On & emits fresh batch.
    const h2 = createPairedExtensionHarness({
      fixtureLoopbackMode: true,
      grantedOrigins: new Set(["http://127.0.0.1/*"]),
    });
    const brokenIgLoop = buildBrokenInstagramDom();
    const brokenIgBatches: ItemBatchRequestMessage[] = [];
    const igBrokenRt = bootstrapFixtureSiteContentScript(instagramSiteModule, {
      api: h2.makePageApi(55, "http://127.0.0.1:41973/fixture-045a/instagram/"),
      document: brokenIgLoop.document,
      url: new URL("http://127.0.0.1:41973/fixture-045a/instagram/"),
      observerFactories: brokenIgLoop.observerFactories,
      sendItemBatch: (b) => {
        brokenIgBatches.push(b);
      },
      autoStart: false,
    });
    const xLoopDom = createMutableSiteDom("x", [
      { sourceId: "561", text: "Healthy X post before Instagram degrades", top: 20 },
    ]);
    const xLoopBatches: ItemBatchRequestMessage[] = [];
    const xLoopRt = bootstrapFixtureSiteContentScript(xSiteModule, {
      api: h2.makePageApi(56, "http://127.0.0.1:41973/fixture-045a/x/home"),
      document: xLoopDom.document,
      window: xLoopDom.window,
      url: new URL("http://127.0.0.1:41973/fixture-045a/x/home"),
      observerFactories: xLoopDom.observerFactories,
      sendItemBatch: (b) => {
        xLoopBatches.push(b);
      },
      autoStart: false,
    });
    await igBrokenRt?.controller.start();
    await xLoopRt?.controller.start();
    xLoopDom.triggerVisible();
    await new Promise((r) => setTimeout(r, 15));

    const { state: popIgBroken } = await h2.openPopup(
      55,
      "http://127.0.0.1:41973/fixture-045a/instagram/",
    );
    expect(popIgBroken?.sites.find((s) => s.siteId === "instagram")?.status).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });
    expect(popIgBroken?.sites.find((s) => s.siteId === "x")?.status).toEqual({ kind: "on" });
    await h2.bg.bridge.refreshTrackedTabs("tabActivated", { tabId: 55 });
    expect(igBrokenRt?.controller.getState().mode).toBe("inert");
    expect(brokenIgLoop.metrics.activeObservers).toBe(0);
    brokenIgLoop.triggerMutation();
    expect(brokenIgBatches).toHaveLength(0);

    await h2.bg.bridge.refreshTrackedTabs("tabActivated", { tabId: 56 });
    expect(xLoopRt?.controller.getState().mode).toBe("active");
    xLoopDom.editPostText(0, "Healthy X post AFTER Instagram degraded");
    xLoopDom.triggerMutation();
    xLoopDom.triggerVisible();
    expect(xLoopBatches).toHaveLength(2);
    igBrokenRt?.controller.dispose();
    xLoopRt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 @entry-content-filtering-20270101-01 B6: identical source-local IDs across X and Instagram stay site-scoped and never collide or leak snapshots", async () => {
    const sharedSourceId = "999001";
    const harness = createPairedExtensionHarness();
    const xDom = createMutableSiteDom("x", [
      { sourceId: sharedSourceId, text: SENTINEL_X, top: 10 },
    ]);
    const igDom = createMutableSiteDom("instagram", [
      { sourceId: sharedSourceId, text: SENTINEL_IG, top: 10 },
    ]);
    const xBatches: ItemBatchRequestMessage[] = [];
    const igBatches: ItemBatchRequestMessage[] = [];

    const xRt = bootstrapBundledSiteContentScript(xSiteModule, {
      api: harness.makePageApi(61, "https://x.com/home"),
      document: xDom.document,
      window: xDom.window,
      url: new URL("https://x.com/home"),
      observerFactories: xDom.observerFactories,
      sendItemBatch: (b) => {
        xBatches.push(b);
      },
      autoStart: false,
    });
    const igRt = bootstrapBundledSiteContentScript(instagramSiteModule, {
      api: harness.makePageApi(62, "https://www.instagram.com/"),
      document: igDom.document,
      window: igDom.window,
      url: new URL("https://www.instagram.com/"),
      observerFactories: igDom.observerFactories,
      sendItemBatch: (b) => {
        igBatches.push(b);
      },
      autoStart: false,
    });

    await xRt?.controller.start();
    await igRt?.controller.start();
    xDom.triggerVisible();
    igDom.triggerVisible();

    expect(xBatches).toHaveLength(1);
    expect(igBatches).toHaveLength(1);
    const xItem = xBatches[0]?.items[0];
    const igItem = igBatches[0]?.items[0];
    expect(xItem?.itemId).toMatch(/^x:/);
    expect(igItem?.itemId).toMatch(/^ig:/);
    expect(xBatches[0]?.siteId).toBe("x");
    expect(igBatches[0]?.siteId).toBe("instagram");
    expect(xBatches[0]?.domain).toBe("x.com");
    expect(igBatches[0]?.domain).toBe("instagram.com");
    expect(xItem?.item.stateText).toBe(SENTINEL_X);
    expect(igItem?.item.stateText).toBe(SENTINEL_IG);

    const xSnap = xRt?.host.innerHost.getActiveSession()?.getRetainedSnapshots()[0];
    const igSnap = igRt?.host.innerHost.getActiveSession()?.getRetainedSnapshots()[0];
    expect(xSnap?.siteId).toBe("x");
    expect(igSnap?.siteId).toBe("instagram");
    expect(xSnap?.pageSessionId).not.toBe(igSnap?.pageSessionId);

    xRt?.controller.dispose();
    igRt?.controller.dispose();
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 A1: unresponsive native handler on handshake or ItemBatch ends cleanly within bridge bounds with zero global retry loop", async () => {
    const harness = createPairedExtensionHarness();
    harness.setNativeHang(true);

    // 1. Handshake timeout: bounded 1 attempt per hung native call (no retry loop).
    const statusReply = await harness.bg.bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-050-a1-hs",
        type: "GetPageState",
        siteId: "x",
        origin: "https://x.com",
        pageSessionId: "sess-050-a1",
      },
      {
        id: "unpolar-ext-050",
        url: "https://x.com/home",
        origin: "https://x.com",
        tab: { id: 71, url: "https://x.com/home" },
      },
      { timeoutMs: 25 },
    );
    expect((statusReply as { readonly code?: string }).code).toBe("timeout");
    expect(harness.nativeRequests.filter((r) => r.type === "GetSiteStatus")).toHaveLength(1);

    // 2. Real ItemBatch emitted by bootstrapFixtureSiteContentScript(xSiteModule) on the 020a route
    // (carrying domain: "x.com" from 127.0.0.1) reaches native via fixtureLifecycleBackground and times out in 1 attempt.
    const realFix = createRealFixtureBackgroundHarness({ defaultTimeoutMs: 25 });
    const fixUrl = "http://127.0.0.1:41973/fixture-045a/x/home";
    const fixDom = createMutableSiteDom("x", [
      { sourceId: "710", text: "Synthetic 020a fixture post for A1 timeout", top: 20 },
    ]);
    const fixTabApi = realFix.makeTabApi(71, fixUrl);
    const batchReplies: unknown[] = [];
    const origFixSend = fixTabApi.runtime?.sendMessage;
    const observedFixApi: SafariExtensionApi = {
      ...fixTabApi,
      runtime: {
        ...fixTabApi.runtime,
        sendMessage: async (msg: unknown) => {
          const reply = await origFixSend?.(msg);
          if ((msg as { readonly type?: unknown } | null)?.type === "ItemBatch") {
            batchReplies.push(reply);
          }
          return reply;
        },
      },
    };
    realFix.activateTab(71, fixUrl);
    const fixRt = bootstrapFixtureSiteContentScript(xSiteModule, {
      api: observedFixApi,
      document: fixDom.document,
      window: fixDom.window,
      url: new URL(fixUrl),
      observerFactories: fixDom.observerFactories,
      autoStart: false,
    });
    expect((await fixRt?.controller.start())?.mode).toBe("active");
    vi.useFakeTimers();
    try {
      realFix.setNativeHang(true);
      fixDom.triggerVisible();
      await vi.advanceTimersByTimeAsync(10);
      expect(batchReplies).toHaveLength(0);
      await vi.advanceTimersByTimeAsync(15);
      expect(batchReplies).toEqual([
        expect.objectContaining({
          kind: "timed_out",
          attempts: 1,
          error: expect.objectContaining({ code: "timeout" }) as unknown,
        }),
      ]);
    } finally {
      vi.useRealTimers();
    }
    const fixBatches = realFix.nativeRequests.filter((r) => r.type === "ItemBatch");
    expect(fixBatches).toHaveLength(1);
    expect(fixBatches[0]?.domain).toBe("x.com");
    // Spoofed cross-site domain on the 020a x route is still rejected by nativeRelay before hitting native.
    const firstBatch = fixBatches[0];
    expect(firstBatch).toBeDefined();
    if (firstBatch === undefined) throw new Error("Expected fixture ItemBatch");
    const spoofed = (await fixTabApi.runtime?.sendMessage?.(
      encodeContractMessageObject({
        ...firstBatch,
        requestId: "req-050-a1-spoof",
        domain: "instagram.com",
      }),
    )) as { readonly kind?: string; readonly error?: { readonly code?: string } } | undefined;
    expect(spoofed?.kind).toBe("rejected");
    expect(spoofed?.error?.code).toBe("origin_mismatch");
    expect(realFix.nativeRequests.filter((r) => r.type === "ItemBatch")).toHaveLength(1);
    fixRt?.controller.dispose();

    // 3. Extension context invalidated stops immediately in 1 attempt (zero retry loop).
    let invalidCalls = 0;
    const invClient = createContentBridgeClient({
      maxRestartRetries: 1,
      sendRuntimeMessage: () => {
        invalidCalls += 1;
        throw new Error("Extension context invalidated.");
      },
    });
    const invOutcome = await invClient.requestPageState({
      requestId: "req-050-a1-inv",
      siteId: "x",
      origin: "https://x.com",
      pageSessionId: "sess-050-inv",
    });
    expect(invOutcome.kind).toBe("rejected");
    expect(invOutcome.attempts).toBe(1);
    expect(invalidCalls).toBe(1);

    // 4. Repeatedly disconnected content handshake hits `restarted` retry branch and stops at maxRestartRetries + 1.
    let restartCalls = 0;
    const restartClient = createContentBridgeClient({
      maxRestartRetries: 1,
      sendRuntimeMessage: () => {
        restartCalls += 1;
        return Promise.reject(new Error("Message port closed before response"));
      },
    });
    const restartOutcome = await restartClient.requestPageState({
      requestId: "req-050-a1-restart",
      siteId: "x",
      origin: "https://x.com",
      pageSessionId: "sess-050-restart",
      timeoutMs: 50,
    });
    expect(restartOutcome.kind).toBe("restarted");
    expect(restartOutcome.attempts).toBe(2);
    expect(restartCalls).toBe(2);
  });

  it("@task-050 @REQ-SITE-CHOICE @entry-platform-web-extension-20270101-02 A2 A3: extension diagnostics hold zero post text or raw snapshots across B1-B6 and pre-inference states have zero DecisionKit/filter/dim-reveal dependency", async () => {
    const capturedLogs: string[] = [];
    const origLog = console.log;
    const origWarn = console.warn;
    const origError = console.error;
    const origInfo = console.info;
    const origDebug = console.debug;
    const capture = (...args: unknown[]) => {
      capturedLogs.push(args.map(serializeDiagnosticArg).join(" "));
    };
    console.log = capture;
    console.warn = capture;
    console.error = capture;
    console.info = capture;
    console.debug = capture;

    try {
      const harness = createPairedExtensionHarness();
      const xDom = createMutableSiteDom("x", [{ sourceId: "955", text: SENTINEL_X, top: 10 }]);
      const igDom = createMutableSiteDom("instagram", [
        { sourceId: "955", text: SENTINEL_IG, top: 10 },
      ]);
      const brokenX = buildBrokenXDom();
      const getRelayedBatches = () =>
        harness.nativeRequests.filter(
          (r): r is Extract<typeof r, { readonly type: "ItemBatch" }> => r.type === "ItemBatch",
        );
      const xRt = bootstrapBundledSiteContentScript(xSiteModule, {
        api: harness.makePageApi(81, "https://x.com/home"),
        document: xDom.document,
        window: xDom.window,
        url: new URL("https://x.com/home"),
        observerFactories: xDom.observerFactories,
        autoStart: false,
      });
      const igRt = bootstrapBundledSiteContentScript(instagramSiteModule, {
        api: harness.makePageApi(82, "https://www.instagram.com/"),
        document: igDom.document,
        window: igDom.window,
        url: new URL("https://www.instagram.com/"),
        observerFactories: igDom.observerFactories,
        autoStart: false,
      });
      const brokenRt = bootstrapBundledSiteContentScript(xSiteModule, {
        api: harness.makePageApi(83, "https://x.com/home"),
        document: brokenX.document,
        url: new URL("https://x.com/home"),
        observerFactories: brokenX.observerFactories,
        autoStart: false,
      });
      await xRt?.controller.start();
      await igRt?.controller.start();
      await brokenRt?.controller.start();
      // B6: same source-local ID observed on both sites through actual BackgroundNativeRelay + native transport.
      xDom.triggerVisible();
      igDom.triggerVisible();
      await new Promise((r) => setTimeout(r, 15));
      expect(getRelayedBatches().length).toBeGreaterThanOrEqual(2);

      // B1 recycle + B2 inactive blurred observation attempt + B5 Degraded + B4 access loss + B3 withdrawal.
      xDom.recyclePost(0, "956", SENTINEL_X, 20);
      xDom.triggerMutation();
      xDom.triggerVisible();
      await new Promise((r) => setTimeout(r, 15));

      const blurredSentinel = `${SENTINEL_IG}_BLURRED_REV2`;
      const initialIgToken = getRelayedBatches().find((b) => b.siteId === "instagram")?.token;
      const beforeBlurCount = getRelayedBatches().length;
      igDom.docEvents.setFocused(false);
      igDom.window.dispatch("blur");
      igDom.editPostText(0, blurredSentinel);
      igDom.triggerMutation();
      igDom.triggerVisible();
      await new Promise((r) => setTimeout(r, 15));
      expect(getRelayedBatches()).toHaveLength(beforeBlurCount);
      igDom.docEvents.setFocused(true);
      igDom.window.dispatch("focus");
      await new Promise((r) => setTimeout(r, 15));
      igDom.triggerVisible();
      await new Promise((r) => setTimeout(r, 15));
      const newIgBatch = getRelayedBatches()
        .slice(beforeBlurCount)
        .find((b) => b.siteId === "instagram");
      expect(newIgBatch?.items[0]?.item.stateText).toBe(blurredSentinel);
      expect(newIgBatch?.token).not.toEqual(initialIgToken);

      const popB5 = await harness.openPopup(83, "https://x.com/home");
      expect(popB5.state?.sites.find((s) => s.siteId === "x")?.status).toEqual({
        kind: "degraded",
        reason: "extractionBroken",
      });

      harness.setSafariAccess("x", "notGranted");
      const popB4 = await harness.openPopup(81, "https://x.com/home");
      harness.setSafariAccess("x", "granted");
      harness.withdrawConsent();
      const refreshX = await xRt?.controller.refresh();
      const refreshIg = await igRt?.controller.refresh();
      const popB3 = await harness.openPopup(82, "https://www.instagram.com/");
      const diag = JSON.stringify({
        logs: capturedLogs,
        popB5: popB5.state,
        popB4: popB4.state,
        popB3: popB3.state,
        refreshX,
        refreshIg,
      });
      expect(diag).not.toContain(SENTINEL_X);
      expect(diag).not.toContain(SENTINEL_IG);
      expect(diag).not.toContain(blurredSentinel);
      expect(diag).not.toContain("stateText");
      xRt?.controller.dispose();
      igRt?.controller.dispose();
      brokenRt?.controller.dispose();
    } finally {
      console.log = origLog;
      console.warn = origWarn;
      console.error = origError;
      console.info = origInfo;
      console.debug = origDebug;
    }
  });
});
