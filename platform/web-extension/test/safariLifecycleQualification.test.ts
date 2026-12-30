/**
 * Native Vitest behavioral verification for Task 023 Safari lifecycle assumptions (B1-B6, A3).
 * @task-023 @REQ-SITE-CHOICE @entry-platform-web-extension-20261225-01
 */

import { describe, expect, it } from "vitest";

import type {
  EffectiveStateRevision,
  NativeRequestMessage,
  NativeResponseMessage,
  SiteStatus,
} from "@unpolar/shared-contracts";

import { createLifecycleFreshnessCoordinator } from "../src/background/lifecycleFreshness.js";
import type { NativeTransport } from "../src/background/batching/nativeTransport.js";
import type { SafariExtensionApi } from "../src/browserApi.js";

interface DurableFixtureState {
  preferencesRevision: number;
  siteOn: boolean;
}

function makeRevision(preferencesRevision: number): EffectiveStateRevision {
  return {
    preferencesRevision,
    consentRevision: 1,
    filterRevision: 1,
    decisionSettingsRevision: 0,
    modelGeneration: 0,
    importedSiteRevision: 0,
  };
}

function makeStatusResponse(
  requestId: string,
  state: DurableFixtureState,
): Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }> {
  const status: SiteStatus = state.siteOn ? { kind: "on" } : { kind: "off" };
  return {
    schemaVersion: "1.0.0",
    requiredCapabilities: [],
    requestId,
    type: "GetSiteStatusResponse",
    effectiveRevision: makeRevision(state.preferencesRevision),
    consentStatus: "current",
    globalFilteringEnabled: state.siteOn,
    modelReadiness: { kind: "ready" },
    waitSettings: {
      timeoutMs: 5000,
      lateDecisionAction: "keepVisibleCacheOnly",
      windowItems: 10,
      lookaheadItems: 3,
      maxVisibleItems: 16,
      classificationCapPerMinute: 60,
      cacheEntries: 2000,
    },
    sites: [
      {
        siteId: "fixture-loopback",
        status,
        activeQuestions: state.siteOn ? 1 : 0,
        isNew: false,
      },
    ],
    importedSites: [],
  };
}

function createFakeNativeTransport(
  durableState: DurableFixtureState,
  opts: {
    readonly serializeWarmup?: boolean;
    readonly warmupDelayMs?: number;
    readonly statusDelayMs?: number;
  } = {},
): {
  readonly transport: NativeTransport;
  readonly requests: NativeRequestMessage[];
} {
  const requests: NativeRequestMessage[] = [];
  let serialChain: Promise<void> = Promise.resolve();

  const execute = async (request: NativeRequestMessage): Promise<NativeResponseMessage> => {
    requests.push(request);
    if (request.type === "Warmup") {
      if ((opts.warmupDelayMs ?? 0) > 0) {
        await new Promise<void>((r) => setTimeout(r, opts.warmupDelayMs));
      }
      return {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: request.requestId,
        type: "WarmupResponse",
        token: request.token,
        readiness: { kind: "ready" },
        effectiveRevision: makeRevision(durableState.preferencesRevision),
      };
    }
    if (request.type === "GetSiteStatus") {
      if ((opts.statusDelayMs ?? 0) > 0) {
        await new Promise<void>((r) => setTimeout(r, opts.statusDelayMs));
      }
      return makeStatusResponse(request.requestId, durableState);
    }
    if (request.type === "Supersede") {
      return {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: request.requestId,
        type: "SupersedeAck",
        token: request.token,
      };
    }
    if (request.type === "ItemBatch") {
      const current =
        durableState.siteOn &&
        request.expectedEffectiveRevision.preferencesRevision === durableState.preferencesRevision;
      return {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: request.requestId,
        type: "ItemBatchResponse",
        token: request.token,
        effectiveRevision: makeRevision(durableState.preferencesRevision),
        results: request.items.map((item) => ({
          itemId: item.itemId,
          sightingId: item.sightingId,
          contentRevision: item.contentRevision,
          decision: current
            ? { kind: "visible", observations: [] }
            : { kind: "undecided", reason: "staleRevision" },
        })),
        stateTransition: current ? null : "stopAndReveal",
      };
    }
    throw new Error(`Unexpected request type: ${request.type}`);
  };

  const transport: NativeTransport = {
    async send(request) {
      if (opts.serializeWarmup === true) {
        const previous = serialChain;
        let release: () => void = () => undefined;
        serialChain = new Promise<void>((resolve) => {
          release = resolve;
        });
        await previous;
        try {
          const value = await execute(request);
          return { kind: "ok", value, attempts: 1 };
        } finally {
          release();
        }
      }
      const value = await execute(request);
      return { kind: "ok", value, attempts: 1 };
    },
  };
  return { transport, requests };
}

describe("Task 023 Safari lifecycle freshness qualification (@task-023)", () => {
  it("B1 probes permissions.contains, action.setBadgeText('!'), and confirms zero optional host grants (@task-023)", async () => {
    const durable: DurableFixtureState = { preferencesRevision: 1, siteOn: true };
    const { transport } = createFakeNativeTransport(durable);
    let badgeText = "";
    const fixtureOrigin = ["http:", "", "127.0.0.1", "*"].join("/");
    const fakeApi: SafariExtensionApi = {
      runtime: {
        getManifest: () => ({
          manifest_version: 3,
          permissions: ["nativeMessaging", "storage", "tabs"],
          host_permissions: [fixtureOrigin],
        }),
      },
      permissions: {
        contains: ({ origins }) => Promise.resolve(origins?.[0] === fixtureOrigin),
      },
      action: {
        setBadgeText: ({ text }) => {
          badgeText = text;
          return Promise.resolve();
        },
        getBadgeText: () => Promise.resolve(badgeText),
      },
      windows: {
        WINDOW_ID_NONE: -1,
        onFocusChanged: { addListener: () => undefined },
      },
      tabs: {
        onActivated: { addListener: () => undefined },
      },
    };

    const coordinator = createLifecycleFreshnessCoordinator({
      transport,
      instanceId: "bg-b1-1",
      api: fakeApi,
    });
    const probe = await coordinator.probePermissionsAndBadge({ fromPopup: true });
    expect(probe.hasPermissionsContains).toBe(true);
    expect(probe.badgeSetOk).toBe(true);
    expect(probe.badgeReadBack).toBe("!");
    expect(badgeText).toBe("");
    expect(probe.manifestHasOptionalHostPermissions).toBe(false);
    expect(probe.windowIdNoneValue).toBe(-1);
    expect(coordinator.getTraceSnapshot().popupOpenedCount).toBe(1);
  });

  it("B2 classifies concurrent vs serialized sendNativeMessage delivery and records windows.WINDOW_ID_NONE (@task-023)", async () => {
    const durable: DurableFixtureState = { preferencesRevision: 1, siteOn: true };
    const concurrentEnv = createFakeNativeTransport(durable, {
      serializeWarmup: false,
      warmupDelayMs: 40,
      statusDelayMs: 1,
    });
    const concurrentCoord = createLifecycleFreshnessCoordinator({
      transport: concurrentEnv.transport,
      instanceId: "bg-b2-conc",
      delayMs: (ms) => new Promise<void>((r) => setTimeout(r, Math.min(ms, 5))),
    });
    const concRes = await concurrentCoord.runConcurrentNativeProbe("r1", 40);
    expect(concRes.observedConcurrency).toBe("concurrent");
    expect(concRes.popupStatusDuringWarmup).toBe("paused.warmingUp");

    const serializedEnv = createFakeNativeTransport(durable, {
      serializeWarmup: true,
      warmupDelayMs: 30,
      statusDelayMs: 1,
    });
    const serializedCoord = createLifecycleFreshnessCoordinator({
      transport: serializedEnv.transport,
      instanceId: "bg-b2-ser",
      api: { windows: { WINDOW_ID_NONE: -1 } },
      delayMs: (ms) => new Promise<void>((r) => setTimeout(r, Math.min(ms, 5))),
    });
    const serRes = await serializedCoord.runConcurrentNativeProbe("r2", 30);
    expect(serRes.observedConcurrency).toBe("serialized");
    expect(serRes.popupStatusDuringWarmup).toBe("paused.warmingUp");

    await serializedCoord.handleLifecycleTrigger("windows.onFocusChanged", { windowId: -1 });
    await serializedCoord.handleLifecycleTrigger("windows.onFocusChanged", { windowId: 42 });
    const trace = serializedCoord.getTraceSnapshot();
    expect(trace.observedWindowIdNone).toBe(true);
    expect(trace.observedWindowIds).toEqual([-1, 42]);
  });

  it("B3 applies macOS side-by-side app changes via coalesced focus refresh and native stale ItemBatch rejection (@task-023 @REQ-SITE-CHOICE)", async () => {
    const durable: DurableFixtureState = { preferencesRevision: 1, siteOn: true };
    const { transport, requests } = createFakeNativeTransport(durable, { statusDelayMs: 10 });
    const broadcasts: Array<{ tabId: number; msg: Readonly<Record<string, unknown>> }> = [];
    const coordinator = createLifecycleFreshnessCoordinator({
      transport,
      instanceId: "bg-b3",
      onBroadcastToTab: (tabId, msg) => {
        broadcasts.push({ tabId, msg });
        return Promise.resolve();
      },
    });

    const initial = await coordinator.handleFreshPageState({
      requestId: "req-023-b3-1",
      siteId: "fixture-loopback",
      pageSessionId: "sess-b3-1",
      tabId: 101,
    });
    expect(initial?.pageState.status.kind).toBe("on");

    // Containing app writes rev 2 (site off) while Safari remains visible side-by-side.
    durable.preferencesRevision = 2;
    durable.siteOn = false;

    // Concurrent focus events coalesce to at most 1 native GetSiteStatus check.
    const countBefore = requests.filter((r) => r.type === "GetSiteStatus").length;
    const [focusA, focusB] = await Promise.all([
      coordinator.handleLifecycleTrigger("windows.onFocusChanged", { windowId: 7, tabId: 101 }),
      coordinator.handleLifecycleTrigger("window.focus", { tabId: 101 }),
    ]);
    const countAfter = requests.filter((r) => r.type === "GetSiteStatus").length;
    expect(countAfter - countBefore).toBe(1);
    expect(focusA.coalesced || focusB.coalesced).toBe(true);
    expect(broadcasts.some((b) => b.tabId === 101 && b.msg["transition"] === "stopAndReveal")).toBe(
      true,
    );

    // Unfocused ItemBatch carrying stale rev=1 is rejected natively with stopAndReveal.
    const stale = await coordinator.probeUnfocusedStaleItemBatch("b3", 1);
    expect(stale.outcomeKind).toBe("ok");
    expect(stale.stateTransition).toBe("stopAndReveal");
    expect(stale.returnedPreferencesRevision).toBe(2);
  });

  it("B4 forces a new tab with a live cached background to use durable state, not cached state (@task-023 @REQ-SITE-CHOICE)", async () => {
    const durable: DurableFixtureState = { preferencesRevision: 1, siteOn: true };
    const { transport } = createFakeNativeTransport(durable);
    const broadcasts: Array<{ tabId: number; msg: Readonly<Record<string, unknown>> }> = [];
    const coordinator = createLifecycleFreshnessCoordinator({
      transport,
      instanceId: "bg-b4-live",
      onBroadcastToTab: (tabId, msg) => {
        broadcasts.push({ tabId, msg });
        return Promise.resolve();
      },
    });

    const tab1 = await coordinator.handleFreshPageState({
      requestId: "req-023-b4-tab1",
      siteId: "fixture-loopback",
      pageSessionId: "sess-b4-1",
      tabId: 11,
    });
    expect(tab1?.pageState.status.kind).toBe("on");
    expect(tab1?.pageState.effectiveRevision.preferencesRevision).toBe(1);

    // Durable state changes while the same background instance stays alive with cached rev=1.
    durable.preferencesRevision = 2;
    durable.siteOn = false;

    const tab2 = await coordinator.handleFreshPageState({
      requestId: "req-023-b4-tab2",
      siteId: "fixture-loopback",
      pageSessionId: "sess-b4-2",
      tabId: 12,
    });
    expect(tab2?.backgroundInstanceId).toBe("bg-b4-live");
    expect(tab2?.pageState.effectiveRevision.preferencesRevision).toBe(2);
    expect(tab2?.pageState.status.kind).toBe("off");
    expect(tab2?.broadcastedStopAndReveal).toBe(true);
    expect(broadcasts.some((b) => b.tabId === 11 && b.msg["transition"] === "stopAndReveal")).toBe(
      true,
    );
  });

  it("B5 refreshes mobile Safari page on visibilitychange return after app change (@task-023 @REQ-SITE-CHOICE)", async () => {
    const durable: DurableFixtureState = { preferencesRevision: 1, siteOn: true };
    const { transport } = createFakeNativeTransport(durable);
    const broadcasts: Array<{ tabId: number; msg: Readonly<Record<string, unknown>> }> = [];
    const coordinator = createLifecycleFreshnessCoordinator({
      transport,
      instanceId: "bg-b5",
      onBroadcastToTab: (tabId, msg) => {
        broadcasts.push({ tabId, msg });
        return Promise.resolve();
      },
    });

    await coordinator.handleFreshPageState({
      requestId: "req-023-b5-init",
      siteId: "fixture-loopback",
      pageSessionId: "sess-b5",
      tabId: 21,
    });

    durable.preferencesRevision = 2;
    durable.siteOn = false;

    const refreshed = await coordinator.handleLifecycleTrigger("visibilitychange", { tabId: 21 });
    expect(refreshed.revisionChanged).toBe(true);
    expect(refreshed.effectiveRevision?.preferencesRevision).toBe(2);
    expect(refreshed.statusKind).toBe("off");
    expect(refreshed.broadcastedTabs).toBe(1);
    expect(broadcasts[0]?.msg["transition"]).toBe("stopAndReveal");
  });

  it("B6 & A3 recover durable state after cold background restart with zero raw text or persistent capture (@task-023)", async () => {
    const durable: DurableFixtureState = { preferencesRevision: 3, siteOn: true };
    const { transport } = createFakeNativeTransport(durable);
    const restartedCoordinator = createLifecycleFreshnessCoordinator({
      transport,
      instanceId: "bg-b6-cold-restarted",
    });

    const coldReply = await restartedCoordinator.handleFreshPageState({
      requestId: "req-023-b6-cold",
      siteId: "fixture-loopback",
      pageSessionId: "sess-b6",
      tabId: 31,
    });
    expect(coldReply?.pageState.effectiveRevision.preferencesRevision).toBe(3);
    expect(coldReply?.pageState.status.kind).toBe("on");

    const serializedTrace = JSON.stringify(restartedCoordinator.getTraceSnapshot());
    expect(serializedTrace).not.toContain("Synthetic fixture entry");
    expect(serializedTrace).not.toContain("password");
    expect(serializedTrace).not.toContain("token=");
  });
});
