/**
 * Debug fixture-only MV3 popup entry point (Task 023, B1).
 * Bundled exclusively into `build/web-extension-fixture/popup.js`;
 * never imported by production Release `platform/web-extension/dist/popup.js`.
 */

import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";
import { renderNoSitePopup } from "./index.js";

interface PopupCanaryReply {
  readonly probe?: {
    readonly fixtureGranted?: boolean | null;
    readonly ungrantedGranted?: boolean | null;
    readonly badgeReadBack?: string | null;
    readonly manifestHasOptionalHostPermissions?: boolean;
  };
  readonly preferencesRevision?: number | null;
  readonly statusKind?: string | null;
}

/**
 * Render the standard no-site popup, then run the non-invasive B1 popup probe
 * when hosted inside a Debug Safari extension context.
 */
export async function initializeFixtureLifecyclePopup(
  doc: Document,
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
): Promise<void> {
  renderNoSitePopup(doc, api);
  if (api?.runtime?.sendMessage === undefined) return;
  try {
    const raw = (await api.runtime.sendMessage({
      type: "Canary023",
      action: "popupProbe",
    })) as PopupCanaryReply | undefined;
    const statusEl = doc.getElementById("popup-status");
    if (statusEl !== null && raw?.probe !== undefined) {
      const granted = String(raw.probe.fixtureGranted);
      const ungranted = String(raw.probe.ungrantedGranted);
      const badge = raw.probe.badgeReadBack ?? "none";
      const optHost = String(raw.probe.manifestHasOptionalHostPermissions === true);
      const rev = String(raw.preferencesRevision ?? 0);
      const status = raw.statusKind ?? "unknown";
      statusEl.setAttribute(
        "data-unpolar-023-popup",
        `granted=${granted};ungranted=${ungranted};badge=${badge};optHost=${optHost};rev=${rev};status=${status}`,
      );
      statusEl.textContent = `unpolar-023-popup:granted=${granted}:ungranted=${ungranted}:badge=${badge}:optHost=${optHost}:rev=${rev}:status=${status}`;
    }
  } catch {
    // Keep standard localized no-site popup text if background is unavailable.
  }
}

if (typeof document !== "undefined") {
  void initializeFixtureLifecyclePopup(document);
}
