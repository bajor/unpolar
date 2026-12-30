/**
 * Shared R1 contract message field registries (Task 020, CON-01).
 */

export * from "./contractCore.js";

const ENVELOPE_FIELDS = ["requestId", "requiredCapabilities", "schemaVersion", "type"] as const;

function msgFields(...extra: readonly string[]): readonly string[] {
  return [...ENVELOPE_FIELDS, ...extra];
}

export const EXTENSION_MESSAGE_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> = {
  GetPageState: msgFields("origin", "pageSessionId", "siteId"),
  PageStateResponse: msgFields(
    "activationToken",
    "activeQuestions",
    "effectiveRevision",
    "pageSessionId",
    "siteId",
    "status",
    "waitSettings",
  ),
  Activated: msgFields("effectiveRevision", "token", "waitSettings"),
  SiteStateChanged: msgFields(
    "activeQuestions",
    "effectiveRevision",
    "reSubmitVisibleItems",
    "siteId",
    "status",
    "transition",
    "waitSettings",
  ),
  ReportPluginHealth: msgFields("health", "pageSessionId", "siteId"),
  RevealItem: msgFields("itemId", "origin", "pageSessionId", "siteId"),
  GetRevealedItems: msgFields("origin", "siteId"),
  RevealedItemsResponse: msgFields("itemIds", "origin", "siteId"),
  PresentationCommand: msgFields(
    "action",
    "activationToken",
    "effectiveRevision",
    "pageSessionId",
    "requestGeneration",
    "target",
  ),
};

export const NATIVE_REQUEST_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> =
  Object.freeze({
    Warmup: msgFields("expectedEffectiveRevision", "platform", "token", "warmupTimeoutMs"),
    ItemBatch: msgFields(
      "domain",
      "expectedEffectiveRevision",
      "items",
      "prefetchedEnteredViewportDelta",
      "siteId",
      "token",
      "window",
    ),
    Window: msgFields("prefetchedEnteredViewportDelta", "window"),
    Supersede: msgFields("token"),
    GetSiteStatus: msgFields("pluginHealth", "safariAccess"),
    SetSiteFiltering: msgFields("enabled", "expectedRevision", "siteId"),
    SetFiltering: msgFields("enabled", "expectedRevision"),
    MarkSeen: msgFields("siteIds"),
  });

export const NATIVE_RESPONSE_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> = {
  WarmupResponse: msgFields("effectiveRevision", "readiness", "token"),
  ItemBatchResponse: msgFields("effectiveRevision", "results", "stateTransition", "token"),
  WindowAck: msgFields("acceptedSequence", "token"),
  SupersedeAck: msgFields("token"),
  GetSiteStatusResponse: msgFields(
    "consentStatus",
    "effectiveRevision",
    "globalFilteringEnabled",
    "importedSites",
    "modelReadiness",
    "sites",
    "waitSettings",
  ),
  SetFilteringResponse: msgFields("committed", "conflictReason", "effectiveRevision"),
  MarkSeenAck: msgFields("markedSiteIds"),
};

export const R1_MESSAGE_FIELD_REGISTRY: Readonly<Record<string, readonly string[]>> = {
  ...NATIVE_REQUEST_FIELD_REGISTRY,
  ...NATIVE_RESPONSE_FIELD_REGISTRY,
  ...EXTENSION_MESSAGE_FIELD_REGISTRY,
};
