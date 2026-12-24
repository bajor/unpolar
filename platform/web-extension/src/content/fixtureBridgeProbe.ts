/**
 * Isolated Debug-only Safari fixture loopback bridge probe (Task 021).
 * Bundled exclusively into `build/web-extension-fixture/content.js` for Debug/Test builds;
 * never imported by production Release `platform/web-extension/dist/content.js`.
 */

import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";
import { createContentBridgeClient } from "./bridgeClient.js";
import { INERT_CONTENT_STATE } from "./index.js";

export { INERT_CONTENT_STATE };
export const BRIDGE_PROBE_MARKER_ID = "unpolar-bridge-probe-status";

const LOOPBACK_PROTOCOL = "http:";
const LOOPBACK_HOST = "127.0.0.1";
const LOOPBACK_PORT = "41973";
const PROBE_RUN_RE = /^[A-Za-z0-9_-]{1,32}$/;

interface ProbeLocationLike {
  readonly protocol: string;
  readonly hostname: string;
  readonly port: string;
  readonly pathname: string;
  readonly origin: string;
  readonly search?: string;
}

interface ProbeElementLike {
  setAttribute(name: string, value: string): void;
  appendChild(node: unknown): unknown;
}

interface ProbeDocumentLike {
  readonly body: ProbeElementLike | null;
  readonly documentElement: ProbeElementLike | null;
  createElement(tagName: string): ProbeElementLike;
  createTextNode(data: string): unknown;
}

function parseProbeRunSuffix(search: string | undefined): string {
  if (typeof search !== "string" || search.length === 0) return "1";
  const raw = new URLSearchParams(search).get("probeRun");
  return raw !== null && PROBE_RUN_RE.test(raw) ? raw : "1";
}

function mountBridgeStatusMarker(doc: ProbeDocumentLike, text: string): void {
  const container = doc.body ?? doc.documentElement;
  if (container === null) return;
  const el = doc.createElement("p");
  el.setAttribute("id", BRIDGE_PROBE_MARKER_ID);
  el.setAttribute("role", "status");
  el.appendChild(doc.createTextNode(text));
  container.appendChild(el);
}

/**
 * Exercise the real Safari bridge on the isolated Debug loopback probe paths only.
 * Reads zero page DOM text and performs zero consent bypass.
 */
export async function runFixtureBridgeProbeIfApplicable(
  location: ProbeLocationLike,
  doc: ProbeDocumentLike,
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
): Promise<string | null> {
  const isLoopback =
    location.protocol === LOOPBACK_PROTOCOL &&
    location.hostname === LOOPBACK_HOST &&
    location.port === LOOPBACK_PORT;
  if (!isLoopback) return null;
  if (location.pathname !== "/bridge-probe" && location.pathname !== "/bridge-origin-mismatch") {
    return null;
  }

  const isMismatchProbe = location.pathname === "/bridge-origin-mismatch";
  const runSuffix = parseProbeRunSuffix(location.search);
  const requestId = isMismatchProbe ? `req-safari-b2-${runSuffix}` : `req-safari-b1-${runSuffix}`;
  const declaredOrigin = isMismatchProbe ? ["https:", "", "x.com"].join("/") : location.origin;
  const client = createContentBridgeClient({
    sendRuntimeMessage:
      api?.runtime?.sendMessage !== undefined
        ? (msg) => api.runtime?.sendMessage?.(msg) ?? Promise.resolve(undefined)
        : undefined,
    maxRestartRetries: 0,
  });

  const outcome = await client.requestPageState({
    requestId,
    siteId: "fixture-loopback",
    origin: declaredOrigin,
    pageSessionId: "sess-safari-probe-1",
  });

  let markerText: string;
  if (outcome.kind === "ok") {
    const reason = "reason" in outcome.value.status ? `.${outcome.value.status.reason}` : "";
    markerText = `unpolar-bridge-ok:${outcome.value.requestId}:${outcome.value.status.kind}${reason}`;
  } else {
    markerText = `unpolar-bridge-rejected:${requestId}:${outcome.error.code}`;
  }
  mountBridgeStatusMarker(doc, markerText);
  return markerText;
}

if (typeof window !== "undefined" && typeof document !== "undefined") {
  void runFixtureBridgeProbeIfApplicable(window.location, document);
}
