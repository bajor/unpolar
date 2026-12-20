/**
 * Minimal MV3 popup entry point (Task 019).
 * Displays the explicit no-site state using localized EN/PL messages with zero domain logic.
 */

import { EMPTY_SITE_CATALOG_STATE, type SiteCatalogState } from "@unpolar/shared-contracts";

import {
  getSafariExtensionApi,
  resolveLocalizedMessage,
  type SafariExtensionApi,
} from "../browserApi.js";

export interface PopupViewModel {
  readonly heading: string;
  readonly statusMessage: string;
  readonly siteCatalog: SiteCatalogState;
}

const DEFAULT_HEADING = "unpolar";
const DEFAULT_NO_SITES_STATUS = "No sites are configured in this build.";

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

if (typeof document !== "undefined") {
  renderNoSitePopup(document);
}
