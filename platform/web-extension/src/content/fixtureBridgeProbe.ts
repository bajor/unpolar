/**
 * Isolated Debug-only Safari fixture loopback bridge and lifecycle canary probe (Tasks 021, 023 & 042).
 * Bundled exclusively into `build/web-extension-fixture/content.js` for Debug/Test builds;
 * never imported by production Release `platform/web-extension/dist/content.js`.
 */

import { getSafariExtensionApi, type SafariExtensionApi } from "../browserApi.js";
import { createContentBridgeClient } from "./bridgeClient.js";
import { createPageActivationController } from "./pageActivation.js";

export const BRIDGE_PROBE_MARKER_ID = "unpolar-bridge-probe-status";
export const LIFECYCLE_MARKER_ID = "u023-s";
export const LIFECYCLE_TRACE_ID = "u023-t";
export const ACTIVATION_MARKER_ID = "u042-s";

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
  remove?(): void;
}

interface ProbeDocumentLike {
  readonly body: ProbeElementLike | null;
  readonly documentElement: ProbeElementLike | null;
  readonly visibilityState?: string;
  getElementById?(id: string): ProbeElementLike | null;
  querySelectorAll?(selector: string): { readonly length: number };
  createElement(tagName: string): ProbeElementLike;
  createTextNode(data: string): unknown;
  addEventListener?(type: string, listener: () => void): void;
  removeEventListener?(type: string, listener: () => void): void;
}

function upsertMarker(doc: ProbeDocumentLike, id: string, text: string, tag = "p"): void {
  const ex = doc.getElementById?.(id);
  if (ex) {
    ex.textContent = text;
    return;
  }
  const c = doc.body ?? doc.documentElement;
  if (!c) return;
  const el = doc.createElement(tag);
  el.setAttribute("id", id);
  el.setAttribute("role", "status");
  el.appendChild(doc.createTextNode(text));
  c.appendChild(el);
}

const s = String;

function qParam(search: string | undefined, key: string, fb: string): string {
  const v = typeof search === "string" ? new URLSearchParams(search).get(key) : null;
  return v !== null && PROBE_RUN_RE.test(v) ? v : fb;
}

type CanaryCmd = (action: string, extra?: Readonly<Record<string, unknown>>) => Promise<unknown>;

async function runPageActivationCanary(
  loc: ProbeLocationLike,
  doc: ProbeDocumentLike,
  api: SafariExtensionApi,
  cmd: CanaryCmd,
): Promise<string> {
  const bg = ((await cmd("bgId")) as { readonly bg?: string } | null)?.bg ?? "unknown";
  let reads = 0;
  let post = 0;
  let obs = 0;
  let tore = false;
  const ctrlId = "u042-ctrl";
  const show = (st: ReturnType<ReturnType<typeof createPageActivationController>["getState"]>) => {
    const rev =
      (st.mode === "active" ? st.effectiveRevision : st.lastRevision)?.preferencesRevision ?? -1;
    const t = `unpolar-042-state:${st.mode}:rev=${s(rev)}:reads=${s(reads)}:obs=${s(obs)}:ctrl=${s(obs)}:post=${s(post)}:bg=${bg}`;
    upsertMarker(doc, ACTIVATION_MARKER_ID, t);
    return t;
  };
  const c = createPageActivationController({
    siteId: "fixture-loopback",
    origin: loc.origin,
    pageSessionId: `sess-042-${qParam(loc.search, "scenario", "b4")}-${qParam(loc.search, "run", "1")}`,
    api,
    doc: doc.addEventListener
      ? (doc as Required<Pick<ProbeDocumentLike, "addEventListener">> & ProbeDocumentLike)
      : undefined,
    win: typeof window !== "undefined" ? window : undefined,
    host: {
      startObservation: () => {
        obs = 1;
        doc.querySelectorAll?.("article");
        reads += 1;
        if (tore) post += 1;
        upsertMarker(doc, ctrlId, "unpolar-042-control");
        return {
          stopAndTeardown: () => {
            obs = 0;
            tore = true;
            doc.getElementById?.(ctrlId)?.remove?.();
          },
        };
      },
    },
    onStateChange: show,
  });
  return show(await c.start());
}

async function runLifecycleCanary(
  loc: ProbeLocationLike,
  doc: ProbeDocumentLike,
  api: SafariExtensionApi,
  cmd: CanaryCmd,
): Promise<string> {
  const mark = (text: string, id = LIFECYCLE_MARKER_ID, tag = "p"): void => {
    upsertMarker(doc, id, text, tag);
  };
  api.runtime?.onMessage?.addListener((raw) => {
    const m = raw as {
      readonly type?: string;
      readonly transition?: string;
      readonly status?: { readonly kind?: string };
      readonly effectiveRevision?: { readonly preferencesRevision?: number };
    } | null;
    if (m?.type === "SiteStateChanged") {
      const k = m.status?.kind ?? "unknown";
      mark(
        `unpolar-023-state:${k === "on" ? "active" : "inert"}:rev=${s(m.effectiveRevision?.preferencesRevision ?? -1)}:${k}:${m.transition ?? "none"}`,
      );
    }
    return undefined;
  });
  let busy = false;
  const fire = (trigger: "window.focus" | "visibilitychange"): void => {
    if (busy) return;
    busy = true;
    void cmd("trigger", { trigger })
      .then((r) => {
        const txt = (r as { readonly marker?: string } | null)?.marker;
        if (txt) mark(txt);
      })
      .finally(() => {
        busy = false;
      });
  };
  if (typeof window !== "undefined")
    window.addEventListener("focus", () => {
      fire("window.focus");
    });
  doc.addEventListener?.("visibilitychange", () => {
    if (doc.visibilityState === "visible") fire("visibilitychange");
  });
  const reply = (await cmd("pageLoad", { search: loc.search ?? "" })) as {
    readonly marker?: string;
    readonly trace?: string;
  } | null;
  const marker = reply?.marker ?? `unpolar-023-err:${JSON.stringify(reply ?? null)}`;
  mark(marker);
  if (reply?.trace) mark(reply.trace, LIFECYCLE_TRACE_ID, "pre");
  return marker;
}

/** Exercise the real Safari bridge and lifecycle canary on isolated Debug loopback paths only. */
export async function runFixtureBridgeProbeIfApplicable(
  loc: ProbeLocationLike,
  doc: ProbeDocumentLike,
  api: SafariExtensionApi | undefined = getSafariExtensionApi(),
): Promise<string | null> {
  if (loc.protocol !== "http:" || loc.hostname !== "127.0.0.1" || loc.port !== "41973") return null;
  const p = loc.pathname;
  const rt = api?.runtime;
  const send =
    rt?.sendMessage !== undefined
      ? (m: unknown) => rt.sendMessage?.(m) ?? Promise.resolve(undefined)
      : undefined;
  const isAct = p === "/page-activation-canary";
  if (isAct || p === "/lifecycle-canary") {
    if (api === undefined || send === undefined) return null;
    const cmd: CanaryCmd = (action, extra) => send({ type: CANARY_CMD, action, ...extra });
    return isAct
      ? runPageActivationCanary(loc, doc, api, cmd)
      : runLifecycleCanary(loc, doc, api, cmd);
  }
  const mis = p === "/bridge-origin-mismatch";
  if (!mis && p !== "/bridge-probe") return null;
  const requestId = `req-safari-${mis ? "b2" : "b1"}-${qParam(loc.search, "probeRun", "1")}`;
  const out = await createContentBridgeClient({
    sendRuntimeMessage: send,
    maxRestartRetries: 0,
  }).requestPageState({
    requestId,
    siteId: "fixture-loopback",
    origin: mis ? ["https:", "", "x.com"].join("/") : loc.origin,
    pageSessionId: "sess-safari-probe-1",
  });
  const text =
    out.kind === "ok"
      ? "kind" in out.value
        ? `unpolar-bridge-ok:${out.value.requestId}:inert.${out.value.reason}`
        : `unpolar-bridge-ok:${out.value.requestId}:${out.value.status.kind}${"reason" in out.value.status ? `.${out.value.status.reason}` : ""}`
      : `unpolar-bridge-rejected:${requestId}:${out.error.code}`;
  upsertMarker(doc, BRIDGE_PROBE_MARKER_ID, text);
  return text;
}

if (typeof window !== "undefined" && typeof document !== "undefined") {
  void runFixtureBridgeProbeIfApplicable(window.location, document);
}
