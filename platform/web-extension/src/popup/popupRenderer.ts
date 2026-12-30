/**
 * Pure DOM renderer for the MV3 Safari extension popup (Task 039, B1-B8, P10, P12).
 * Uses strictly native HTML `<input type="checkbox" role="switch">` + `<label>` controls,
 * displays native status wording verbatim, and preserves focus across re-renders.
 */

import type { SiteStatus } from "@unpolar/shared-contracts";

import { resolveLocalizedMessage, type SafariExtensionApi } from "../browserApi.js";
import type { PopupRenderedSite, PopupStatePayload } from "../popupProtocol.js";

export interface PopupToggleHandlers {
  readonly onSiteToggle: (siteId: string, desiredEnabled: boolean) => void;
  readonly onGlobalToggle: (desiredEnabled: boolean) => void;
  readonly onRequestSiteAccess?: ((siteId: string, matches: readonly string[]) => void) | undefined;
}

export interface PopupRenderOptions {
  readonly state: PopupStatePayload;
  readonly alertMessage: string | null;
  readonly pendingControlId: string | null;
  readonly seenOverrides: ReadonlySet<string>;
  readonly api: SafariExtensionApi | undefined;
  readonly handlers: PopupToggleHandlers;
}

const SITE_SWITCH_PREFIX = "switch-site-";
export const GLOBAL_SWITCH_ID = "switch-global-filtering";

/** Determine committed checkbox state purely from native `SiteStatus` (B4: denied stays ON). */
export function isSiteSwitchChecked(status: SiteStatus): boolean {
  switch (status.kind) {
    case "on":
    case "needsSafariAccess":
    case "degraded":
    case "modelUnavailable":
      return true;
    case "off":
    case "paused":
    case "unsupported":
      return false;
  }
}

/** Disable site switches for every `Paused` and `Unsupported` state. */
export function isSiteSwitchDisabled(status: SiteStatus): boolean {
  return status.kind === "paused" || status.kind === "unsupported";
}

/** Disable the global filtering switch when native consent or store state cannot commit changes. */
export function isGlobalSwitchDisabled(state: PopupStatePayload): boolean {
  if (state.consentStatus !== "current") return true;
  return state.sites.some(
    (site) =>
      site.status.kind === "paused" &&
      (site.status.reason === "locked" || site.status.reason === "storageError"),
  );
}

function createTextElement(
  doc: Document,
  tag: string,
  className: string,
  text: string,
): HTMLElement {
  const el = doc.createElement(tag);
  el.className = className;
  el.textContent = text;
  return el;
}

function cloneSwitchInput(doc: Document, templateId: string): HTMLInputElement {
  const tpl = doc.getElementById(templateId);
  if (tpl !== null && "content" in tpl) {
    const first = (tpl as HTMLTemplateElement).content.firstElementChild;
    const candidate = first?.cloneNode(true);
    if (candidate !== undefined && "type" in candidate) {
      return candidate as HTMLInputElement;
    }
  }
  const input = doc.createElement("input");
  input.type = "checkbox";
  input.className = "popup-switch";
  input.setAttribute("role", "switch");
  return input;
}

function buildSwitchControl(
  doc: Document,
  id: string,
  templateId: string,
  checked: boolean,
  disabled: boolean,
  controlBusy: boolean,
  anyBusy: boolean,
  accessibleLabel: string,
  onToggle: (desired: boolean) => void,
): HTMLInputElement {
  const input = cloneSwitchInput(doc, templateId);
  input.id = id;
  input.setAttribute("aria-label", accessibleLabel);
  input.setAttribute("aria-checked", String(checked));
  input.checked = checked;
  input.disabled = disabled;
  if (!disabled && anyBusy) input.setAttribute("aria-disabled", "true");
  if (controlBusy) input.setAttribute("aria-busy", "true");
  input.addEventListener("change", () => {
    const desired = input.checked;
    // Never show requested state before the native store commits (B3); keep focusable while busy.
    input.checked = checked;
    input.setAttribute("aria-checked", String(checked));
    if (disabled || anyBusy) return;
    onToggle(desired);
  });
  return input;
}

function buildSiteListItem(
  doc: Document,
  site: PopupRenderedSite,
  opts: PopupRenderOptions,
): HTMLElement {
  const item = doc.createElement("li");
  item.className = "popup-site-entry";
  item.setAttribute("data-site-id", site.siteId);
  if (site.isCurrentTab) item.setAttribute("data-current-site", "true");

  const row = doc.createElement("div");
  row.className = "popup-control-row";

  const switchId = `${SITE_SWITCH_PREFIX}${site.siteId}`;
  const label = doc.createElement("label");
  label.className = "popup-switch-label";
  label.setAttribute("for", switchId);
  label.textContent = site.name;

  const showNew = site.isNew && !opts.seenOverrides.has(site.siteId);
  if (showNew) {
    const badge = createTextElement(
      doc,
      "span",
      "popup-new-badge",
      resolveLocalizedMessage(opts.api, "popup_new_badge", "New"),
    );
    badge.setAttribute("data-new-badge", site.siteId);
    label.appendChild(badge);
  }

  const accessibleLabel = resolveLocalizedMessage(
    opts.api,
    "popup_site_switch_label",
    "Filter $1",
    [site.name],
  );
  const input = buildSwitchControl(
    doc,
    switchId,
    "popup-site-switch-template",
    isSiteSwitchChecked(site.status),
    isSiteSwitchDisabled(site.status),
    opts.pendingControlId === switchId,
    opts.pendingControlId !== null,
    accessibleLabel,
    (desired) => {
      opts.handlers.onSiteToggle(site.siteId, desired);
    },
  );
  row.appendChild(label);
  row.appendChild(input);
  item.appendChild(row);

  const readsText = resolveLocalizedMessage(opts.api, "popup_reads_prefix", "Reads: $1", [
    site.reads.join(", "),
  ]);
  item.appendChild(createTextElement(doc, "p", "popup-site-meta", readsText));

  const statusLine = createTextElement(doc, "p", "popup-site-status", site.statusText);
  statusLine.setAttribute("data-site-status", site.siteId);
  item.appendChild(statusLine);

  if (
    site.canRequestSafariAccess === true &&
    site.matches !== undefined &&
    site.matches.length > 0
  ) {
    const allowBtn = doc.createElement("button");
    allowBtn.type = "button";
    allowBtn.className = "popup-allow-btn";
    allowBtn.setAttribute("data-allow-site", site.siteId);
    allowBtn.textContent = resolveLocalizedMessage(opts.api, "popup_allow_button", "Allow");
    const exactMatches = site.matches;
    allowBtn.addEventListener("click", () => {
      opts.handlers.onRequestSiteAccess?.(site.siteId, exactMatches);
    });
    item.appendChild(allowBtn);
  }

  if (site.needsSafariGuidance) {
    const guidance = createTextElement(doc, "p", "popup-guidance", opts.state.safariAccessGuidance);
    guidance.setAttribute("data-safari-guidance", site.siteId);
    item.appendChild(guidance);
  }

  return item;
}

function buildSiteSection(
  doc: Document,
  headingText: string,
  sectionAttr: string,
  sites: readonly PopupRenderedSite[],
  opts: PopupRenderOptions,
): HTMLElement {
  const section = doc.createElement("section");
  section.className = "popup-section";
  section.setAttribute("data-section", sectionAttr);
  section.appendChild(createTextElement(doc, "h2", "popup-section-heading", headingText));
  const list = doc.createElement("ul");
  list.className = "popup-site-list";
  for (const site of sites) {
    list.appendChild(buildSiteListItem(doc, site, opts));
  }
  section.appendChild(list);
  return section;
}

function buildGlobalSection(doc: Document, opts: PopupRenderOptions): HTMLElement {
  const section = doc.createElement("section");
  section.className = "popup-section";
  section.setAttribute("data-section", "all-filtering");

  const row = doc.createElement("div");
  row.className = "popup-control-row";
  const allLabelText = resolveLocalizedMessage(
    opts.api,
    "popup_all_filtering_label",
    "All filtering",
  );
  const label = doc.createElement("label");
  label.className = "popup-switch-label";
  label.setAttribute("for", GLOBAL_SWITCH_ID);
  label.textContent = allLabelText;

  const input = buildSwitchControl(
    doc,
    GLOBAL_SWITCH_ID,
    "popup-global-filtering-template",
    opts.state.globalFilteringEnabled,
    isGlobalSwitchDisabled(opts.state),
    opts.pendingControlId === GLOBAL_SWITCH_ID,
    opts.pendingControlId !== null,
    allLabelText,
    (desired) => {
      opts.handlers.onGlobalToggle(desired);
    },
  );
  row.appendChild(label);
  row.appendChild(input);
  section.appendChild(row);

  const revText = resolveLocalizedMessage(opts.api, "popup_revision_label", "Revision $1", [
    String(opts.state.effectiveRevision.preferencesRevision),
  ]);
  const revEl = createTextElement(doc, "p", "popup-revision", revText);
  revEl.setAttribute(
    "data-committed-revision",
    String(opts.state.effectiveRevision.preferencesRevision),
  );
  section.appendChild(revEl);
  return section;
}

function updateTopStatusLine(
  doc: Document,
  state: PopupStatePayload,
  api: SafariExtensionApi | undefined,
): void {
  const headingEl = doc.getElementById("popup-heading");
  if (headingEl !== null) {
    headingEl.textContent = resolveLocalizedMessage(api, "popup_heading", "unpolar");
  }
  const statusEl = doc.getElementById("popup-status");
  if (statusEl === null) return;

  if (state.currentPageState === "unsupported" && state.catalogEmpty) {
    const unsupported = resolveLocalizedMessage(
      api,
      "popup_unsupported_page",
      "This page is not supported by unpolar.",
    );
    const noSites = resolveLocalizedMessage(
      api,
      "popup_no_sites_status",
      "No sites are configured in this build.",
    );
    statusEl.textContent = `${unsupported} ${noSites}`;
    statusEl.hidden = false;
    return;
  }
  if (state.currentPageState === "unsupported") {
    statusEl.textContent = resolveLocalizedMessage(
      api,
      "popup_unsupported_page",
      "This page is not supported by unpolar.",
    );
    statusEl.hidden = false;
    return;
  }
  if (state.catalogEmpty) {
    statusEl.textContent = resolveLocalizedMessage(
      api,
      "popup_no_sites_status",
      "No sites are configured in this build.",
    );
    statusEl.hidden = false;
    return;
  }
  if (state.currentPageState === "unknown") {
    statusEl.textContent = state.safariAccessGuidance;
    statusEl.hidden = false;
    return;
  }
  statusEl.textContent = "";
  statusEl.hidden = true;
}

/** Render the full popup DOM from native-backed `PopupStatePayload` while preserving focus. */
export function renderPopupState(doc: Document, opts: PopupRenderOptions): void {
  const activeId =
    doc.activeElement !== null &&
    typeof doc.activeElement.id === "string" &&
    doc.activeElement.id.length > 0
      ? doc.activeElement.id
      : null;

  updateTopStatusLine(doc, opts.state, opts.api);

  const rootEl = doc.querySelector(".popup-root");
  if (rootEl !== null) {
    rootEl.setAttribute(
      "data-state",
      opts.state.catalogEmpty
        ? "no-sites"
        : opts.state.currentPageState === "unsupported"
          ? "unsupported-page"
          : "ready",
    );
  }

  const contentEl = doc.getElementById("popup-content");
  if (contentEl === null) return;
  contentEl.replaceChildren();

  if (opts.alertMessage !== null) {
    const alertEl = createTextElement(doc, "p", "popup-alert", opts.alertMessage);
    alertEl.setAttribute("role", "alert");
    alertEl.setAttribute("data-popup-alert", "true");
    contentEl.appendChild(alertEl);
  }

  const currentSites = opts.state.sites.filter((site) => site.isCurrentTab);
  const otherSites = opts.state.sites.filter((site) => !site.isCurrentTab);

  if (currentSites.length > 0) {
    contentEl.appendChild(
      buildSiteSection(
        doc,
        resolveLocalizedMessage(opts.api, "popup_current_site_heading", "Current site"),
        "current-site",
        currentSites,
        opts,
      ),
    );
  }
  if (otherSites.length > 0) {
    contentEl.appendChild(
      buildSiteSection(
        doc,
        resolveLocalizedMessage(opts.api, "popup_other_sites_heading", "Supported sites"),
        "other-sites",
        otherSites,
        opts,
      ),
    );
  }
  if (!opts.state.catalogEmpty) {
    contentEl.appendChild(buildGlobalSection(doc, opts));
  }

  contentEl.hidden = contentEl.childNodes.length === 0;

  if (activeId !== null) {
    const target = doc.getElementById(activeId);
    if (target !== null && typeof target.focus === "function") {
      target.focus();
    }
  }
}
