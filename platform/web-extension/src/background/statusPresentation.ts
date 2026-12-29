/**
 * Pure background-side localized wording formatter, toolbar badge evaluator, and catalog matcher (Task 039).
 * Uses `_locales/{en,pl}/messages.json` as the single source of truth for section 6 item 6 wording.
 */

import type {
  NativeResponseMessage,
  RevisionConflictReason,
  SafariAccessState,
  SiteCatalog,
  SiteCatalogEntry,
  SiteStatus,
} from "@unpolar/shared-contracts";

import { resolveLocalizedMessage, type SafariExtensionApi } from "../browserApi.js";

type SiteStatusReply = Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>;

export interface StatusWordingParams {
  readonly activeQuestions: number;
  readonly safariAccess: SafariAccessState;
  readonly hasCurrentTabPluginReport: boolean;
}

function toSnake(camel: string): string {
  return camel.replace(/[A-Z]/g, (ch) => `_${ch.toLowerCase()}`);
}

function msg(api: SafariExtensionApi | undefined, key: string, subs?: readonly string[]): string {
  return resolveLocalizedMessage(api, key, key, subs);
}

/** Render localized section 6 item 6 status wording strictly from the typed `SiteStatus` enum. */
export function formatSiteStatusLine(
  status: SiteStatus,
  params: StatusWordingParams,
  api?: SafariExtensionApi,
): string {
  switch (status.kind) {
    case "paused":
      return msg(api, `status_paused_${toSnake(status.reason)}`);
    case "off":
      return msg(api, "status_off");
    case "modelUnavailable":
      return msg(api, "status_model_unavailable", [msg(api, `reason_${toSnake(status.reason)}`)]);
    case "needsSafariAccess":
      return msg(api, "status_needs_safari_access");
    case "degraded":
      return status.reason === "extractionBroken"
        ? msg(api, "status_degraded_extraction_broken")
        : msg(api, "status_degraded_reduced_rate", [msg(api, `reason_${toSnake(status.reason)}`)]);
    case "on":
      if (params.activeQuestions <= 0) return msg(api, "status_on_no_filters");
      if (params.safariAccess === "unknown" && !params.hasCurrentTabPluginReport) {
        return msg(api, "status_on_safari_unknown");
      }
      return msg(api, "status_on_active_questions", [String(params.activeQuestions)]);
  }
}

/** Render localized conflict wording for explicit native `SetFilteringResponse` conflicts. */
export function formatConflictMessage(
  reason: RevisionConflictReason,
  committedRevision: number,
  api?: SafariExtensionApi,
): string {
  return msg(
    api,
    `popup_conflict_${toSnake(reason)}`,
    reason === "staleRevision" ? [String(committedRevision)] : undefined,
  );
}

/** Compute the Safari toolbar badge text from a native `GetSiteStatusResponse` (Deliver 2, B7). */
export function computeToolbarBadgeText(response: SiteStatusReply): "!" | "" {
  const needsAttention =
    response.consentStatus !== "current" ||
    response.modelReadiness.kind === "needsPreparation" ||
    response.sites.some(
      (entry) =>
        entry.status.kind === "paused" &&
        (entry.status.reason === "agreementMissing" || entry.status.reason === "needsPreparation"),
    );
  return needsAttention ? "!" : "";
}

/** Reflect attention badge state via `browser.action.setBadgeText`, ignoring unsupported APIs. */
export async function syncToolbarBadge(
  api: SafariExtensionApi | undefined,
  text: "!" | "",
): Promise<void> {
  if (typeof api?.action?.setBadgeText !== "function") return;
  try {
    await api.action.setBadgeText({ text });
  } catch {
    // Non-fatal: toolbar badge is supplementary guidance (task 023).
  }
}

function patternMatchesUrl(pattern: string, parsedUrl: URL): boolean {
  if (parsedUrl.protocol !== "https:" || !pattern.startsWith("https://")) return false;
  const rest = pattern.slice(8);
  const slash = rest.indexOf("/");
  if (slash <= 0 || parsedUrl.hostname.toLowerCase() !== rest.slice(0, slash).toLowerCase()) {
    return false;
  }
  const tail = rest.slice(slash);
  return tail.endsWith("*")
    ? parsedUrl.pathname.startsWith(tail.slice(0, -1))
    : parsedUrl.pathname === tail;
}

/** Match an active tab URL against generated catalog patterns, returning its `siteId` or `null`. */
export function matchTabUrlToSiteId(
  tabUrl: string | undefined,
  catalog: SiteCatalog,
): string | null {
  if (typeof tabUrl !== "string" || tabUrl.length === 0) return null;
  try {
    const parsed = new URL(tabUrl);
    return (
      catalog.sites.find((site) => site.matches.some((m) => patternMatchesUrl(m.pattern, parsed)))
        ?.siteId ?? null
    );
  } catch {
    return null;
  }
}

/**
 * Evaluate Safari host access for one site without forcing unrelated domain aliases to be granted.
 * When `pageUrl` matches a specific host pattern, checks that host only;
 * otherwise returns `"granted"` if any declared host pattern for the site is granted.
 */
export async function resolveSafariAccessForSite(
  site: SiteCatalogEntry,
  api: SafariExtensionApi | undefined,
  pageUrl?: string,
): Promise<SafariAccessState> {
  if (typeof api?.permissions?.contains !== "function") return "unknown";
  try {
    if (typeof pageUrl === "string" && pageUrl.length > 0) {
      const parsed = new URL(pageUrl);
      const matched = site.matches.find((m) => patternMatchesUrl(m.pattern, parsed));
      if (matched !== undefined) {
        return (await api.permissions.contains({ origins: [matched.pattern] }))
          ? "granted"
          : "notGranted";
      }
    }
    for (const match of site.matches) {
      if (await api.permissions.contains({ origins: [match.pattern] })) return "granted";
    }
    return "notGranted";
  } catch {
    return "unknown";
  }
}

/** Order catalog entries with the active tab's supported site first, then remaining catalog order (B1). */
export function orderSitesForPopup(
  catalog: SiteCatalog,
  currentSiteId: string | null,
): readonly SiteCatalogEntry[] {
  if (currentSiteId === null) return catalog.sites;
  const current = catalog.sites.find((site) => site.siteId === currentSiteId);
  return current === undefined
    ? catalog.sites
    : [current, ...catalog.sites.filter((site) => site.siteId !== currentSiteId)];
}
