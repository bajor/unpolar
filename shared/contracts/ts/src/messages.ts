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
  ImportedSiteWireEntry,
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
  readonly requestId: string;
}

export type NativeRequestMessage = MessageEnvelopeHeader &
  (
    | {
        readonly type: "Warmup";
        readonly token: ActivationToken;
        readonly expectedEffectiveRevision: EffectiveStateRevision;
        readonly platform: TargetPlatform;
        readonly warmupTimeoutMs: number;
      }
    | {
        readonly type: "ItemBatch";
        readonly token: ActivationToken;
        readonly siteId: string;
        readonly domain: string;
        readonly expectedEffectiveRevision: EffectiveStateRevision;
        readonly windowSnapshot: WindowSnapshot;
        readonly items: readonly BatchItem[];
        readonly prefetchedEnteredViewportDelta?: number | undefined;
      }
    | {
        readonly type: "Window";
        readonly windowSnapshot: WindowSnapshot;
        readonly prefetchedEnteredViewportDelta?: number | undefined;
      }
    | {
        readonly type: "Supersede";
        readonly token: ActivationToken;
      }
    | {
        readonly type: "GetSiteStatus";
        readonly safariAccess: readonly SiteSafariAccess[];
        readonly pluginHealth: readonly SitePluginHealth[];
      }
    | {
        readonly type: "SetSiteFiltering";
        readonly siteId: string;
        readonly enabled: boolean;
        readonly expectedRevision: number;
      }
    | {
        readonly type: "SetFiltering";
        readonly enabled: boolean;
        readonly expectedRevision: number;
      }
    | {
        readonly type: "MarkSeen";
        readonly siteIds: readonly string[];
      }
  );

export type NativeResponseMessage = MessageEnvelopeHeader &
  (
    | {
        readonly type: "WarmupResponse";
        readonly token: ActivationToken;
        readonly readiness: ModelReadiness;
        readonly effectiveRevision: EffectiveStateRevision;
      }
    | {
        readonly type: "ItemBatchResponse";
        readonly token: ActivationToken;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly results: readonly BatchItemResult[];
        readonly stateTransition: SiteStateTransition | null;
      }
    | {
        readonly type: "WindowAck";
        readonly token: ActivationToken;
        readonly acceptedSequence: number;
      }
    | {
        readonly type: "SupersedeAck";
        readonly token: ActivationToken;
      }
    | {
        readonly type: "GetSiteStatusResponse";
        readonly effectiveRevision: EffectiveStateRevision;
        readonly consentStatus: ConsentStatus;
        readonly globalFilteringEnabled: boolean;
        readonly modelReadiness: ModelReadiness;
        readonly waitSettings: DecisionWaitSettingsDTO;
        readonly sites: readonly SiteStatusEntry[];
        readonly importedSites: readonly ImportedSiteWireEntry[];
      }
    | {
        readonly type: "SetFilteringResponse";
        readonly committed: boolean;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly conflictReason: RevisionConflictReason | null;
      }
    | {
        readonly type: "MarkSeenAck";
        readonly markedSiteIds: readonly string[];
      }
  );

export type ExtensionMessage = MessageEnvelopeHeader &
  (
    | {
        readonly type: "GetPageState";
        readonly siteId: string;
        readonly origin: string;
        readonly pageSessionId: string;
      }
    | {
        readonly type: "PageStateResponse";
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
        readonly token: ActivationToken;
        readonly effectiveRevision: EffectiveStateRevision;
        readonly waitSettings: DecisionWaitSettingsDTO;
      }
    | {
        readonly type: "SiteStateChanged";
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
        readonly siteId: string;
        readonly pageSessionId: string;
        readonly health: PluginHealth;
      }
    | {
        readonly type: "RevealItem";
        readonly siteId: string;
        readonly itemId: string;
        readonly origin: string;
        readonly pageSessionId: string;
      }
    | {
        readonly type: "GetRevealedItems";
        readonly siteId: string;
        readonly origin: string;
      }
    | {
        readonly type: "RevealedItemsResponse";
        readonly siteId: string;
        readonly origin: string;
        readonly itemIds: readonly string[];
      }
    | {
        readonly type: "PresentationCommand";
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
