/**
 * Behavioral & architecture tests for task 038: per-tab `ReportPluginHealth`,
 * JS `Paused(warmingUp)` precedence-safe fallback, `MarkSeen` control relay, and A2 native-only boundary
 * (@task-038, @REQ-SITE-CHOICE, @entry-platform-web-extension-20261227-01).
 */

import { describe, expect, it } from "vitest";

import type {
  ConsentStatus,
  NativeRequestMessage,
  NativeResponseMessage,
  SiteStatus,
} from "@unpolar/shared-contracts";

import { createSafariNativeTransport } from "../src/background/batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { initializeInertBackground } from "../src/background/index.js";
import { createSiteStatusCoordinator } from "../src/background/siteStatusCoordinator.js";
import type { ExtensionMessageSender, SafariExtensionApi } from "../src/browserApi.js";

const ZERO_REVISION = {
  preferencesRevision: 0,
  consentRevision: 1,
  filterRevision: 0,
  decisionSettingsRevision: 0,
  modelGeneration: 0,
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

function makeSender(tabId: number | undefined, host = "alpha.example"): ExtensionMessageSender {
  const origin = ["https:", "", host].join("/");
  return {
    id: "ext-unpolar",
    origin,
    url: `${origin}/feed`,
    ...(tabId === undefined ? {} : { tab: { id: tabId, url: `${origin}/feed`, incognito: false } }),
  };
}

describe("038 Background plugin health, warmingUp fallback, and A2 native-only storage @task-038", () => {
  it("caches per-tab ReportPluginHealth and passes it to GetSiteStatus until tab closes @task-038 @REQ-SITE-CHOICE", async () => {
    const capturedRequests: NativeRequestMessage[] = [];
    const transport = createSafariNativeTransport(undefined, {
      invokeNative: (_app, rawMsg) => {
        const req = rawMsg as NativeRequestMessage;
        capturedRequests.push(req);
        if (req.type === "GetSiteStatus") {
          const reply: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "GetSiteStatusResponse",
            effectiveRevision: ZERO_REVISION,
            consentStatus: "current",
            globalFilteringEnabled: true,
            modelReadiness: { kind: "ready" },
            waitSettings: DEFAULT_WAIT,
            sites: req.safariAccess.map((entry) => {
              const health = req.pluginHealth.find((h) => h.siteId === entry.siteId)?.health;
              return {
                siteId: entry.siteId,
                status:
                  health !== undefined && health.kind === "degraded"
                    ? { kind: "degraded", reason: health.reason }
                    : { kind: "on" },
                activeQuestions: 1,
                isNew: false,
              };
            }),
            importedSites: [],
          };
          return Promise.resolve(reply);
        }
        return Promise.reject(new Error("unexpected_op"));
      },
    });

    const bridge = createBackgroundBridgeAdapter({
      transport,
      instanceId: "bg-038",
      expectedExtensionId: "ext-unpolar",
    });
    const senderTab7 = makeSender(7, "alpha.example");
    const senderTab9 = makeSender(9, "alpha.example");
    const senderNoTab = makeSender(undefined, "alpha.example");

    const reportAck = await bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-038-health-1",
        type: "ReportPluginHealth",
        siteId: "alpha",
        pageSessionId: "ps-7",
        health: { kind: "degraded", reason: "extractionBroken" },
      },
      senderTab7,
    );
    expect(reportAck).toEqual({ ok: true, requestId: "req-038-health-1" });
    expect(capturedRequests).toHaveLength(0);

    // Tab-less senders must not cross-contaminate shared health state.
    await bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-038-health-notab",
        type: "ReportPluginHealth",
        siteId: "alpha",
        pageSessionId: "ps-notab",
        health: { kind: "degraded", reason: "slowDevice" },
      },
      senderNoTab,
    );
    expect(bridge.getTabPluginHealth(undefined, "alpha")).toEqual({ kind: "ok" });

    // Tab 7 receives its degraded pluginHealth; tab 9 stays healthy.
    const tab7Reply = await bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-038-ps-7",
        type: "GetPageState",
        siteId: "alpha",
        origin: senderTab7.origin,
        pageSessionId: "ps-7",
      },
      senderTab7,
    );
    expect((tab7Reply as { status?: unknown }).status).toEqual({
      kind: "degraded",
      reason: "extractionBroken",
    });

    const tab9Reply = await bridge.handleContentMessage(
      {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: "req-038-ps-9",
        type: "GetPageState",
        siteId: "alpha",
        origin: senderTab9.origin,
        pageSessionId: "ps-9",
      },
      senderTab9,
    );
    expect((tab9Reply as { status?: unknown }).status).toEqual({ kind: "on" });

    // Closing tab 7 clears its cached pluginHealth.
    bridge.clearTabHealth(7);
    expect(bridge.getTabPluginHealth(7, "alpha")).toEqual({ kind: "ok" });
  });

  it("enforces section 6/7 Paused precedence and preserves activeQuestions/isNew during JS warmingUp fallback @task-038 @REQ-SITE-CHOICE", async () => {
    const sentNativeOps: string[] = [];
    let currentConsent: ConsentStatus = "current";
    let currentGlobalFiltering = true;
    let currentSiteStatus: SiteStatus = { kind: "on" };

    const transport = createSafariNativeTransport(undefined, {
      invokeNative: (_app, rawMsg) => {
        const req = rawMsg as NativeRequestMessage;
        sentNativeOps.push(req.type);
        if (req.type === "GetSiteStatus") {
          const reply: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "GetSiteStatusResponse",
            effectiveRevision: ZERO_REVISION,
            consentStatus: currentConsent,
            globalFilteringEnabled: currentGlobalFiltering,
            modelReadiness: { kind: "ready" },
            waitSettings: DEFAULT_WAIT,
            sites: [
              {
                siteId: "alpha",
                status: currentSiteStatus,
                activeQuestions: 2,
                isNew: true,
              },
            ],
            importedSites: [],
          };
          return Promise.resolve(reply);
        }
        if (req.type === "MarkSeen") {
          const reply: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "MarkSeenAck",
            markedSiteIds: req.siteIds,
          };
          return Promise.resolve(reply);
        }
        return Promise.reject(new Error("unexpected_op"));
      },
    });

    const coordinator = createSiteStatusCoordinator({
      transport,
      instanceId: "bg-038-coord",
      getTabPluginHealth: () => ({ kind: "ok" }),
    });

    // Before any native reply, warmingUp fails closed to Paused(agreementMissing) with 0 native calls.
    coordinator.setWarmingUp(true);
    const coldWarm = await coordinator.querySiteStatus({
      requestId: "req-038-warm-cold",
      safariAccess: [{ siteId: "alpha", access: "granted" }],
      tabId: 1,
    });
    expect(sentNativeOps).toHaveLength(0);
    if (coldWarm.kind === "ok" && coldWarm.value.type === "GetSiteStatusResponse") {
      expect(coldWarm.value.consentStatus).toBe("missing");
      expect(coldWarm.value.sites[0]?.status).toEqual({
        kind: "paused",
        reason: "agreementMissing",
      });
    }

    // After native confirms current consent and global filtering on, warmingUp returns Paused(warmingUp)
    // while preserving cached activeQuestions and isNew with 0 native calls.
    coordinator.setWarmingUp(false);
    const liveOutcome = await coordinator.querySiteStatus({
      requestId: "req-038-live-1",
      safariAccess: [{ siteId: "alpha", access: "granted" }],
      tabId: 1,
    });
    expect(liveOutcome.kind).toBe("ok");

    coordinator.setWarmingUp(true);
    const warmAfterReady = await coordinator.querySiteStatus({
      requestId: "req-038-warm-ready",
      safariAccess: [{ siteId: "alpha", access: "granted" }],
      tabId: 1,
    });
    expect(sentNativeOps).toEqual(["GetSiteStatus"]);
    if (warmAfterReady.kind === "ok" && warmAfterReady.value.type === "GetSiteStatusResponse") {
      expect(warmAfterReady.value.sites[0]?.status).toEqual({
        kind: "paused",
        reason: "warmingUp",
      });
      expect(warmAfterReady.value.sites[0]?.activeQuestions).toBe(2);
      expect(warmAfterReady.value.sites[0]?.isNew).toBe(true);
    }

    // Higher-precedence Paused reasons (e.g. locked, needsPreparation, filteringOff) must never be
    // overridden by warmingUp.
    for (const higher of [
      {
        consent: "current" as const,
        global: true,
        status: { kind: "paused", reason: "locked" } as const,
      },
      {
        consent: "current" as const,
        global: false,
        status: { kind: "paused", reason: "filteringOff" } as const,
      },
      {
        consent: "current" as const,
        global: true,
        status: { kind: "paused", reason: "needsPreparation" } as const,
      },
      {
        consent: "missing" as const,
        global: true,
        status: { kind: "paused", reason: "agreementMissing" } as const,
      },
    ]) {
      currentConsent = higher.consent;
      currentGlobalFiltering = higher.global;
      currentSiteStatus = higher.status;
      coordinator.setWarmingUp(false);
      await coordinator.querySiteStatus({
        requestId: `req-038-seed-${higher.status.reason}`,
        safariAccess: [{ siteId: "alpha", access: "granted" }],
        tabId: 1,
      });
      coordinator.setWarmingUp(true);
      const duringWarm = await coordinator.querySiteStatus({
        requestId: `req-038-warm-${higher.status.reason}`,
        safariAccess: [{ siteId: "alpha", access: "granted" }],
        tabId: 1,
      });
      if (duringWarm.kind === "ok" && duringWarm.value.type === "GetSiteStatusResponse") {
        expect(duringWarm.value.sites[0]?.status).toEqual(higher.status);
      }
    }

    const markOutcome = await coordinator.markSeen("req-038-mark-1", ["alpha"]);
    expect(markOutcome.kind).toBe("ok");
    expect(sentNativeOps[sentNativeOps.length - 1]).toBe("MarkSeen");
  });

  it("A2: reads preferences strictly over the native route with zero browser storage access @task-038 @REQ-SITE-CHOICE", () => {
    let storageReads = 0;
    let storageWrites = 0;
    let removedListenerRegistered = false;
    const spyApi: SafariExtensionApi = {
      runtime: {
        id: "ext-unpolar",
        onInstalled: { addListener: () => undefined },
        onMessage: { addListener: () => undefined },
      },
      tabs: {
        onRemoved: {
          addListener: () => {
            removedListenerRegistered = true;
          },
        },
      },
      storage: {
        session: {
          get: () => {
            storageReads += 1;
            return Promise.resolve({});
          },
          set: () => {
            storageWrites += 1;
            return Promise.resolve();
          },
        },
      },
    };

    initializeInertBackground(spyApi);
    expect(removedListenerRegistered).toBe(true);
    expect(storageReads).toBe(0);
    expect(storageWrites).toBe(0);
  });

  it("cold warmingUp fallback emits complete 7-field DecisionWaitSettingsDTO v2 defaults @task-040a @REQ-EFFICIENCY @entry-platform-web-extension-20261230-02", async () => {
    const transport = createSafariNativeTransport(undefined, {
      invokeNative: () => Promise.reject(new Error("should_not_call_native")),
    });
    const coordinator = createSiteStatusCoordinator({
      transport,
      instanceId: "bg-040a-wait-defaults",
      getTabPluginHealth: () => ({ kind: "ok" }),
    });
    coordinator.setWarmingUp(true);
    const reply = await coordinator.querySiteStatus({
      requestId: "req-040a-wait-defaults",
      safariAccess: [{ siteId: "alpha", access: "granted" }],
      tabId: 1,
    });
    expect(reply.kind).toBe("ok");
    if (reply.kind === "ok" && reply.value.type === "GetSiteStatusResponse") {
      expect(reply.value.waitSettings).toEqual(DEFAULT_WAIT);
    }
  });
});
