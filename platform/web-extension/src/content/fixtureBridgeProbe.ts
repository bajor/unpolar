/**
 * Isolated Debug-only Safari fixture loopback bridge and lifecycle canary probe (Tasks 021 & 023).
 * Bundled exclusively into `build/web-extension-fixture/content.js` for Debug/Test builds;
 * never imported by production Release `platform/web-extension/dist/content.js`.
 */

import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";
import { createContentBridgeClient } from "./bridgeClient.js";
import { INERT_CONTENT_STATE } from "./index.js";

export { INERT_CONTENT_STATE };
export const BRIDGE_PROBE_MARKER_ID = "unpolar-bridge-probe-status";
export const LIFECYCLE_MARKER_ID = "u023-s";
export const LIFECYCLE_TRACE_ID = "u023-t";

const PROBE_RUN_RE = /^[A-Za-z0-9_-]{1,32}$/;
const CANARY_CMD = "Canary023";

interface ProbeLocationLike {
  readonly protocol: string;
  readonly hostname: string;
  readonly port: string;
  readonly pathname: string;
  readonly origin: string;
  readonly search?: string;
}

interface ProbeElementLike {
  textContent?: string | null;
  setAttribute(name: string, value: string): void;
  appendChild(node: unknown): unknown;
}

interface ProbeDocumentLike {
  readonly body: ProbeElementLike | null;
  readonly documentElement: ProbeElementLike | null;
  readonly visibilityState?: string;
  getElementById?(id: string): ProbeElementLike | null;
  createElement(tagName: string): ProbeElementLike;
  createTextNode(data: string): unknown;
  addEventListener?(type: string, listener: () => void): void;
}

function upsertMarker(doc: ProbeDocumentLike, id: string, text: string, tag = "p"): void {
  const existing = doc.getElementById?.(id) ?? null;
  if (existing !== null) {
    existing.textContent = text;
    return;
  }
  const container = doc.body ?? doc.documentElement;
  if (container === null) return;
  const el = doc.createElement(tag);
  el.setAttribute("id", id);
  el.setAttribute("role", "status");
  el.appendChild(doc.createTextNode(text));
  container.appendChild(el);
}

async function runLifecycleCanary(
  location: ProbeLocationLike,
  doc: ProbeDocumentLike,
  api: SafariExtensionApi | undefined,
): Promise<string | null> {
  const runtime = api?.runtime;
  if (runtime?.sendMessage === undefined) return null;
  const send = (msg: unknown): Promise<unknown> =>
    runtime.sendMessage?.(msg) ?? Promise.resolve(undefined);
  runtime.onMessage?.addListener((raw) => {
    const m = raw as {
      readonly type?: string;
      readonly transition?: string;
      readonly status?: { readonly kind?: string; readonly reason?: string };
      readonly effectiveRevision?: { readonly preferencesRevision?: number };
    } | null;
    if (m?.type === "SiteStateChanged") {
      const k = m.status?.kind ?? "unknown";
      upsertMarker(
        doc,
        LIFECYCLE_MARKER_ID,
        `unpolar-023-state:${k === "on" ? "active" : "inert"}:rev=${String(m.effectiveRevision?.preferencesRevision ?? -1)}:${k}:${m.transition ?? "none"}`,
      );
    }
    return undefined;
  });
  let busy = false;
  const onEvent = (t: "window.focus" | "visibilitychange"): void => {
    if (busy) return;
    busy = true;
    void send({ type: CANARY_CMD, action: "trigger", trigger: t })
      .then((r) => {
        const txt = (r as { readonly marker?: string } | null)?.marker;
        if (txt) upsertMarker(doc, LIFECYCLE_MARKER_ID, txt);
      })
      .finally(() => {
        busy = false;
      });
  };
  if (typeof window !== "undefined")
    window.addEventListener("focus", () => {
      onEvent("window.focus");
    });
  doc.addEventListener?.("visibilitychange", () => {
    if (doc.visibilityState === "visible") onEvent("visibilitychange");
  });
  const reply = (await send({
    type: CANARY_CMD,
    action: "pageLoad",
    search: location.search ?? "",
  })) as {
    readonly marker?: string;
    readonly trace?: string;
  } | null;
  const marker = reply?.marker ?? `unpolar-023-err:${JSON.stringify(reply ?? null)}`;
  upsertMarker(doc, LIFECYCLE_MARKER_ID, marker);
  if (reply?.trace) upsertMarker(doc, LIFECYCLE_TRACE_ID, reply.trace, "pre");
  return marker;
}

/** Exercise the real Safari bridge and lifecycle canary on isolated Debug loopback paths only. */
export async function runFixtureBridgeProbeIfApplicable(
  location: ProbeLocationLike,
  doc: ProbeDocumentLike,
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
): Promise<string | null> {
  if (
    location.protocol !== "http:" ||
    location.hostname !== "127.0.0.1" ||
    location.port !== "41973"
  ) {
    return null;
  }
  if (location.pathname === "/lifecycle-canary") return runLifecycleCanary(location, doc, api);
  if (location.pathname !== "/bridge-probe" && location.pathname !== "/bridge-origin-mismatch") {
    return null;
  }

  const isMismatch = location.pathname === "/bridge-origin-mismatch";
  const rawRun =
    typeof location.search === "string"
      ? new URLSearchParams(location.search).get("probeRun")
      : null;
  const runSuffix = rawRun !== null && PROBE_RUN_RE.test(rawRun) ? rawRun : "1";
  const requestId = `req-safari-${isMismatch ? "b2" : "b1"}-${runSuffix}`;
  const outcome = await createContentBridgeClient({
    sendRuntimeMessage:
      api?.runtime?.sendMessage !== undefined
        ? (msg) => api.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined)
        : undefined,
    maxRestartRetries: 0,
  }).requestPageState({
    requestId,
    siteId: "fixture-loopback",
    origin: isMismatch ? ["https:", "", "x.com"].join("/") : location.origin,
    pageSessionId: "sess-safari-probe-1",
  });

  const markerText =
    outcome.kind === "ok"
      ? `unpolar-bridge-ok:${outcome.value.requestId}:${outcome.value.status.kind}${"reason" in outcome.value.status ? `.${outcome.value.status.reason}` : ""}`
      : `unpolar-bridge-rejected:${requestId}:${outcome.error.code}`;
  upsertMarker(doc, BRIDGE_PROBE_MARKER_ID, markerText);
  return markerText;
}

if (typeof window !== "undefined" && typeof document !== "undefined") {
  void runFixtureBridgeProbeIfApplicable(window.location, document);
}
