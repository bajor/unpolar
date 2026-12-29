/**
 * Debug fixture-only loopback content-script bootstrapper for Task 045a (020a isolated route).
 * Maps `http://127.0.0.1:<port>/fixture-045a/<siteId>/<subpath>` to the plugin's declared canonical
 * HTTPS URL while preserving `origin: window.location.origin` for trusted loopback bridge checks.
 * Emits a non-invasive status marker ONLY when `?probe045a=1` is present in the fixture query string.
 * Bundled exclusively into `build/web-extension-fixture/content-<siteId>.js`; never shipped in Release.
 */

import type { SitePlugin } from "@unpolar/content-filtering/Composition";

import { getSafariExtensionApi } from "../browserApi.js";
import {
  type BundledSiteBootstrapOptions,
  type BundledSiteRuntime,
  bootstrapBundledSiteContentScript,
  resolveSitePluginFromModule,
} from "./siteEntry.js";

const FIXTURE_ROUTE_PREFIX = "/fixture-045a/";
const PROBE_MARKER_ID = "unpolar-045a-status";

/** Derive the logical canonical HTTPS URL for a `020a` loopback fixture path using only `plugin.manifest`. */
export function mapLoopbackFixtureUrlToPluginUrl(plugin: SitePlugin, loopbackUrl: URL): URL | null {
  if (loopbackUrl.hostname !== "127.0.0.1") return null;
  const sitePrefix = `${FIXTURE_ROUTE_PREFIX}${plugin.manifest.siteId}`;
  if (loopbackUrl.pathname !== sitePrefix && !loopbackUrl.pathname.startsWith(`${sitePrefix}/`)) {
    return null;
  }
  const firstMatch = plugin.manifest.matches[0];
  if (typeof firstMatch !== "string" || !firstMatch.startsWith("https://")) return null;
  const baseOrigin = new URL(firstMatch.replace(/\*$/, "")).origin;
  const remainder = loopbackUrl.pathname.slice(sitePrefix.length);
  const targetPath = remainder.length === 0 ? "/" : remainder;
  return new URL(`${baseOrigin}${targetPath}${loopbackUrl.search}${loopbackUrl.hash}`);
}

function upsertProbeMarker(doc: Document, text: string): void {
  const existing = doc.getElementById(PROBE_MARKER_ID);
  if (existing !== null) {
    existing.textContent = text;
    return;
  }
  const el = doc.createElement("p");
  el.setAttribute("id", PROBE_MARKER_ID);
  el.setAttribute("role", "status");
  el.textContent = text;
  doc.body.appendChild(el);
}

/** Bootstrap one bundled `@unpolar/sites` plugin on the isolated `020a` loopback fixture route. */
export function bootstrapFixtureSiteContentScript(
  siteModule: Readonly<Record<string, unknown>>,
  options: Omit<BundledSiteBootstrapOptions, "getUrl" | "originOverride"> = {},
): BundledSiteRuntime | null {
  const plugin = resolveSitePluginFromModule(siteModule);
  const readLoopbackUrl = (): URL | undefined =>
    options.url ??
    (typeof window !== "undefined" && typeof window.location.href === "string"
      ? new URL(window.location.href)
      : undefined);

  const initialLoopback = readLoopbackUrl();
  if (initialLoopback === undefined) return null;
  const initialMapped = mapLoopbackFixtureUrlToPluginUrl(plugin, initialLoopback);
  if (initialMapped === null) return null;

  const probeEnabled = new URLSearchParams(initialLoopback.search).get("probe045a") === "1";
  const doc = options.document ?? (typeof document !== "undefined" ? document : undefined);
  const api = options.api ?? getSafariExtensionApi();
  const baseSend =
    options.sendRuntimeMessage ??
    (api?.runtime?.sendMessage !== undefined
      ? (msg: unknown) => api.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined)
      : undefined);

  let reportedHealth = "none";
  const writeProbe = (mode: string): void => {
    if (!probeEnabled || doc === undefined) return;
    upsertProbeMarker(doc, `unpolar-045a:${plugin.manifest.siteId}:${mode}:${reportedHealth}`);
  };

  const runtime = bootstrapBundledSiteContentScript(siteModule, {
    ...options,
    api,
    document: doc,
    url: initialMapped,
    getUrl: () => {
      const latest = readLoopbackUrl();
      return (
        (latest !== undefined ? mapLoopbackFixtureUrlToPluginUrl(plugin, latest) : null) ??
        initialMapped
      );
    },
    originOverride: initialLoopback.origin,
    autoStart: false,
    sendRuntimeMessage: probeEnabled
      ? (msg: unknown) => {
          if (typeof msg === "object" && msg !== null) {
            const rec = msg as {
              readonly type?: unknown;
              readonly health?: { readonly kind?: unknown };
            };
            if (rec.type === "ReportPluginHealth" && typeof rec.health?.kind === "string") {
              const matchKind =
                doc !== undefined ? plugin.matchesPage(initialMapped, doc).kind : "Supported";
              reportedHealth =
                matchKind === "Idle" && rec.health.kind === "ok" ? "idle" : rec.health.kind;
              writeProbe("active");
            }
          }
          return baseSend !== undefined ? baseSend(msg) : Promise.resolve(undefined);
        }
      : options.sendRuntimeMessage,
  });

  if (runtime !== null && options.autoStart !== false && api?.runtime?.sendMessage !== undefined) {
    void runtime.controller.start().then((st) => {
      writeProbe(st.mode);
    });
  }
  return runtime;
}
