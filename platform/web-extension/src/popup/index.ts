/**
 * Production MV3 Safari Web Extension popup entry point (Tasks 019 & 039).
 * Re-exports popup controller APIs and auto-initializes when bundled into `dist/popup.js`.
 */

import { initializeExtensionPopup } from "./popupBootstrap.js";

export {
  buildNoSitePopupViewModel,
  createPopupController,
  initializeExtensionPopup,
  renderNoSitePopup,
  type PopupController,
  type PopupControllerOptions,
  type PopupViewModel,
} from "./popupBootstrap.js";

if (typeof document !== "undefined") {
  void initializeExtensionPopup(document);
}
