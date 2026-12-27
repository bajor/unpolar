/**
 * Debug fixture-only MV3 popup entry point (Tasks 023 & 039).
 * Runs the real production popup (`initializeExtensionPopup`) on every tab, and appends
 * a non-invasive Task 023 B1 canary marker only when the active tab is `/lifecycle-canary`.
 * Bundled exclusively into `build/web-extension-fixture/popup.js`; never shipped in Release.
 */

import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";
import { initializeExtensionPopup } from "./popupBootstrap.js";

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

async function activeTabIsLifecycleCanary(api: SafariExtensionApi | undefined): Promise<boolean> {
  if (typeof api?.tabs?.query !== "function") return false;
  try {
    let tabs = await api.tabs.query({ active: true, lastFocusedWindow: true });
    if (tabs.length === 0) {
      tabs = await api.tabs.query({ active: true, currentWindow: true });
    }
    const active = tabs.find((t) => t.active === true) ?? tabs[0];
    const url = active?.url;
    if (typeof url !== "string" || url.length === 0) return false;
    return url.includes("/lifecycle-canary");
  } catch {
    return false;
  }
}

/**
 * Render the real extension popup, then append the non-invasive Task 023 B1 popup probe
 * strictly when the active Safari tab is on `/lifecycle-canary`.
 */
export async function initializeFixtureLifecyclePopup(
  doc: Document,
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
): Promise<void> {
  await initializeExtensionPopup(doc, api);
  if (api?.runtime?.sendMessage === undefined) return;
  if (!(await activeTabIsLifecycleCanary(api))) return;
  try {
    const raw = (await api.runtime.sendMessage({
      type: "Canary023",
      action: "popupProbe",
    })) as PopupCanaryReply | undefined;
    const rootEl = doc.querySelector(".popup-root");
    if (rootEl !== null && raw?.probe !== undefined) {
      const granted = String(raw.probe.fixtureGranted);
      const ungranted = String(raw.probe.ungrantedGranted);
      const badge = raw.probe.badgeReadBack ?? "none";
      const optHost = String(raw.probe.manifestHasOptionalHostPermissions === true);
      const rev = String(raw.preferencesRevision ?? 0);
      const status = raw.statusKind ?? "unknown";
      let markerEl = doc.getElementById("unpolar-023-canary");
      if (markerEl === null) {
        markerEl = doc.createElement("p");
        markerEl.id = "unpolar-023-canary";
        markerEl.className = "popup-status";
        rootEl.appendChild(markerEl);
      }
      markerEl.setAttribute(
        "data-unpolar-023-popup",
        `granted=${granted};ungranted=${ungranted};badge=${badge};optHost=${optHost};rev=${rev};status=${status}`,
      );
      markerEl.textContent = `unpolar-023-popup:granted=${granted}:ungranted=${ungranted}:badge=${badge}:optHost=${optHost}:rev=${rev}:status=${status}`;
    }
  } catch {
    // Keep standard localized popup content if background canary is unavailable.
  }
}

if (typeof document !== "undefined") {
  void initializeFixtureLifecyclePopup(document);
}
