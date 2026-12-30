/**
 * Behavioral & architecture tests for task 039: Extension popup
 * (@task-039, @REQ-SITE-CHOICE, B1-B8, A1-A3, @entry-platform-web-extension-20261227-02).
 * Drives the real popup controller & DOM renderer through a lightweight accessibility-tree DOM harness
 * wired to the real background controller and a fake native bridge, using real `_locales/{en,pl}/messages.json`.
 */

import { describe, expect, it } from "vitest";

import {
  type ConsentStatus,
  type ModelReadiness,
  type NativeRequestMessage,
  type NativeResponseMessage,
  type RevisionConflictReason,
  type SafariAccessState,
  type SiteCatalog,
  type SiteStatus,
  type SiteStatusEntry,
  decodeContractMessage,
  decodeControlNativeResponseObject,
  encodeContractMessage,
  encodeContractMessageObject,
  encodeStrictUtf8,
} from "@unpolar/shared-contracts";

import { createSafariNativeTransportWithDecoder } from "../src/background/batching/nativeTransport.js";
import { createBackgroundBridgeAdapter } from "../src/background/bridgeAdapter.js";
import { initializeInertBackground } from "../src/background/index.js";
import { createPopupBackgroundController } from "../src/background/popupController.js";
import { formatSiteStatusLine } from "../src/background/statusPresentation.js";
import type { ExtensionMessageSender, SafariExtensionApi } from "../src/browserApi.js";
import { initializeExtensionPopup } from "../src/popup/index.js";
import { isPopupRequest } from "../src/popupProtocol.js";
import { TestDocument, loadFixtureCatalog, loadLocaleI18n } from "./fixtures/popupTestHarness.js";

const DEFAULT_WAIT = {
  timeoutMs: 5000,
  lateDecisionAction: "keepVisibleCacheOnly",
  windowItems: 10,
  lookaheadItems: 3,
  maxVisibleItems: 16,
  classificationCapPerMinute: 60,
  cacheEntries: 2000,
} as const;

interface FakeNativeState {
  preferencesRevision: number;
  consentStatus: ConsentStatus;
  globalFilteringEnabled: boolean;
  modelReadiness: ModelReadiness;
  sites: Record<string, { status: SiteStatus; activeQuestions: number; isNew: boolean }>;
  nextConflict: { reason: RevisionConflictReason; committedRevision: number } | null;
  forceNativeError: boolean;
  delayNextMutation: (() => Promise<void>) | null;
  overrideMutationReply: ((req: NativeRequestMessage) => NativeResponseMessage | null) | null;
}

function makeHarness(opts: {
  locale?: "en" | "pl";
  catalog?: SiteCatalog;
  tabUrl?: string;
  tabId?: number;
  safariAccessBySite?: Readonly<Record<string, SafariAccessState>>;
  initialNative?: Partial<FakeNativeState>;
}) {
  const catalog = opts.catalog ?? loadFixtureCatalog();
  const locale = opts.locale ?? "en";
  const badgeHistory: string[] = [];
  const capturedWireRequests: Readonly<Record<string, unknown>>[] = [];
  let storageReads = 0;
  let storageWrites = 0;

  const nativeState: FakeNativeState = {
    preferencesRevision: opts.initialNative?.preferencesRevision ?? 1,
    consentStatus: opts.initialNative?.consentStatus ?? "current",
    globalFilteringEnabled: opts.initialNative?.globalFilteringEnabled ?? true,
    modelReadiness: opts.initialNative?.modelReadiness ?? { kind: "ready" },
    sites: opts.initialNative?.sites ?? {
      "alpha-feed": { status: { kind: "on" }, activeQuestions: 2, isNew: false },
      "beta-posts": { status: { kind: "on" }, activeQuestions: 1, isNew: false },
    },
    nextConflict: opts.initialNative?.nextConflict ?? null,
    forceNativeError: opts.initialNative?.forceNativeError ?? false,
    delayNextMutation: opts.initialNative?.delayNextMutation ?? null,
    overrideMutationReply: opts.initialNative?.overrideMutationReply ?? null,
  };

  function makeRevision(prefRev = nativeState.preferencesRevision) {
    return {
      preferencesRevision: prefRev,
      consentRevision: 1,
      filterRevision: 1,
      decisionSettingsRevision: 1,
      modelGeneration: 1,
      importedSiteRevision: 0,
    };
  }

  const transport = createSafariNativeTransportWithDecoder(
    decodeControlNativeResponseObject,
    undefined,
    {
      invokeNative: async (_app, rawMsg) => {
        const wire = rawMsg as Readonly<Record<string, unknown>>;
        capturedWireRequests.push(wire);
        if (nativeState.forceNativeError) return undefined;

        const decoded = decodeContractMessage(encodeStrictUtf8(JSON.stringify(wire)));
        if (!decoded.ok) throw new Error(`Invalid CON-01 request: ${decoded.error.code}`);
        const req = decoded.value as NativeRequestMessage;

        if (req.type === "GetSiteStatus") {
          const siteEntries: SiteStatusEntry[] = req.safariAccess.map((acc) => {
            const entry = nativeState.sites[acc.siteId] ?? {
              status: { kind: "off" as const },
              activeQuestions: 0,
              isNew: false,
            };
            return {
              siteId: acc.siteId,
              status: entry.status,
              activeQuestions: entry.activeQuestions,
              isNew: entry.isNew,
            };
          });
          const resp: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "GetSiteStatusResponse",
            effectiveRevision: makeRevision(),
            consentStatus: nativeState.consentStatus,
            globalFilteringEnabled: nativeState.globalFilteringEnabled,
            modelReadiness: nativeState.modelReadiness,
            waitSettings: DEFAULT_WAIT,
            sites: siteEntries,
            importedSites: [],
          };
          return encodeContractMessageObject(resp);
        }

        if (req.type === "SetSiteFiltering" || req.type === "SetFiltering") {
          if (nativeState.delayNextMutation !== null) {
            const waiter = nativeState.delayNextMutation;
            nativeState.delayNextMutation = null;
            await waiter();
          }
          if (nativeState.overrideMutationReply !== null) {
            const custom = nativeState.overrideMutationReply(req);
            if (custom !== null) return encodeContractMessageObject(custom);
          }
          if (nativeState.nextConflict !== null) {
            const conflict = nativeState.nextConflict;
            nativeState.nextConflict = null;
            nativeState.preferencesRevision = conflict.committedRevision;
            const resp: NativeResponseMessage = {
              schemaVersion: "1.0.0",
              requiredCapabilities: [],
              requestId: req.requestId,
              type: "SetFilteringResponse",
              committed: false,
              effectiveRevision: makeRevision(conflict.committedRevision),
              conflictReason: conflict.reason,
            };
            return encodeContractMessageObject(resp);
          }
          if (req.expectedRevision !== nativeState.preferencesRevision) {
            const resp: NativeResponseMessage = {
              schemaVersion: "1.0.0",
              requiredCapabilities: [],
              requestId: req.requestId,
              type: "SetFilteringResponse",
              committed: false,
              effectiveRevision: makeRevision(),
              conflictReason: "staleRevision",
            };
            return encodeContractMessageObject(resp);
          }
          nativeState.preferencesRevision += 1;
          if (req.type === "SetSiteFiltering") {
            const existing = nativeState.sites[req.siteId];
            if (existing !== undefined) {
              existing.status = req.enabled ? { kind: "on" } : { kind: "off" };
            }
          } else {
            nativeState.globalFilteringEnabled = req.enabled;
            for (const entry of Object.values(nativeState.sites)) {
              entry.status = req.enabled
                ? { kind: "on" }
                : { kind: "paused", reason: "filteringOff" };
            }
          }
          const resp: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "SetFilteringResponse",
            committed: true,
            effectiveRevision: makeRevision(),
            conflictReason: null,
          };
          return encodeContractMessageObject(resp);
        }

        if (req.type === "MarkSeen") {
          for (const id of req.siteIds) {
            const entry = nativeState.sites[id];
            if (entry !== undefined) entry.isNew = false;
          }
          const resp: NativeResponseMessage = {
            schemaVersion: "1.0.0",
            requiredCapabilities: [],
            requestId: req.requestId,
            type: "MarkSeenAck",
            markedSiteIds: req.siteIds,
          };
          return encodeContractMessageObject(resp);
        }

        throw new Error(`Unexpected native request: ${req.type}`);
      },
    },
  );

  const api: SafariExtensionApi = {
    i18n: loadLocaleI18n(locale),
    runtime: { id: "ext-unpolar" },
    action: {
      setBadgeText: ({ text }) => {
        badgeHistory.push(text);
        return Promise.resolve();
      },
    },
    tabs: {
      query: () =>
        Promise.resolve(
          opts.tabUrl !== undefined
            ? [{ id: opts.tabId ?? 1, url: opts.tabUrl, active: true }]
            : opts.tabId !== undefined
              ? [{ id: opts.tabId, active: true }]
              : [],
        ),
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

  const bridge = createBackgroundBridgeAdapter({
    transport,
    instanceId: "bg-039",
    expectedExtensionId: "ext-unpolar",
  });
  const bgPopup = createPopupBackgroundController({
    transport,
    instanceId: "bg-039",
    expectedExtensionId: "ext-unpolar",
    api,
    catalog,
    getTabPluginHealth: (tabId, siteId) => bridge.getTabPluginHealth(tabId, siteId),
    hasTabPluginReport: (tabId, siteId) => bridge.hasTabPluginReport(tabId, siteId),
    resolveSafariAccess: (site) =>
      Promise.resolve(opts.safariAccessBySite?.[site.siteId] ?? "granted"),
  });

  const popupSender: ExtensionMessageSender = { id: "ext-unpolar" };
  const doc = new TestDocument();

  async function openPopup() {
    return initializeExtensionPopup(doc as unknown as Document, api, {
      sendMessage: (req) => bgPopup.handlePopupMessage(req, popupSender),
    });
  }

  return {
    doc,
    api,
    bgPopup,
    nativeState,
    badgeHistory,
    capturedWireRequests,
    getStorageCounts: () => ({ reads: storageReads, writes: storageWrites }),
    openPopup,
  };
}

describe("039 Extension popup behavioral and architecture suite @task-039", () => {
  it("B1 renders current supported site first, then other catalog sites with read scope and status, then all-filtering switch @task-039 @REQ-SITE-CHOICE", async () => {
    const h = makeHarness({
      tabUrl: "https://beta.example/p/123",
      tabId: 42,
    });
    await h.openPopup();

    const sections = h.doc
      .findAll((el) => el.getAttribute("data-section") !== null)
      .map((el) => el.getAttribute("data-section"));
    expect(sections).toEqual(["current-site", "other-sites", "all-filtering"]);

    const renderedSiteIds = h.doc
      .findAll((el) => el.getAttribute("data-site-id") !== null)
      .map((el) => el.getAttribute("data-site-id"));
    expect(renderedSiteIds).toEqual(["beta-posts", "alpha-feed"]);

    const controls = h.doc.accessibleControls();
    expect(controls.map((c) => c.name)).toEqual([
      "Filter Beta Posts",
      "Filter Alpha Feed",
      "All filtering",
    ]);
    expect(controls.every((c) => c.tag === "input" && c.role === "switch")).toBe(true);

    const visible = h.doc.allVisibleText();
    expect(visible).toContain("Reads: post captions");
    expect(visible).toContain("On. Questions active: 1.");
    expect(visible).toContain("Reads: post text");
    expect(visible).toContain("On. Questions active: 2.");
    expect(visible).toContain("Revision 1");
  });

  it("B2 turns a site off via its labeled switch and shows the native-committed revision while preserving focus @task-039 @REQ-SITE-CHOICE", async () => {
    const h = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: { preferencesRevision: 3 },
    });
    await h.openPopup();

    const alphaSwitch = h.doc.getElementById("switch-site-alpha-feed");
    expect(alphaSwitch).not.toBeNull();
    expect(alphaSwitch?.checked).toBe(true);

    let releaseMutation: (() => void) | undefined;
    h.nativeState.delayNextMutation = () =>
      new Promise<void>((resolve) => {
        releaseMutation = resolve;
      });

    // Trigger toggle through the accessibility control; must NOT show requested state before native reply.
    alphaSwitch?.toggleFromUser();
    const pendingSwitch = h.doc.getElementById("switch-site-alpha-feed");
    expect(pendingSwitch?.checked).toBe(true);
    expect(pendingSwitch?.getAttribute("aria-busy")).toBe("true");

    releaseMutation?.();
    await new Promise((r) => setTimeout(r, 15));

    const updatedSwitch = h.doc.getElementById("switch-site-alpha-feed");
    expect(updatedSwitch?.checked).toBe(false);
    expect(h.doc.activeElement?.id).toBe("switch-site-alpha-feed");
    expect(h.doc.allVisibleText()).toContain("Off. unpolar reads nothing here.");
    expect(h.doc.allVisibleText()).toContain("Revision 4");
  });

  it("B3 handles conflicting revision, stale response, and failed command by showing conflict/committed state instead of requested state @task-039 @REQ-SITE-CHOICE", async () => {
    // 1. Conflicting revision from native store (and must never show requested state while in flight).
    const hConflict = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: {
        preferencesRevision: 3,
        nextConflict: { reason: "staleRevision", committedRevision: 6 },
      },
    });
    await hConflict.openPopup();
    let releaseConflict: (() => void) | undefined;
    hConflict.nativeState.delayNextMutation = () =>
      new Promise<void>((resolve) => {
        releaseConflict = resolve;
      });
    hConflict.doc.getElementById("switch-site-alpha-feed")?.toggleFromUser();
    expect(hConflict.doc.getElementById("switch-site-alpha-feed")?.checked).toBe(true);
    releaseConflict?.();
    await new Promise((r) => setTimeout(r, 15));

    const alertText = hConflict.doc
      .findAll((el) => el.getAttribute("role") === "alert")
      .map((el) => el.textContent)
      .join(" ");
    expect(alertText).toContain("Settings changed elsewhere");
    expect(alertText).toContain("revision 6");
    expect(hConflict.doc.getElementById("switch-site-alpha-feed")?.checked).toBe(true);
    expect(hConflict.doc.allVisibleText()).toContain("Revision 6");

    // 2. Stale / regressed revision response from bridge is ignored and committed state stays shown.
    const hStale = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: { preferencesRevision: 5 },
    });
    await hStale.openPopup();
    hStale.nativeState.overrideMutationReply = (req) => {
      if (req.type !== "SetSiteFiltering") return null;
      // Simulate an out-of-order stale reply carrying an older revision (2 < 5).
      hStale.nativeState.preferencesRevision = 2;
      hStale.nativeState.sites["alpha-feed"] = {
        status: { kind: "off" },
        activeQuestions: 0,
        isNew: false,
      };
      return {
        schemaVersion: "1.0.0",
        requiredCapabilities: [],
        requestId: req.requestId,
        type: "SetFilteringResponse",
        committed: true,
        effectiveRevision: {
          preferencesRevision: 2,
          consentRevision: 1,
          filterRevision: 1,
          decisionSettingsRevision: 1,
          modelGeneration: 1,
          importedSiteRevision: 0,
        },
        conflictReason: null,
      };
    };
    hStale.doc.getElementById("switch-site-alpha-feed")?.toggleFromUser();
    await new Promise((r) => setTimeout(r, 15));

    const staleAlert = hStale.doc
      .findAll((el) => el.getAttribute("role") === "alert")
      .map((el) => el.textContent)
      .join(" ");
    expect(staleAlert).toContain("Ignored an outdated response");
    expect(staleAlert).toContain("revision 5");
    expect(hStale.doc.getElementById("switch-site-alpha-feed")?.checked).toBe(true);
    expect(hStale.doc.allVisibleText()).toContain("Revision 5");

    // 3. Failed command keeps last committed state and displays error alert.
    const hFail = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: { preferencesRevision: 2 },
    });
    await hFail.openPopup();
    hFail.nativeState.forceNativeError = true;
    hFail.doc.getElementById("switch-site-alpha-feed")?.toggleFromUser();
    await new Promise((r) => setTimeout(r, 15));

    const failAlert = hFail.doc
      .findAll((el) => el.getAttribute("role") === "alert")
      .map((el) => el.textContent)
      .join(" ");
    expect(failAlert).toContain("Could not reach unpolar");
    expect(hFail.doc.getElementById("switch-site-alpha-feed")?.checked).toBe(true);

    // 4. Post-commit refresh failure triggers recovery refresh to converge on committed revision.
    let getStatusCalls = 0;
    const hPostCommit = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: { preferencesRevision: 4 },
    });
    await hPostCommit.openPopup();
    const baseHandler = hPostCommit.bgPopup.handlePopupMessage.bind(hPostCommit.bgPopup);
    let injectedNullState = false;
    const recoveryDoc = new TestDocument();
    await initializeExtensionPopup(recoveryDoc as unknown as Document, hPostCommit.api, {
      sendMessage: async (req) => {
        if (req.type === "PopupGetState") {
          getStatusCalls += 1;
        }
        const reply = await baseHandler(req, { id: "ext-unpolar" });
        if (
          req.type === "PopupSetSiteFiltering" &&
          reply.type === "PopupCommandReply" &&
          reply.ok &&
          !injectedNullState
        ) {
          injectedNullState = true;
          return { ...reply, state: null };
        }
        return reply;
      },
    });
    const beforeCalls = getStatusCalls;
    recoveryDoc.getElementById("switch-site-alpha-feed")?.toggleFromUser();
    await new Promise((r) => setTimeout(r, 20));
    expect(getStatusCalls).toBeGreaterThan(beforeCalls);
    expect(recoveryDoc.allVisibleText()).toContain("Revision 5");
    expect(recoveryDoc.getElementById("switch-site-alpha-feed")?.checked).toBe(false);

    // 5. While one toggle is in flight, switches use aria-disabled (staying focusable) and block concurrent mutations.
    let releaseFirst: (() => void) | null = null;
    let mutationCount = 0;
    const hConcurrent = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: { preferencesRevision: 2 },
    });
    const cDoc = new TestDocument();
    await initializeExtensionPopup(cDoc as unknown as Document, hConcurrent.api, {
      sendMessage: async (req) => {
        if (req.type === "PopupSetSiteFiltering") {
          mutationCount += 1;
          await new Promise<void>((resolve) => {
            releaseFirst = resolve;
          });
        }
        return hConcurrent.bgPopup.handlePopupMessage(req, { id: "ext-unpolar" });
      },
    });
    cDoc.getElementById("switch-site-alpha-feed")?.toggleFromUser();
    const alphaBusy = cDoc.getElementById("switch-site-alpha-feed");
    const betaBusy = cDoc.getElementById("switch-site-beta-posts");
    expect(alphaBusy?.disabled).toBe(false);
    expect(alphaBusy?.getAttribute("aria-disabled")).toBe("true");
    expect(alphaBusy?.getAttribute("aria-busy")).toBe("true");
    expect(betaBusy?.getAttribute("aria-disabled")).toBe("true");
    expect(cDoc.activeElement?.id).toBe("switch-site-alpha-feed");
    betaBusy?.toggleFromUser();
    expect(mutationCount).toBe(1);
    (releaseFirst as (() => void) | null)?.();
    await new Promise((r) => setTimeout(r, 20));
    expect(cDoc.activeElement?.id).toBe("switch-site-beta-posts");
    expect(cDoc.getElementById("switch-site-alpha-feed")?.checked).toBe(false);
  });

  it("B4 shows exact section 6 wording for missing agreement and denied Safari access with no site On and denied switch staying On @task-039 @REQ-SITE-CHOICE", async () => {
    // Missing agreement: no site On, badge "!", section 6 wording.
    const hMissing = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: {
        consentStatus: "missing",
        globalFilteringEnabled: false,
        sites: {
          "alpha-feed": {
            status: { kind: "paused", reason: "agreementMissing" },
            activeQuestions: 0,
            isNew: false,
          },
          "beta-posts": {
            status: { kind: "paused", reason: "agreementMissing" },
            activeQuestions: 0,
            isNew: false,
          },
        },
      },
    });
    await hMissing.openPopup();
    const missingText = hMissing.doc.allVisibleText();
    expect(missingText).toContain("Paused: accept the agreement in the unpolar app.");
    expect(hMissing.doc.accessibleControls().every((c) => !c.checked)).toBe(true);
    expect(hMissing.badgeHistory[hMissing.badgeHistory.length - 1]).toBe("!");

    // Denied Safari access: exact wording, Safari Settings guidance, zero Allow button, switch stays ON, 0 off commands.
    const hDenied = makeHarness({
      tabUrl: "https://alpha.example/home",
      safariAccessBySite: { "alpha-feed": "notGranted", "beta-posts": "granted" },
      initialNative: {
        sites: {
          "alpha-feed": {
            status: { kind: "needsSafariAccess" },
            activeQuestions: 2,
            isNew: false,
          },
          "beta-posts": {
            status: { kind: "off" },
            activeQuestions: 0,
            isNew: false,
          },
        },
      },
    });
    await hDenied.openPopup();
    const deniedText = hDenied.doc.allVisibleText();
    expect(deniedText).toContain(
      "On, but Safari has not allowed unpolar here. Allow it in Safari to start.",
    );
    expect(deniedText).toContain("Safari Settings");
    expect(hDenied.doc.getElementById("switch-site-alpha-feed")?.checked).toBe(true);
    expect(hDenied.doc.findAll((el) => el.tagName === "button")).toHaveLength(0);
    expect(
      hDenied.capturedWireRequests.some(
        (req) => req["type"] === "SetSiteFiltering" && req["enabled"] === false,
      ),
    ).toBe(false);
  });

  it("B5 distinguishes unsupported pages and empty catalog with zero current-site entry @task-039 @REQ-SITE-CHOICE", async () => {
    const emptyCatalog: SiteCatalog = { schema: 1, sites: [] };
    const hEmpty = makeHarness({
      catalog: emptyCatalog,
      tabUrl: "https://unsupported.example/article",
      initialNative: { sites: {} },
    });
    await hEmpty.openPopup();

    expect(hEmpty.doc.allVisibleText()).toContain("This page is not supported by unpolar.");
    expect(hEmpty.doc.allVisibleText()).toContain("No sites are configured in this build.");
    expect(hEmpty.doc.findAll((el) => el.getAttribute("data-current-site") !== null)).toHaveLength(
      0,
    );
    expect(
      hEmpty.doc.findAll((el) => el.getAttribute("data-section") === "current-site"),
    ).toHaveLength(0);

    // Populated catalog on a concrete unsupported URL shows unsupported-page message.
    const hUnsupported = makeHarness({ tabId: 98, tabUrl: "https://example.org/news" });
    await hUnsupported.openPopup();
    expect(hUnsupported.doc.allVisibleText()).toContain("This page is not supported by unpolar.");
    expect(
      hUnsupported.doc.findAll((el) => el.getAttribute("data-current-site") !== null),
    ).toHaveLength(0);

    // Redacted Safari tab URL (tabId set, tabUrl undefined) stays "unknown": never contradicts NeedsSafariAccess.
    const hRedacted = makeHarness({
      tabId: 99,
      safariAccessBySite: { "alpha-feed": "notGranted", "beta-posts": "notGranted" },
      initialNative: {
        sites: {
          "alpha-feed": { status: { kind: "needsSafariAccess" }, activeQuestions: 1, isNew: false },
          "beta-posts": { status: { kind: "needsSafariAccess" }, activeQuestions: 0, isNew: false },
        },
      },
    });
    const redactedCtrl = await hRedacted.openPopup();
    expect(redactedCtrl.getCurrentState()?.currentPageState).toBe("unknown");
    expect(hRedacted.doc.allVisibleText()).not.toContain("This page is not supported by unpolar.");
    expect(hRedacted.doc.allVisibleText()).toContain("Safari");
  });

  it("B6 exposes zero model, training, sync, export, or collection controls in the accessibility tree @task-039", async () => {
    const h = makeHarness({ tabUrl: "https://alpha.example/home" });
    await h.openPopup();
    const forbidden = /\b(model|train|sync|export|collect|import|allow|premium|subscribe)\b/i;
    const controls = h.doc.accessibleControls();
    expect(controls.length).toBeGreaterThan(0);
    for (const ctrl of controls) {
      expect(forbidden.test(ctrl.name)).toBe(false);
    }
    expect(forbidden.test(h.doc.allVisibleText())).toBe(false);
  });

  it("B7 shows no-filter line then active question count 3, sets toolbar badge '!' on needsPreparation and clears on ready @task-039 @REQ-SITE-CHOICE", async () => {
    const h = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: {
        modelReadiness: { kind: "ready" },
        sites: {
          "alpha-feed": { status: { kind: "on" }, activeQuestions: 0, isNew: false },
          "beta-posts": { status: { kind: "off" }, activeQuestions: 0, isNew: false },
        },
      },
    });
    const ctrl = await h.openPopup();
    expect(h.doc.allVisibleText()).toContain(
      "On. No active filters for this site, so nothing is dimmed.",
    );
    expect(h.badgeHistory[h.badgeHistory.length - 1]).toBe("");

    // Switch to 3 active questions (ADR-0066 iOS cap) and confirm zero collection wording.
    h.nativeState.sites["alpha-feed"] = {
      status: { kind: "on" },
      activeQuestions: 3,
      isNew: false,
    };
    await ctrl.refresh();
    expect(h.doc.allVisibleText()).toContain("On. Questions active: 3.");
    expect(/\bcollect/i.test(h.doc.allVisibleText())).toBe(false);

    // Paused(needsPreparation) / modelReadiness=needsPreparation sets badge "!", then ready clears it.
    h.nativeState.modelReadiness = { kind: "needsPreparation" };
    h.nativeState.sites["alpha-feed"] = {
      status: { kind: "paused", reason: "needsPreparation" },
      activeQuestions: 3,
      isNew: false,
    };
    await ctrl.refresh();
    expect(h.doc.allVisibleText()).toContain(
      "Paused: open the unpolar app to prepare the on-device model.",
    );
    expect(h.badgeHistory[h.badgeHistory.length - 1]).toBe("!");

    // Paused(needsPreparation) disables site switches so a stored-ON site is never toggled to enabled:true.
    const pausedSwitch = h.doc.getElementById("switch-site-alpha-feed");
    expect(pausedSwitch?.disabled).toBe(true);
    const sentBeforePausedTap = h.capturedWireRequests.filter(
      (r) => r["type"] === "SetSiteFiltering",
    ).length;
    pausedSwitch?.toggleFromUser();
    await new Promise((r) => setTimeout(r, 15));
    expect(h.capturedWireRequests.filter((r) => r["type"] === "SetSiteFiltering").length).toBe(
      sentBeforePausedTap,
    );

    h.nativeState.modelReadiness = { kind: "ready" };
    h.nativeState.sites["alpha-feed"] = {
      status: { kind: "on" },
      activeQuestions: 3,
      isNew: false,
    };
    await ctrl.refresh();
    expect(h.badgeHistory[h.badgeHistory.length - 1]).toBe("");
  });

  it("B8 renders localized Paused(locked), Paused(warmingUp), Degraded/storageError distinctions in EN & PL and clears New after MarkSeen @task-039", async () => {
    // Verify EN & PL exact section 6 wording for locked, warmingUp, storageError, and degraded distinctions.
    for (const locale of ["en", "pl"] as const) {
      const api: SafariExtensionApi = { i18n: loadLocaleI18n(locale) };
      const locked = formatSiteStatusLine(
        { kind: "paused", reason: "locked" },
        { activeQuestions: 0, safariAccess: "granted", hasCurrentTabPluginReport: false },
        api,
      );
      const warming = formatSiteStatusLine(
        { kind: "paused", reason: "warmingUp" },
        { activeQuestions: 0, safariAccess: "granted", hasCurrentTabPluginReport: false },
        api,
      );
      const storageErr = formatSiteStatusLine(
        { kind: "paused", reason: "storageError" },
        { activeQuestions: 0, safariAccess: "granted", hasCurrentTabPluginReport: false },
        api,
      );
      const broken = formatSiteStatusLine(
        { kind: "degraded", reason: "extractionBroken" },
        { activeQuestions: 2, safariAccess: "granted", hasCurrentTabPluginReport: true },
        api,
      );
      const slow = formatSiteStatusLine(
        { kind: "degraded", reason: "slowDevice" },
        { activeQuestions: 2, safariAccess: "granted", hasCurrentTabPluginReport: true },
        api,
      );
      const memPressure = formatSiteStatusLine(
        { kind: "degraded", reason: "memoryPressure" },
        { activeQuestions: 2, safariAccess: "granted", hasCurrentTabPluginReport: true },
        api,
      );
      const unknownOn = formatSiteStatusLine(
        { kind: "on" },
        { activeQuestions: 2, safariAccess: "unknown", hasCurrentTabPluginReport: false },
        api,
      );
      expect(broken).not.toBe(slow);
      expect(slow).not.toBe(memPressure);
      if (locale === "en") {
        expect(locked).toBe("Paused while device is locked. Nothing is dimmed.");
        expect(warming).toBe("Warming up on-device model...");
        expect(storageErr).toBe(
          "Paused: unpolar settings could not be read. Open the unpolar app to reset or update.",
        );
        expect(broken).toBe("On, but unpolar cannot read this page. Nothing is dimmed.");
        expect(slow).toBe("On (reduced rate: slow device). Visible posts are still filtered.");
        expect(memPressure).toBe(
          "On (reduced rate: memory pressure). Visible posts are still filtered.",
        );
        expect(unknownOn).toBe("On where Safari allows unpolar.");
      } else {
        expect(locked).toContain("zablokowane");
        expect(warming).toContain("Przygotowywanie modelu");
        expect(storageErr).toContain("nie można odczytać ustawień");
        expect(broken).toContain("nie może odczytać");
        expect(slow).toContain("ograniczone tempo");
      }
    }

    // Verify popup renders "New" badge for isNew=true and clears it once MarkSeen completes.
    let releaseMarkSeen: (() => void) | undefined;
    const h = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: {
        sites: {
          "alpha-feed": {
            status: { kind: "paused", reason: "locked" },
            activeQuestions: 0,
            isNew: false,
          },
          "beta-posts": {
            status: { kind: "paused", reason: "warmingUp" },
            activeQuestions: 1,
            isNew: true,
          },
        },
      },
    });
    const origSend = h.bgPopup.handlePopupMessage.bind(h.bgPopup);
    const ctrl = await initializeExtensionPopup(h.doc as unknown as Document, h.api, {
      sendMessage: async (req) => {
        if (req.type === "PopupMarkSeen") {
          await new Promise<void>((resolve) => {
            releaseMarkSeen = resolve;
          });
        }
        return origSend(req, { id: "ext-unpolar" });
      },
    });
    expect(ctrl.getCurrentState()).not.toBeNull();
    expect(h.doc.allVisibleText()).toContain("Paused while device is locked. Nothing is dimmed.");
    expect(h.doc.allVisibleText()).toContain("Warming up on-device model...");
    expect(h.doc.findAll((el) => el.getAttribute("data-new-badge") === "beta-posts")).toHaveLength(
      1,
    );

    releaseMarkSeen?.();
    await new Promise((r) => setTimeout(r, 15));
    expect(h.doc.findAll((el) => el.getAttribute("data-new-badge") === "beta-posts")).toHaveLength(
      0,
    );
    expect(h.capturedWireRequests.some((r) => r["type"] === "MarkSeen")).toBe(true);
  });

  it("A1 renders arbitrary status returned by native bridge without local policy recomputation @task-039", async () => {
    // Fixture site looks granted and healthy, yet fake native returns ModelUnavailable(thermal).
    const h = makeHarness({
      tabUrl: "https://alpha.example/home",
      safariAccessBySite: { "alpha-feed": "granted", "beta-posts": "granted" },
      initialNative: {
        sites: {
          "alpha-feed": {
            status: { kind: "modelUnavailable", reason: "thermal" },
            activeQuestions: 2,
            isNew: false,
          },
          "beta-posts": {
            status: { kind: "paused", reason: "settingsPending" },
            activeQuestions: 1,
            isNew: false,
          },
        },
      },
    });
    await h.openPopup();
    const text = h.doc.allVisibleText();
    expect(text).toContain("Paused: on-device model unavailable (thermal). Nothing is dimmed.");
    expect(text).toContain("Paused while unpolar updates this site's settings.");
  });

  it("A2 reads and mutates preferences exclusively over native bridge with zero browser storage access @task-039", async () => {
    const h = makeHarness({ tabUrl: "https://alpha.example/home" });
    initializeInertBackground(h.api);
    await h.openPopup();
    h.doc.getElementById("switch-site-alpha-feed")?.toggleFromUser();
    await new Promise((r) => setTimeout(r, 15));
    h.doc.getElementById("switch-global-filtering")?.toggleFromUser();
    await new Promise((r) => setTimeout(r, 15));

    expect(h.getStorageCounts()).toEqual({ reads: 0, writes: 0 });
  });

  it("A3 emits CON-01 canonical GetSiteStatus, SetSiteFiltering, SetFiltering, and MarkSeen commands matching Swift SharedContracts @task-039", async () => {
    const h = makeHarness({
      tabUrl: "https://alpha.example/home",
      initialNative: {
        preferencesRevision: 2,
        sites: {
          "alpha-feed": { status: { kind: "on" }, activeQuestions: 2, isNew: true },
          "beta-posts": { status: { kind: "on" }, activeQuestions: 1, isNew: false },
        },
      },
    });
    await h.openPopup();
    await new Promise((r) => setTimeout(r, 15));
    h.doc.getElementById("switch-site-alpha-feed")?.toggleFromUser();
    await new Promise((r) => setTimeout(r, 15));
    h.doc.getElementById("switch-global-filtering")?.toggleFromUser();
    await new Promise((r) => setTimeout(r, 15));

    const seenTypes = new Set<string>();
    for (const wire of h.capturedWireRequests) {
      const bytes = encodeStrictUtf8(JSON.stringify(wire));
      const decoded = decodeContractMessage(bytes);
      expect(decoded.ok).toBe(true);
      if (decoded.ok) {
        seenTypes.add(decoded.value.type);
        expect(encodeContractMessage(decoded.value)).toEqual(bytes);
      }
    }
    expect(seenTypes.has("GetSiteStatus")).toBe(true);
    expect(seenTypes.has("MarkSeen")).toBe(true);
    expect(seenTypes.has("SetSiteFiltering")).toBe(true);
    expect(seenTypes.has("SetFiltering")).toBe(true);

    // Reject untrusted content-script sender attempting to send popup commands.
    const rejected = await h.bgPopup.handlePopupMessage(
      {
        type: "PopupSetFiltering",
        requestId: "untrusted-1",
        enabled: false,
        expectedRevision: 2,
      },
      { id: "ext-unpolar", tab: { id: 7, url: "https://alpha.example/home" } },
    );
    expect(rejected.ok).toBe(false);
    if (!rejected.ok) expect(rejected.errorCode).toBe("untrusted_sender");

    // Validate isPopupRequest rejects malformed IPC payloads (non-array siteIds, bad revision, empty siteId).
    expect(isPopupRequest({ type: "PopupMarkSeen", requestId: "m1", siteIds: "not-array" })).toBe(
      false,
    );
    expect(
      isPopupRequest({
        type: "PopupSetSiteFiltering",
        requestId: "s1",
        siteId: "",
        enabled: true,
        expectedRevision: 0,
      }),
    ).toBe(false);
    expect(
      isPopupRequest({
        type: "PopupSetFiltering",
        requestId: "g1",
        enabled: true,
        expectedRevision: -1,
      }),
    ).toBe(false);
  });

  it("B5 regression: reopening the popup against the same background instance uses unique requestIds without duplicate_request rejection @task-039", async () => {
    const h = makeHarness({ tabUrl: "https://unsupported.example/article" });
    await h.openPopup();
    expect(h.doc.getElementById("popup-status")?.textContent).toContain(
      "This page is not supported by unpolar.",
    );

    const secondDoc = new TestDocument();
    const secondController = await initializeExtensionPopup(
      secondDoc as unknown as Document,
      h.api,
      { sendMessage: (req) => h.bgPopup.handlePopupMessage(req, { id: "ext-unpolar" }) },
    );
    expect(secondController.getCurrentState()?.currentPageState).toBe("unsupported");
    expect(secondDoc.getElementById("popup-status")?.textContent).toContain(
      "This page is not supported by unpolar.",
    );
  });

  it("040 parity: popupRenderer clones native checkbox switch templates when present in popup.html @task-040 @REQ-SITE-CHOICE @entry-platform-web-extension-20261228-01", async () => {
    const h = makeHarness({ tabUrl: "https://alpha.example/feed" });
    const attachTemplate = (templateId: string, controlAttr: string): void => {
      const tpl = h.doc.createElement("template") as unknown as {
        id: string;
        content: { firstElementChild: { cloneNode: (deep: boolean) => unknown } };
      };
      tpl.id = templateId;
      const proto = h.doc.createElement("input");
      proto.type = "checkbox";
      proto.className = "popup-switch";
      proto.setAttribute("role", "switch");
      proto.setAttribute("data-control", controlAttr);
      tpl.content = {
        firstElementChild: {
          cloneNode: () => {
            const copy = h.doc.createElement("input");
            copy.type = proto.type;
            copy.className = proto.className;
            copy.setAttribute("role", "switch");
            copy.setAttribute("data-control", controlAttr);
            return copy;
          },
        },
      };
      h.doc.root.appendChild(tpl as unknown as typeof proto);
    };
    attachTemplate("popup-site-switch-template", "site-switch");
    attachTemplate("popup-global-filtering-template", "global-filtering");

    await h.openPopup();
    expect(h.doc.getElementById("switch-site-alpha-feed")?.getAttribute("data-control")).toBe(
      "site-switch",
    );
    expect(h.doc.getElementById("switch-global-filtering")?.getAttribute("data-control")).toBe(
      "global-filtering",
    );
  });
});
