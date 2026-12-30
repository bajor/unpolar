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
  const m = (key: string, subs?: readonly string[]) => msg(api, `status_${key}`, subs);
  const k = status.kind;
  if (k === "unsupported") return m("unsupported", [String(status.format)]);
  if (k === "paused") return m(`paused_${toSnake(status.reason)}`);
  if (k === "off") return m("off");
  if (k === "needsSafariAccess") return m("needs_safari_access");
  if (k === "modelUnavailable") {
    return m("model_unavailable", [msg(api, `reason_${toSnake(status.reason)}`)]);
  }
  if (k === "degraded") {
    return status.reason === "extractionBroken"
      ? m("degraded_extraction_broken")
      : m("degraded_reduced_rate", [msg(api, `reason_${toSnake(status.reason)}`)]);
  }
  return params.activeQuestions <= 0
    ? m("on_no_filters")
    : params.safariAccess === "unknown" && !params.hasCurrentTabPluginReport
      ? m("on_safari_unknown")
      : m("on_active_questions", [String(params.activeQuestions)]);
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
  return response.consentStatus !== "current" ||
    response.modelReadiness.kind === "needsPreparation" ||
    response.sites.some(
      ({ status: s }) =>
        s.kind === "paused" && (s.reason === "agreementMissing" || s.reason === "needsPreparation"),
    )
    ? "!"
    : "";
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

export function patternMatchesUrl(pattern: string, parsedUrl: URL): boolean {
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

/** Check Safari host access for an explicit list of exact match patterns (`039`, `082a`). */
export async function resolveSafariAccessForPatterns(
  patterns: readonly string[],
  api: SafariExtensionApi | undefined,
  pageUrl?: string,
): Promise<SafariAccessState> {
  const perms = api?.permissions;
  if (typeof perms?.contains !== "function") return "unknown";
  try {
    if (pageUrl) {
      const parsed = new URL(pageUrl);
      const matched = patterns.find((p) => patternMatchesUrl(p, parsed));
      if (matched !== undefined)
        return (await perms.contains({ origins: [matched] })) ? "granted" : "notGranted";
    }
    for (const p of patterns) {
      if (await perms.contains({ origins: [p] })) return "granted";
    }
    return "notGranted";
  } catch {
    return "unknown";
  }
}

/** Match an active tab URL against generated catalog patterns, returning its `siteId` or `null`. */
export function matchTabUrlToSiteId(
  tabUrl: string | undefined,
  catalog: SiteCatalog,
): string | null {
  return findMatchingImportedSite(tabUrl, catalog.sites)?.siteId ?? null;
}

/** Evaluate Safari host access for one catalog site without forcing unrelated domain aliases. */
export const resolveSafariAccessForSite = (
  site: SiteCatalogEntry,
  api: SafariExtensionApi | undefined,
  pageUrl?: string,
): Promise<SafariAccessState> =>
  resolveSafariAccessForPatterns(
    site.matches.map((m) => m.pattern),
    api,
    pageUrl,
  );

/** Find the first catalog or imported site entry whose patterns match `rawUrl`. */
export function findMatchingImportedSite<
  T extends { readonly matches: readonly (string | { readonly pattern: string })[] },
>(rawUrl: string | undefined, docs: Iterable<T>): T | undefined {
  if (!rawUrl) return undefined;
  try {
    const parsed = new URL(rawUrl);
    for (const doc of docs) {
      if (
        doc.matches.some((m) => patternMatchesUrl(typeof m === "string" ? m : m.pattern, parsed))
      ) {
        return doc;
      }
    }
  } catch {
    return undefined;
  }
  return undefined;
}

/** Order entries with the active tab's supported site first, then remaining order (B1). */
export function orderSitesForPopup<T extends { readonly siteId: string }>(
  catalogOrSites: SiteCatalog | readonly T[],
  currentSiteId: string | null,
): readonly T[] {
  const list: readonly T[] = Array.isArray(catalogOrSites)
    ? (catalogOrSites as readonly T[])
    : ((catalogOrSites as SiteCatalog).sites as unknown as readonly T[]);
  const cur = currentSiteId !== null ? list.find((s) => s.siteId === currentSiteId) : undefined;
  return cur ? [cur, ...list.filter((s) => s.siteId !== currentSiteId)] : list;
}
