/**
 * MV3 Safari Web Extension popup controller and bootstrap logic (Tasks 019 & 039).
 * Renders native site status and sends typed preference commands strictly through the background
 * route, with zero browser preference storage and zero local policy or model state.
 */

import { EMPTY_SITE_CATALOG_STATE, type SiteCatalogState } from "@unpolar/shared-contracts";

import {
  getSafariExtensionApi,
  resolveLocalizedMessage,
  type SafariExtensionApi,
} from "../browserApi.js";
import type { PopupRequest, PopupResponse, PopupStatePayload } from "../popupProtocol.js";
import { GLOBAL_SWITCH_ID, renderPopupState } from "./popupRenderer.js";

export interface PopupViewModel {
  readonly heading: string;
  readonly statusMessage: string;
  readonly siteCatalog: SiteCatalogState;
}

export interface PopupControllerOptions {
  readonly sendMessage?: ((request: PopupRequest) => Promise<PopupResponse>) | undefined;
  readonly tabId?: number | undefined;
  readonly tabUrl?: string | undefined;
}

export interface PopupController {
  refresh(): Promise<PopupStatePayload | null>;
  toggleSite(siteId: string, desiredEnabled: boolean): Promise<void>;
  toggleGlobal(desiredEnabled: boolean): Promise<void>;
  requestSiteAccess(siteId: string, matches: readonly string[]): Promise<boolean>;
  getCurrentState(): PopupStatePayload | null;
}

const DEFAULT_HEADING = "unpolar";
const DEFAULT_NO_SITES_STATUS = "No sites are configured in this build.";
const DEFAULT_COMMAND_FAILED = "Could not reach unpolar. Showing the last known state.";
const DEFAULT_STALE_RESPONSE =
  "Ignored an outdated response. Showing the latest committed state (revision $1).";
let controllerInstanceSeq = 0;

/** Build the localized popup view model for the explicit empty site catalog state. */
export function buildNoSitePopupViewModel(
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
): PopupViewModel {
  return Object.freeze({
    heading: resolveLocalizedMessage(api, "popup_heading", DEFAULT_HEADING),
    statusMessage: resolveLocalizedMessage(api, "popup_no_sites_status", DEFAULT_NO_SITES_STATUS),
    siteCatalog: EMPTY_SITE_CATALOG_STATE,
  });
}

/** Render the localized no-site status into the popup DOM when running inside popup.html. */
export function renderNoSitePopup(
  doc: Document,
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
): PopupViewModel {
  const model = buildNoSitePopupViewModel(api);
  const headingEl = doc.getElementById("popup-heading");
  if (headingEl !== null) {
    headingEl.textContent = model.heading;
  }
  const statusEl = doc.getElementById("popup-status");
  if (statusEl !== null) {
    statusEl.textContent = model.statusMessage;
  }
  return model;
}

function isReplyOfType<T extends PopupResponse["type"]>(
  raw: unknown,
  type: T,
): raw is Extract<PopupResponse, { readonly type: T }> {
  return (
    typeof raw === "object" && raw !== null && (raw as { readonly type?: unknown }).type === type
  );
}

/** Create an interactive popup controller wired to background state and typed preference commands. */
export function createPopupController(
  doc: Document,
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
  options: PopupControllerOptions = {},
): PopupController {
  controllerInstanceSeq += 1;
  const sessionToken = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}-${String(controllerInstanceSeq)}`;
  let reqCounter = 0;
  let commandSeq = 0;
  let latestCommittedRevision = -1;
  let currentState: PopupStatePayload | null = null;
  let alertMessage: string | null = null;
  let pendingControlId: string | null = null;
  const seenOverrides = new Set<string>();
  const markSeenInFlight = new Set<string>();

  function nextRequestId(prefix: string): string {
    reqCounter += 1;
    return `popup-${sessionToken}-${prefix}-${String(reqCounter)}`;
  }

  async function dispatch(request: PopupRequest): Promise<unknown> {
    if (options.sendMessage !== undefined) {
      return options.sendMessage(request);
    }
    if (typeof api?.runtime?.sendMessage !== "function") return undefined;
    return api.runtime.sendMessage(request);
  }

  function render(): void {
    if (currentState === null) return;
    renderPopupState(doc, {
      state: currentState,
      alertMessage,
      pendingControlId,
      seenOverrides,
      api,
      handlers: {
        onSiteToggle: (siteId, desired) => {
          void toggleSite(siteId, desired);
        },
        onGlobalToggle: (desired) => {
          void toggleGlobal(desired);
        },
        onRequestSiteAccess: (siteId, matches) => {
          void requestSiteAccess(siteId, matches);
        },
      },
    });
  }

  async function sendMarkSeenIfNeeded(state: PopupStatePayload): Promise<void> {
    const unseen = state.newSiteIds.filter(
      (id) => !seenOverrides.has(id) && !markSeenInFlight.has(id),
    );
    if (unseen.length === 0) return;
    for (const id of unseen) markSeenInFlight.add(id);
    try {
      const raw = await dispatch({
        type: "PopupMarkSeen",
        requestId: nextRequestId("seen"),
        siteIds: unseen,
      });
      if (isReplyOfType(raw, "PopupMarkSeenReply") && raw.ok) {
        for (const id of raw.markedSiteIds) {
          seenOverrides.add(id);
        }
        render();
      }
    } catch {
      // Leave "New" badge intact if MarkSeen fails (B8: clears only once MarkSeen completes).
    } finally {
      for (const id of unseen) markSeenInFlight.delete(id);
    }
  }

  function applyIncomingState(incoming: PopupStatePayload, seq: number): boolean {
    const incomingRev = incoming.effectiveRevision.preferencesRevision;
    if (seq < commandSeq || incomingRev < latestCommittedRevision) {
      alertMessage = resolveLocalizedMessage(api, "popup_stale_response", DEFAULT_STALE_RESPONSE, [
        String(Math.max(latestCommittedRevision, 0)),
      ]);
      render();
      return false;
    }
    latestCommittedRevision = incomingRev;
    currentState = incoming;
    return true;
  }

  async function refresh(keepAlert = false): Promise<PopupStatePayload | null> {
    commandSeq += 1;
    const seq = commandSeq;
    try {
      const raw = await dispatch({
        type: "PopupGetState",
        requestId: nextRequestId("state"),
        tabId: options.tabId,
        tabUrl: options.tabUrl,
      });
      if (!isReplyOfType(raw, "PopupStateReply") || !raw.ok) {
        alertMessage = resolveLocalizedMessage(api, "popup_command_failed", DEFAULT_COMMAND_FAILED);
        if (currentState !== null) render();
        return currentState;
      }
      if (applyIncomingState(raw.state, seq)) {
        if (!keepAlert) alertMessage = null;
        render();
        void sendMarkSeenIfNeeded(raw.state);
      }
      return currentState;
    } catch {
      alertMessage = resolveLocalizedMessage(api, "popup_command_failed", DEFAULT_COMMAND_FAILED);
      if (currentState !== null) render();
      return currentState;
    }
  }

  async function executePreferenceMutation(
    controlId: string,
    buildRequest: (expectedRevision: number) => PopupRequest,
  ): Promise<void> {
    if (currentState === null || pendingControlId !== null) return;
    const expectedRevision = currentState.effectiveRevision.preferencesRevision;
    commandSeq += 1;
    const seq = commandSeq;
    pendingControlId = controlId;
    render();
    try {
      const raw = await dispatch(buildRequest(expectedRevision));
      if (seq === commandSeq) pendingControlId = null;
      if (!isReplyOfType(raw, "PopupCommandReply") || !raw.ok) {
        alertMessage = resolveLocalizedMessage(api, "popup_command_failed", DEFAULT_COMMAND_FAILED);
        render();
        void refresh(true);
        return;
      }
      if (raw.state === null) {
        if (raw.committedRevision > latestCommittedRevision) {
          latestCommittedRevision = raw.committedRevision;
        }
        alertMessage = raw.committed
          ? resolveLocalizedMessage(api, "popup_command_failed", DEFAULT_COMMAND_FAILED)
          : (raw.conflictMessage ??
            resolveLocalizedMessage(api, "popup_command_failed", DEFAULT_COMMAND_FAILED));
        render();
        void refresh(true);
        return;
      }
      const incomingRev = raw.state.effectiveRevision.preferencesRevision;
      if (seq < commandSeq || incomingRev < latestCommittedRevision) {
        alertMessage = resolveLocalizedMessage(
          api,
          "popup_stale_response",
          DEFAULT_STALE_RESPONSE,
          [String(Math.max(latestCommittedRevision, 0))],
        );
        render();
        void refresh(true);
        return;
      }
      latestCommittedRevision = incomingRev;
      currentState = raw.state;
      alertMessage = raw.committed
        ? null
        : (raw.conflictMessage ??
          resolveLocalizedMessage(api, "popup_command_failed", DEFAULT_COMMAND_FAILED));
      render();
      void sendMarkSeenIfNeeded(raw.state);
    } catch {
      if (seq === commandSeq) pendingControlId = null;
      alertMessage = resolveLocalizedMessage(api, "popup_command_failed", DEFAULT_COMMAND_FAILED);
      render();
      void refresh(true);
    }
  }

  async function requestSiteAccess(_siteId: string, matches: readonly string[]): Promise<boolean> {
    if (matches.length === 0 || typeof api?.permissions?.request !== "function") return false;
    let granted: boolean;
    try {
      granted = await api.permissions.request({ origins: [...matches] });
    } catch {
      granted = false;
    }
    await refresh(true);
    return granted;
  }

  async function toggleSite(siteId: string, desiredEnabled: boolean): Promise<void> {
    if (desiredEnabled) {
      const site = currentState?.sites.find((s) => s.siteId === siteId);
      if (
        site?.isImported === true &&
        site.safariAccess !== "granted" &&
        site.matches !== undefined &&
        site.matches.length > 0 &&
        typeof api?.permissions?.request === "function"
      ) {
        try {
          await api.permissions.request({ origins: [...site.matches] });
        } catch {
          // Declining Safari permission leaves the site On + NeedsSafariAccess (`082a-bdd` B4).
        }
      }
    }
    await executePreferenceMutation(`switch-site-${siteId}`, (expectedRevision) => ({
      type: "PopupSetSiteFiltering",
      requestId: nextRequestId("site"),
      siteId,
      enabled: desiredEnabled,
      expectedRevision,
      tabId: options.tabId,
      tabUrl: options.tabUrl,
    }));
  }

  async function toggleGlobal(desiredEnabled: boolean): Promise<void> {
    await executePreferenceMutation(GLOBAL_SWITCH_ID, (expectedRevision) => ({
      type: "PopupSetFiltering",
      requestId: nextRequestId("global"),
      enabled: desiredEnabled,
      expectedRevision,
      tabId: options.tabId,
      tabUrl: options.tabUrl,
    }));
  }

  return {
    refresh,
    toggleSite,
    toggleGlobal,
    requestSiteAccess,
    getCurrentState: () => currentState,
  };
}

/** Initialize and render the extension popup when hosted inside popup.html. */
export async function initializeExtensionPopup(
  doc: Document,
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
  options: PopupControllerOptions = {},
): Promise<PopupController> {
  renderNoSitePopup(doc, api);
  const controller = createPopupController(doc, api, options);
  if (options.sendMessage !== undefined || typeof api?.runtime?.sendMessage === "function") {
    await controller.refresh();
  }
  return controller;
}
