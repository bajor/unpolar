/**
 * Dynamically registered content-script entry point for user-pasted declarative `format: 1`
 * imported site documents (`082a`, `SITE-02`, `PERF-04`).
 * Registered exclusively by background `scripting.registerContentScripts` while the site is
 * `On` and granted in Safari; delegates strictly to the same `bootstrapSitePluginContentScript`
 * host as bundled plugins and imports the engine only via `@unpolar/content-filtering/Composition`.
 */

import {
  type SiteDocumentPublicSuffixResolver,
  createSiteDocumentPluginFromJson,
  createValidatedHostPublicSuffixResolver,
} from "@unpolar/content-filtering/Composition";

import { getSafariExtensionApi } from "../browserApi.js";
import {
  type BundledSiteBootstrapOptions,
  type BundledSiteRuntime,
  bootstrapSitePluginContentScript,
} from "./siteEntry.js";

export interface ImportedSiteDocumentReply {
  readonly ok: true;
  readonly siteId: string;
  readonly documentJson: string;
  readonly matches: readonly string[];
  readonly domains: readonly string[];
}

export interface ImportedSiteBootstrapOptions extends BundledSiteBootstrapOptions {
  readonly psl?: SiteDocumentPublicSuffixResolver | undefined;
}

function isImportedSiteDocumentReply(raw: unknown): raw is ImportedSiteDocumentReply {
  if (typeof raw !== "object" || raw === null) return false;
  const rec = raw as Readonly<Record<string, unknown>>;
  return (
    rec["ok"] === true &&
    typeof rec["siteId"] === "string" &&
    rec["siteId"].length > 0 &&
    typeof rec["documentJson"] === "string" &&
    Array.isArray(rec["matches"]) &&
    rec["matches"].every((m) => typeof m === "string") &&
    Array.isArray(rec["domains"]) &&
    rec["domains"].every((d) => typeof d === "string")
  );
}

/**
 * Fetch the active imported site document from background and boot the shared content host.
 * Returns `null` (0 DOM reads, 0 observers) if no active imported document matches this page.
 */
export async function bootstrapImportedSiteContentScript(
  options: ImportedSiteBootstrapOptions = {},
): Promise<BundledSiteRuntime | null> {
  const api = options.api ?? getSafariExtensionApi();
  const sendRuntime =
    options.sendRuntimeMessage ??
    (api?.runtime?.sendMessage !== undefined
      ? (msg: unknown) => api.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined)
      : undefined);
  const currentUrl =
    options.getUrl?.() ??
    options.url ??
    (typeof window !== "undefined" && typeof window.location.href === "string"
      ? new URL(window.location.href)
      : undefined);
  if (sendRuntime === undefined || currentUrl === undefined) return null;

  let rawReply: unknown;
  try {
    rawReply = await sendRuntime({
      type: "GetImportedSiteDocument",
      requestId: `imp-doc-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`,
      url: currentUrl.href,
    });
  } catch {
    return null;
  }
  if (!isImportedSiteDocumentReply(rawReply)) return null;

  const psl =
    options.psl ?? createValidatedHostPublicSuffixResolver(rawReply.matches, rawReply.domains);
  const built = createSiteDocumentPluginFromJson(rawReply.documentJson, rawReply.siteId, psl);
  if (!built.ok) return null;

  const domainOverride =
    options.domainOverride ?? psl.registrableDomain(currentUrl.hostname) ?? undefined;
  return bootstrapSitePluginContentScript(built.plugin, { ...options, domainOverride });
}

if (getSafariExtensionApi() !== undefined && typeof window !== "undefined") {
  void bootstrapImportedSiteContentScript();
}
