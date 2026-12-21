/**
 * Closed R1 JS<->Native and JS<->JS message unions mirrored with Swift `SharedContracts` (Task 020).
 */

import type { ContractCapability } from "./errorsAndLimits.js";
import type {
  ActivationToken,
  BatchItem,
  BatchItemResult,
  ConsentStatus,
  DecisionWaitSettingsDTO,
  EffectiveStateRevision,
  ModelReadiness,
  PluginHealth,
  PresentationAction,
  PresentationTarget,
  RevisionConflictReason,
  SitePluginHealth,
  SiteSafariAccess,
  SiteStateTransition,
  SiteStatus,
  SiteStatusEntry,
  TargetPlatform,
  WindowSnapshot,
} from "./primitives.js";

export interface MessageEnvelopeHeader {
  readonly schemaVersion: string;
  readonly requiredCapabilities: readonly ContractCapability[];
}

export type NativeRequestMessage = MessageEnvelopeHeader &
  (
    | {
        readonly type: "Warmup";
        readonly requestId: string;
        readonly token: ActivationToken;
        readonly expectedEffectiveRevision: EffectiveStateRevision;
        readonly platform: TargetPlatform;
        readonly warmupTimeoutMs: number;
      }
    | {
        readonly type: "ItemBatch";
        readonly requestId: string;
        readonly token: ActivationToken;
        readonly siteId: string;
        readonly domain: string;
        readonly expectedEffectiveRevision: EffectiveStateRevision;
        readonly windowSnapshot: WindowSnapshot;
        readonly items: readonly BatchItem[];
      }
    | {
        readonly type: "Window";
        readonly requestId: string;
        readonly windowSnapshot: WindowSnapshot;
      }
    | {
        readonly type: "Supersede";
        readonly requestId: string;
        readonly token: ActivationToken;
      }
    | {
        readonly type: "GetSiteStatus";
        readonly requestId: string;
        readonly safariAccess: readonly SiteSafariAccess[];
        readonly pluginHealth: readonly SitePluginHealth[];
      }
    | {
        readonly type: "SetSiteFiltering";
        readonly requestId: string;
        readonly siteId: string;
        readonly enabled: boolean;
        readonly expectedRevision: number;
      }
    | {
        readonly type: "SetFiltering";
        readonly requestId: string;
        readonly enabled: boolean;
        readonly expectedRevision: number;
      }
    | {
        readonly type: "MarkSeen";
        readonly requestId: string;
        readonly siteIds: readonly string[];
      }
  );

export type NativeResponseMessage = MessageEnvelopeHeader &
  (
    | {
        readonly type: "WarmupResponse";
        readonly requestId: string;
        readonly token: ActivationToken;
        readonly readiness: ModelReadiness;
        readonly effectiveRevision: EffectiveStateRevision;
      }
    | {
        readonly type: "ItemBatchResponse";
        readonly requestId: string;
        readonly token: ActivationToken;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly results: readonly BatchItemResult[];
        readonly stateTransition: SiteStateTransition | null;
      }
    | {
        readonly type: "WindowAck";
        readonly requestId: string;
        readonly token: ActivationToken;
        readonly acceptedSequence: number;
      }
    | {
        readonly type: "SupersedeAck";
        readonly requestId: string;
        readonly token: ActivationToken;
      }
    | {
        readonly type: "GetSiteStatusResponse";
        readonly requestId: string;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly consentStatus: ConsentStatus;
        readonly globalFilteringEnabled: boolean;
        readonly modelReadiness: ModelReadiness;
        readonly waitSettings: DecisionWaitSettingsDTO;
        readonly sites: readonly SiteStatusEntry[];
      }
    | {
        readonly type: "SetFilteringResponse";
        readonly requestId: string;
        readonly committed: boolean;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly conflictReason: RevisionConflictReason | null;
      }
    | {
        readonly type: "MarkSeenAck";
        readonly requestId: string;
        readonly markedSiteIds: readonly string[];
      }
  );

export type ExtensionMessage = MessageEnvelopeHeader &
  (
    | {
        readonly type: "GetPageState";
        readonly requestId: string;
        readonly siteId: string;
        readonly origin: string;
        readonly pageSessionId: string;
      }
    | {
        readonly type: "PageStateResponse";
        readonly requestId: string;
        readonly siteId: string;
        readonly pageSessionId: string;
        readonly status: SiteStatus;
        readonly activeQuestions: number;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly waitSettings: DecisionWaitSettingsDTO;
        readonly activationToken: ActivationToken | null;
      }
    | {
        readonly type: "Activated";
        readonly requestId: string;
        readonly token: ActivationToken;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly waitSettings: DecisionWaitSettingsDTO;
      }
    | {
        readonly type: "SiteStateChanged";
        readonly requestId: string;
        readonly siteId: string | null;
        readonly status: SiteStatus;
        readonly activeQuestions: number;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly transition: SiteStateTransition;
        readonly waitSettings: DecisionWaitSettingsDTO;
        readonly reSubmitVisibleItems: boolean;
      }
    | {
        readonly type: "ReportPluginHealth";
        readonly requestId: string;
        readonly siteId: string;
        readonly pageSessionId: string;
        readonly health: PluginHealth;
      }
    | {
        readonly type: "RevealItem";
        readonly requestId: string;
        readonly siteId: string;
        readonly itemId: string;
        readonly origin: string;
        readonly pageSessionId: string;
      }
    | {
        readonly type: "GetRevealedItems";
        readonly requestId: string;
        readonly siteId: string;
        readonly origin: string;
      }
    | {
        readonly type: "RevealedItemsResponse";
        readonly requestId: string;
        readonly siteId: string;
        readonly origin: string;
        readonly itemIds: readonly string[];
      }
    | {
        readonly type: "PresentationCommand";
        readonly requestId: string;
        readonly action: PresentationAction;
        readonly pageSessionId: string;
        readonly activationToken: ActivationToken;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly requestGeneration: number;
        readonly target: PresentationTarget | null;
      }
  );

export type ContractMessage = NativeRequestMessage | NativeResponseMessage | ExtensionMessage;

/** True for native control messages that bypass the serial inference executor (section 30.2). */
export function nativeRequestBypassesSerialExecutor(msg: NativeRequestMessage): boolean {
  switch (msg.type) {
    case "Supersede":
    case "GetSiteStatus":
    case "SetSiteFiltering":
    case "SetFiltering":
    case "MarkSeen":
      return true;
    case "Warmup":
    case "ItemBatch":
    case "Window":
      return false;
  }
}
