/**
 * Background-side popup `GetSiteStatus` coordinator with local `warmingUp` fallback (Tasks 023 & 038).
 * Separated from `bridgeAdapter.ts` so the inert `background.js` entry point stays within `PERF-04`.
 * Keeps zero browser preference storage (A2): reads authoritative preference/status state exclusively
 * over the native route, returning display-only `Paused(warmingUp)` directly while `Warmup` is in flight
 * (because task 023 confirmed Safari serializes `sendNativeMessage`) ONLY when the last native snapshot
 * already verified current consent, global filtering on, and no higher-precedence `Paused` reason.
 * Wired into popup/background UI routing in task 039.
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  type DecisionWaitSettingsDTO,
  type EffectiveStateRevision,
  type NativeRequestMessage,
  type NativeResponseMessage,
  type PausedReason,
  type PluginHealth,
  type SiteSafariAccess,
  type SiteStatus,
  formatContractSchemaVersion,
} from "@unpolar/shared-contracts";

import type { BridgeOutcome } from "../bridgeTypes.js";
import {
  type BackgroundBridgeOptions,
  type BridgeCallOptions,
  type NativeRequestRunner,
  createNativeRequestRunner,
} from "./bridgeAdapter.js";

export interface PopupSiteStatusQuery {
  readonly requestId: string;
  readonly safariAccess: readonly SiteSafariAccess[];
  readonly tabId?: number | undefined;
  readonly options?: BridgeCallOptions | undefined;
}

export interface SiteStatusCoordinatorOptions extends BackgroundBridgeOptions {
  readonly getTabPluginHealth: (tabId: number | undefined, siteId: string) => PluginHealth;
  readonly runner?: NativeRequestRunner | undefined;
}

export interface SiteStatusCoordinator {
  querySiteStatus(query: PopupSiteStatusQuery): Promise<BridgeOutcome<NativeResponseMessage>>;
  markSeen(
    requestId: string,
    siteIds: readonly string[],
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>>;
  sendControlRequest(
    request: NativeRequestMessage,
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>>;
  setWarmingUp(active: boolean): void;
  isWarmingUp(): boolean;
  shutdownForRestart(): void;
}

type SiteStatusReply = Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>;

const ZERO_REVISION: EffectiveStateRevision = {
  preferencesRevision: 0,
  consentRevision: 0,
  filterRevision: 0,
  decisionSettingsRevision: 0,
  modelGeneration: 0,
};

const DEFAULT_WAIT_SETTINGS: DecisionWaitSettingsDTO = {
  timeoutMs: 5000,
  windowItems: 10,
  lookaheadItems: 3,
  cacheEntries: 2000,
};

const HIGHER_PAUSED_REASONS: ReadonlySet<PausedReason> = new Set([
  "locked",
  "storageError",
  "agreementMissing",
  "filteringOff",
  "settingsPending",
  "needsPreparation",
]);

function resolveWarmingUpSiteStatus(
  cachedStatus: SiteStatus | undefined,
  lastResponse: SiteStatusReply,
): SiteStatus {
  if (cachedStatus?.kind === "paused" && HIGHER_PAUSED_REASONS.has(cachedStatus.reason)) {
    return cachedStatus;
  }
  if (lastResponse.consentStatus !== "current") {
    return { kind: "paused", reason: "agreementMissing" };
  }
  if (!lastResponse.globalFilteringEnabled) {
    return { kind: "paused", reason: "filteringOff" };
  }
  return { kind: "paused", reason: "warmingUp" };
}

/** Create a thin popup/control coordinator forwarding `GetSiteStatus` and `MarkSeen` to native. */
export function createSiteStatusCoordinator(
  config: SiteStatusCoordinatorOptions,
): SiteStatusCoordinator {
  const runner = config.runner ?? createNativeRequestRunner(config);
  const schemaVersion = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);
  let warmingUp = false;
  let lastResponse: SiteStatusReply | null = null;

  function buildWarmingUpFallback(query: PopupSiteStatusQuery): SiteStatusReply {
    if (lastResponse === null) {
      return {
        schemaVersion,
        requiredCapabilities: [],
        requestId: query.requestId,
        type: "GetSiteStatusResponse",
        effectiveRevision: ZERO_REVISION,
        consentStatus: "missing",
        globalFilteringEnabled: false,
        modelReadiness: { kind: "warmingUp" },
        waitSettings: DEFAULT_WAIT_SETTINGS,
        sites: query.safariAccess.map((entry) => ({
          siteId: entry.siteId,
          status: { kind: "paused", reason: "agreementMissing" },
          activeQuestions: 0,
          isNew: false,
        })),
      };
    }

    const snapshot = lastResponse;
    return {
      schemaVersion,
      requiredCapabilities: [],
      requestId: query.requestId,
      type: "GetSiteStatusResponse",
      effectiveRevision: snapshot.effectiveRevision,
      consentStatus: snapshot.consentStatus,
      globalFilteringEnabled: snapshot.globalFilteringEnabled,
      modelReadiness: { kind: "warmingUp" },
      waitSettings: snapshot.waitSettings,
      sites: query.safariAccess.map((entry) => {
        const previous = snapshot.sites.find((item) => item.siteId === entry.siteId);
        return {
          siteId: entry.siteId,
          status: resolveWarmingUpSiteStatus(previous?.status, snapshot),
          activeQuestions: previous?.activeQuestions ?? 0,
          isNew: previous?.isNew ?? false,
        };
      }),
    };
  }

  async function querySiteStatus(
    query: PopupSiteStatusQuery,
  ): Promise<BridgeOutcome<NativeResponseMessage>> {
    if (warmingUp) {
      return { kind: "ok", attempts: 0, value: buildWarmingUpFallback(query) };
    }

    const nativeReq: NativeRequestMessage = {
      schemaVersion,
      requiredCapabilities: [],
      requestId: query.requestId,
      type: "GetSiteStatus",
      safariAccess: query.safariAccess,
      pluginHealth: query.safariAccess.map((entry) => ({
        siteId: entry.siteId,
        health: config.getTabPluginHealth(query.tabId, entry.siteId),
      })),
    };
    const outcome = await runner.sendWithRetry(nativeReq, query.options);
    if (outcome.kind === "ok" && outcome.value.type === "GetSiteStatusResponse") {
      lastResponse = outcome.value;
    }
    return outcome;
  }

  async function markSeen(
    requestId: string,
    siteIds: readonly string[],
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>> {
    const req: NativeRequestMessage = {
      schemaVersion,
      requiredCapabilities: [],
      requestId,
      type: "MarkSeen",
      siteIds,
    };
    return runner.sendWithRetry(req, options);
  }

  return {
    querySiteStatus,
    markSeen,
    sendControlRequest: (request, options) => runner.sendWithRetry(request, options),
    setWarmingUp: (active) => {
      warmingUp = active;
    },
    isWarmingUp: () => warmingUp,
    shutdownForRestart: () => {
      runner.shutdownForRestart();
    },
  };
}
