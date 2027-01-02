/**
 * Background-side native bridge adapter validating trusted sender origin, CON-01 schema,
 * bounds, deadlines, duplicates, bounded retry ownership, coalesced authoritative refresh,
 * tracked-tab `SiteStateChanged` broadcast, and nonpersistent restarts (Tasks 021, 038 & 042).
 */

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  EFFECTIVE_REVISION_KEYS,
  type EffectiveStateRevision,
  type ImportedSiteWireEntry,
  type NativeRequestMessage,
  type NativeResponseMessage,
  type PluginHealth,
  type SiteCatalog,
  type SiteStateTransition,
  type SiteStatus,
  type SiteStatusEntry,
  decodeInboundExtensionMessageObject,
  encodeContractMessageObject,
  formatContractSchemaVersion,
  isOlderRevision,
  revisionsEqual,
  validateOrigin,
} from "@unpolar/shared-contracts";

import {
  type BridgeError,
  type BridgeErrorCode,
  type BridgeOutcome,
  type BridgeRejectionWire,
  createBoundedRequestRing,
  createBridgeError,
  failedOutcome,
  mapContractDecodeError,
  toBridgeRejectionWire,
} from "../bridgeTypes.js";
import type { ExtensionMessageSender, SafariExtensionApi } from "../browserApi.js";
import type { NativeTransport } from "./batching/nativeTransport.js";
import {
  computeToolbarBadgeText,
  findMatchingImportedSite,
  matchTabUrlToSiteId,
  resolveSafariAccessForPatterns,
  resolveSafariAccessForSite,
  syncToolbarBadge,
} from "./statusPresentation.js";

export const DEFAULT_BRIDGE_TIMEOUT_MS = 5000;
export const BACKGROUND_MAX_IDEMPOTENT_RETRIES = 1;

export type TrustedOriginResult =
  | { readonly ok: true; readonly origin: string; readonly host: string }
  | { readonly ok: false; readonly error: BridgeError };

function parseOriginFromUrl(rawUrl: string | undefined): string | null {
  if (!rawUrl) return null;
  try {
    const p = new URL(rawUrl);
    return /^https?:$/.test(p.protocol) ? p.origin : null;
  } catch {
    return null;
  }
}

/** Derive trusted sender origin strictly from Safari `runtime.MessageSender`, never message fields (B2). */
export function extractTrustedSenderOrigin(
  sender: ExtensionMessageSender | undefined,
  expectedExtensionId?: string,
): TrustedOriginResult {
  const err = (code: BridgeErrorCode, field = F_ORIGIN): TrustedOriginResult => ({
    ok: false,
    error: createBridgeError(code, field),
  });
  if (expectedExtensionId && sender?.id !== undefined && sender.id !== expectedExtensionId) {
    return err("untrusted_sender", "sender.id");
  }
  const fromOrigin = parseOriginFromUrl(sender?.origin);
  const fromUrl = parseOriginFromUrl(sender?.url);
  if (fromOrigin && fromUrl && fromOrigin !== fromUrl) return err(ERR_ORIGIN_MISMATCH);
  const candidate = fromOrigin ?? fromUrl ?? parseOriginFromUrl(sender?.tab?.url);
  if (!candidate) return err("origin_unavailable");
  const v = validateOrigin(candidate);
  return v.ok
    ? { ok: true, origin: v.value, host: new URL(v.value).hostname.toLowerCase() }
    : err(ERR_ORIGIN_MISMATCH);
}

function siteIdMatchesTrustedHost(
  siteId: string,
  host: string,
  senderUrl: string,
  catalog: SiteCatalog | undefined,
  importedSites?: ReadonlyMap<string, ImportedSiteWireEntry>,
): boolean {
  if (host === "127.0.0.1") {
    return (
      siteId === "fixture-loopback" ||
      !!catalog?.sites.some((e) => e.siteId === siteId) ||
      !!importedSites?.has(siteId)
    );
  }
  const imp = importedSites?.get(siteId);
  if (imp) return findMatchingImportedSite(senderUrl, [imp]) !== undefined;
  if (catalog?.sites.length) return matchTabUrlToSiteId(senderUrl, catalog) === siteId;
  return host === siteId || host.startsWith(`${siteId}.`);
}

const RETRYABLE_OPS = new Set(["GetSiteStatus", "Window", "Supersede", "MarkSeen"]);

export interface BackgroundBridgeOptions {
  readonly transport: NativeTransport;
  readonly instanceId: string;
  readonly expectedExtensionId?: string | undefined;
  readonly catalog?: SiteCatalog | undefined;
  readonly api?: SafariExtensionApi | undefined;
  readonly runner?: NativeRequestRunner | undefined;
  readonly nowMs?: (() => number) | undefined;
  readonly onLateReply?: ((requestId: string) => void) | undefined;
  readonly onBroadcastToTab?:
    ((tabId: number, message: Readonly<Record<string, unknown>>) => Promise<void>) | undefined;
  readonly resolveSiteAccess?:
    | ((
        siteId: string,
        pageUrl: string | undefined,
      ) => Promise<"granted" | "notGranted" | "unknown">)
    | undefined;
}

export interface BridgeCallOptions {
  readonly timeoutMs?: number | undefined;
  readonly deadlineEpochMs?: number | undefined;
  readonly signal?: AbortSignal | undefined;
}

export interface NativeRequestRunner {
  isShutdown(): boolean;
  sendWithRetry(
    request: NativeRequestMessage,
    options?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>>;
  readonly shutdownForRestart: () => void;
}

function resolveEffectiveTimeout(
  options: BridgeCallOptions | undefined,
  nowMs: () => number,
): number | null {
  const base = options?.timeoutMs ?? DEFAULT_BRIDGE_TIMEOUT_MS;
  if (options?.deadlineEpochMs == null) return base > 0 ? base : null;
  const remaining = options.deadlineEpochMs - nowMs();
  return remaining > 0 ? Math.min(base, remaining) : null;
}

function failOutcome<T>(
  kind: "rejected" | "timed_out" | "cancelled" | "restarted",
  code: BridgeErrorCode,
  field: string | null,
  reqId: string | null,
  attempts: number,
  retryable = false,
): BridgeOutcome<T> {
  return failedOutcome(kind, createBridgeError(code, field, reqId, retryable), attempts);
}

const K_REJ = "rejected" as const;
const K_CAN = "cancelled" as const;
const OK_HEALTH: PluginHealth = { kind: "ok" };

/** Shared bounded-retry, timeout, cancellation, and restart runner for native requests (B4). */
export function createNativeRequestRunner(config: BackgroundBridgeOptions): NativeRequestRunner {
  const nowMs = config.nowMs ?? (() => Date.now());
  const ctrls = new Set<AbortController>();
  let shutdown = false;
  const isShutdown = () => shutdown;

  async function sendWithRetry(
    req: NativeRequestMessage,
    opts?: BridgeCallOptions,
  ): Promise<BridgeOutcome<NativeResponseMessage>> {
    const max = (RETRYABLE_OPS.has(req.type) ? BACKGROUND_MAX_IDEMPOTENT_RETRIES : 0) + 1;
    const id = req.requestId;
    const down = (n: number) =>
      failOutcome<NativeResponseMessage>("restarted", ERR_BG_RESTARTED, null, id, n, true);
    for (let i = 1; i <= max; i += 1) {
      if (isShutdown()) return down(i - 1);
      if (opts?.signal?.aborted) return failOutcome(K_CAN, K_CAN, null, id, i - 1);
      const t = resolveEffectiveTimeout(opts, nowMs);
      if (t === null) return failOutcome(K_REJ, ERR_DEADLINE, F_DEADLINE, id, i - 1);
      const ac = new AbortController();
      const onA = () => {
        ac.abort();
      };
      opts?.signal?.addEventListener("abort", onA, { once: true });
      ctrls.add(ac);
      let out: BridgeOutcome<NativeResponseMessage>;
      try {
        out = await config.transport.send(
          i === 1 ? req : { ...req, requestId: `${id.slice(0, 124)}-r${String(i - 1)}` },
          { timeoutMs: t, signal: ac.signal, onLateReply: config.onLateReply },
        );
      } finally {
        ctrls.delete(ac);
        opts?.signal?.removeEventListener("abort", onA);
      }
      if (isShutdown()) return down(i);
      if (out.kind === "ok") return { kind: "ok", value: out.value, attempts: i };
      if (out.kind !== K_REJ || !out.error.retryable || i >= max) {
        return failedOutcome(out.kind, out.error, i);
      }
    }
    return failOutcome(K_REJ, "retry_budget_exhausted", null, id, max);
  }

  return {
    isShutdown,
    sendWithRetry,
    shutdownForRestart: () => {
      shutdown = true;
      for (const c of ctrls) c.abort();
      ctrls.clear();
    },
  };
}

type SiteStatusReply = Extract<NativeResponseMessage, { readonly type: "GetSiteStatusResponse" }>;

export type BackgroundRefreshTrigger = "focus" | "tabActivated";

export interface ApplyStatusOptions {
  readonly excludeTabId?: number | undefined;
  readonly sourceTabId?: number | undefined;
  readonly tabGen?: number | undefined;
  readonly sourceUrl?: string | undefined;
}

export interface BackgroundBridgeAdapter {
  readonly instanceId: string;
  readonly runner: NativeRequestRunner;
  handleContentMessage(
    rawMessage: unknown,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<BridgeRejectionWire | Readonly<Record<string, unknown>>>;
  readonly applyAuthoritativeStatus: (
    response: SiteStatusReply,
    options?: ApplyStatusOptions,
  ) => Promise<number>;
  readonly refreshTrackedTabs: (
    trigger: BackgroundRefreshTrigger,
    details?: { readonly windowId?: number | undefined; readonly tabId?: number | undefined },
    options?: BridgeCallOptions,
  ) => Promise<number>;
  readonly clearTabHealth: (tabId: number) => void;
  readonly getTabPluginHealth: (
    tabId: number | undefined,
    siteId: string,
    pageUrl?: string,
  ) => PluginHealth;
  readonly hasTabPluginReport: (tabId: number | undefined, siteId: string) => boolean;
  readonly bumpTabGen: (tabId: number | undefined) => number | undefined;
  readonly getImportedSites: () => readonly ImportedSiteWireEntry[];
  readonly shutdownForRestart: () => void;
}

const MAX_TRACKED_ENTRIES = 64;
const SCHEMA_VERSION = formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION);

function setBounded<K, V>(map: Map<K, V>, key: K, value: V): void {
  map.delete(key);
  map.set(key, value);
  if (map.size > MAX_TRACKED_ENTRIES) {
    const oldest = map.keys().next().value;
    if (oldest !== undefined) map.delete(oldest);
  }
}

function statusSignature(status: SiteStatus, activeQuestions: number): string {
  return `${"reason" in status ? `${status.kind}.${status.reason}` : status.kind}:${String(activeQuestions)}`;
}

function resolveTransition(
  prevRev: EffectiveStateRevision | null,
  nextRev: EffectiveStateRevision,
  entry: SiteStatusEntry,
): SiteStateTransition {
  if (entry.status.kind !== "on" || entry.activeQuestions <= 0) return "stopAndReveal";
  // ponytail: Conservative reClassify on filterRevision changes until task 075 adds cached reEvaluateCached.
  return prevRev !== null &&
    EFFECTIVE_REVISION_KEYS.every((k) =>
      k === "decisionSettingsRevision" ? prevRev[k] !== nextRev[k] : prevRev[k] === nextRev[k],
    )
    ? "updateWaitSettings"
    : "reClassify";
}

const ERR_ORIGIN_MISMATCH: BridgeErrorCode = "origin_mismatch";
const ERR_BG_RESTARTED: BridgeErrorCode = "background_restarted";
const ERR_DEADLINE: BridgeErrorCode = "deadline_expired";
const KIND_GET_SITE_STATUS = "GetSiteStatusResponse";
const F_ORIGIN = "origin";
const F_DEADLINE = "deadline";
const F_TYPE = "type";

function rej(
  code: BridgeErrorCode,
  field: string | null = null,
  requestId: string | null = null,
  retryable = false,
): BridgeRejectionWire {
  return toBridgeRejectionWire(createBridgeError(code, field, requestId, retryable));
}

/** Create the background bridge adapter for content->background->native handshakes and refresh broadcasts. */
export function createBackgroundBridgeAdapter(
  config: BackgroundBridgeOptions,
): BackgroundBridgeAdapter {
  const {
    api,
    catalog,
    resolveSiteAccess: customAccess,
    expectedExtensionId,
    onBroadcastToTab,
    instanceId,
  } = config;
  const nowMs = config.nowMs ?? (() => Date.now());
  const requestRing = createBoundedRequestRing();
  const runner = config.runner ?? createNativeRequestRunner(config);
  interface TabState {
    siteId: string;
    url: string;
    bySite: Map<
      string,
      { sid: string; health?: PluginHealth | undefined; url?: string | undefined; seq: number }
    >;
  }
  const tabs = new Map<number, TabState>();
  const tabGen = new Map<number, number>();
  const hsGen = new Map<number, number>();
  const lastSiteSignature = new Map<string, string>();
  const importedSites = new Map<string, ImportedSiteWireEntry>();
  const inFlightStatus = new Map<string, Promise<BridgeOutcome<NativeResponseMessage>>>();
  let lastRevision: EffectiveStateRevision | null = null;
  let latestSyncResp: SiteStatusReply | null = null;
  let syncChain: Promise<void> = Promise.resolve();
  let seq = 0;
  let activationCounter = 0;

  function recordTab(
    tabId: number | undefined,
    siteId: string,
    sid: string,
    url: string,
    health?: PluginHealth,
    hSeq?: number,
  ): void {
    if (tabId == null) return;
    let t = tabs.get(tabId);
    if (!t) {
      t = { siteId, url, bySite: new Map() };
      setBounded(tabs, tabId, t);
    }
    const cur = t.bySite.get(siteId);
    if (health) {
      if (t.siteId === siteId && (!cur || (cur.sid === sid && (!hSeq || hSeq >= cur.seq)))) {
        t.url = url;
        t.bySite.set(siteId, { sid, health, url, seq: hSeq || cur?.seq || 0 });
      }
      return;
    }
    t.siteId = siteId;
    t.url = url;
    if (cur?.sid !== sid) t.bySite.set(siteId, { sid, seq: 0 });
  }

  const tabEntry = (tabId: number | undefined, siteId: string) =>
    tabId == null ? undefined : tabs.get(tabId)?.bySite.get(siteId);
  const getTabPluginHealth = (
    tabId: number | undefined,
    siteId: string,
    pageUrl?: string,
  ): PluginHealth => {
    const e = tabEntry(tabId, siteId);
    return e?.health && (!pageUrl || !e.url || e.url === pageUrl) ? e.health : OK_HEALTH;
  };
  const hasTabPluginReport = (tabId: number | undefined, siteId: string): boolean =>
    !!tabEntry(tabId, siteId)?.health;

  const clearTabHealth = (tabId: number): void => {
    tabs.delete(tabId);
    tabGen.delete(tabId);
    hsGen.delete(tabId);
  };
  const bumpGen = (map: Map<number, number>, tabId: number | undefined): number | undefined => {
    if (tabId == null) return;
    const g = ++seq;
    setBounded(map, tabId, g);
    return g;
  };
  const bumpTabGen = (tabId: number | undefined): number | undefined => bumpGen(tabGen, tabId);

  const msgHeader = (requestId: string, schemaVersion = SCHEMA_VERSION) => ({
    schemaVersion,
    requiredCapabilities: [] as const,
    requestId,
  });

  async function broadcastSiteState(
    entry: SiteStatusEntry,
    resp: SiteStatusReply,
    prevRev: EffectiveStateRevision | null,
    excludeTabId?: number,
    onlyTabId?: number,
  ): Promise<number> {
    const tr = resolveTransition(prevRev, resp.effectiveRevision, entry);
    const wire = encodeContractMessageObject({
      ...msgHeader(`req-bg-bcast-${String(++seq)}`, resp.schemaVersion),
      type: "SiteStateChanged",
      siteId: entry.siteId,
      status: entry.status,
      activeQuestions: entry.activeQuestions,
      effectiveRevision: resp.effectiveRevision,
      transition: tr,
      waitSettings: resp.waitSettings,
      reSubmitVisibleItems: tr.startsWith("re"),
    });
    const deliveries: Promise<unknown>[] = [];
    for (const [tabId, t] of tabs) {
      if (
        t.siteId !== entry.siteId ||
        tabId === excludeTabId ||
        (onlyTabId !== undefined && tabId !== onlyTabId)
      ) {
        continue;
      }
      const p = onBroadcastToTab
        ? onBroadcastToTab(tabId, wire)
        : api?.tabs?.sendMessage?.(tabId, wire);
      if (p) deliveries.push(p);
    }
    if (deliveries.length) await Promise.allSettled(deliveries);
    return deliveries.length;
  }

  function syncImportedScripts(response: SiteStatusReply): Promise<void> {
    const sc = api?.scripting;
    if (!sc?.registerContentScripts || !sc.unregisterContentScripts) return Promise.resolve();
    latestSyncResp = response;
    const run = async (): Promise<void> => {
      const stale = () => latestSyncResp !== response;
      if (stale()) return;
      const pfx = "unpolar-imp-";
      const perms = api?.permissions;
      const want = new Map<string, readonly string[]>();
      if (perms?.contains) {
        for (const d of response.importedSites) {
          const k = response.sites.find((s) => s.siteId === d.siteId)?.status.kind;
          if (!d.documentJson || (k !== "on" && k !== "degraded" && k !== "needsSafariAccess")) {
            continue;
          }
          const granted: string[] = [];
          for (const p of d.matches) {
            try {
              if (await perms.contains({ origins: [p] })) granted.push(p);
            } catch {
              // Skip ungranted pattern.
            }
            if (stale()) return;
          }
          if (granted.length) want.set(pfx + d.siteId, granted);
        }
      }
      if (stale()) return;
      try {
        const cur = new Map(
          ((await sc.getRegisteredContentScripts?.()) ?? []).map((s) => [
            s.id,
            s.matches?.join(","),
          ]),
        );
        if (stale()) return;
        const diff = (id: string, m: string | undefined) => m !== want.get(id)?.join(",");
        const del = [...cur]
          .filter(([id, m]) => id.startsWith(pfx) && diff(id, m))
          .map(([id]) => id);
        if (del.length) await sc.unregisterContentScripts?.({ ids: del });
        if (stale()) return;
        const add = [...want]
          .filter(([id]) => diff(id, cur.get(id)))
          .map(([id, m]) => ({
            id,
            matches: [...m],
            js: ["content-imported.js"],
            runAt: "document_idle" as const,
            persistAcrossSessions: true,
          }));
        if (add.length) await sc.registerContentScripts?.(add);
      } catch {
        // Fail-closed: Safari scripting errors leave content-imported unregistered.
      }
    };
    syncChain = syncChain.then(run, run);
    return syncChain;
  }

  async function applyAuthoritativeStatus(
    response: SiteStatusReply,
    options?: ApplyStatusOptions,
  ): Promise<number> {
    const rev = response.effectiveRevision;
    if (lastRevision !== null && isOlderRevision(rev, lastRevision)) return 0;
    const {
      excludeTabId: exTab,
      sourceTabId: srcTab,
      tabGen: srcGen,
      sourceUrl: srcUrl,
    } = options ?? {};
    const prevRev = lastRevision;
    const revChanged = prevRev !== null && !revisionsEqual(prevRev, rev);
    lastRevision = rev;
    latestSyncResp = response;
    importedSites.clear();
    for (const d of response.importedSites) importedSites.set(d.siteId, d);
    const isStale = () => latestSyncResp !== response;
    await syncToolbarBadge(api, computeToolbarBadgeText(response));
    if (isStale()) return 0;
    await syncImportedScripts(response);
    if (isStale()) return 0;
    let srcTabUrl = srcTab != null ? tabs.get(srcTab)?.url : undefined;
    let unverified = !srcUrl;
    if (srcTab != null && srcUrl && api?.tabs?.query) {
      try {
        srcTabUrl = (await api.tabs.query({})).find((x) => x.id === srcTab)?.url;
      } catch {
        srcTabUrl = undefined;
      }
      if (isStale()) return 0;
      unverified = !srcTabUrl;
    }

    let sent = 0;
    const activeIds = new Set(response.sites.map((e) => e.siteId));
    for (const [prevId] of lastSiteSignature) {
      if (!activeIds.has(prevId)) {
        lastSiteSignature.delete(prevId);
        sent += await broadcastSiteState(
          { siteId: prevId, status: { kind: "off" }, activeQuestions: 0, isNew: false },
          response,
          prevRev,
          exTab,
        );
      }
    }
    const sameUrl = !unverified && (!srcTabUrl || srcTabUrl === srcUrl);
    const sameOrigin =
      !unverified && (sameUrl || parseOriginFromUrl(srcTabUrl) === parseOriginFromUrl(srcUrl));
    for (const entry of response.sites) {
      const st = entry.status;
      const isDeg = st.kind === "degraded" && st.reason === "extractionBroken";
      if (isDeg || st.kind === "needsSafariAccess") {
        if (
          srcTab != null &&
          (srcGen == null || tabGen.get(srcTab) === srcGen) &&
          (isDeg ? sameUrl : sameOrigin) &&
          (!isDeg || getTabPluginHealth(srcTab, entry.siteId, srcTabUrl).kind === "degraded")
        ) {
          sent += await broadcastSiteState(entry, response, prevRev, exTab, srcTab);
        }
        continue;
      }
      const nextSig = statusSignature(st, entry.activeQuestions);
      const prevSig = lastSiteSignature.get(entry.siteId);
      setBounded(lastSiteSignature, entry.siteId, nextSig);
      if (revChanged || (prevSig !== undefined && prevSig !== nextSig)) {
        sent += await broadcastSiteState(entry, response, prevRev, exTab);
      }
    }
    return sent;
  }

  async function resolveSiteAccess(
    siteId: string,
    pageUrl?: string,
  ): Promise<"granted" | "notGranted" | "unknown"> {
    if (customAccess) return customAccess(siteId, pageUrl);
    const site = catalog?.sites.find((s) => s.siteId === siteId);
    if (site) return resolveSafariAccessForSite(site, api, pageUrl);
    const imp = importedSites.get(siteId);
    return imp ? resolveSafariAccessForPatterns(imp.matches, api, pageUrl) : "unknown";
  }

  async function queryCoalescedStatus(
    siteQueries: readonly {
      readonly siteId: string;
      readonly health: PluginHealth;
      readonly pageUrl?: string | undefined;
    }[],
    requestId: string,
    options?: BridgeCallOptions,
    fresh = false,
  ): Promise<BridgeOutcome<NativeResponseMessage>> {
    const sorted = [...siteQueries].sort((a, b) => a.siteId.localeCompare(b.siteId));
    const safariAccess = await Promise.all(
      sorted.map(async (q) => ({
        siteId: q.siteId,
        access: await resolveSiteAccess(q.siteId, q.pageUrl),
      })),
    );
    const key = fresh
      ? ""
      : sorted
          .map(
            (q, i) =>
              `${q.siteId}:${safariAccess[i]?.access ?? "unknown"}:${q.health.kind === "ok" ? "ok" : q.health.reason}`,
          )
          .join(",");
    const existing = key ? inFlightStatus.get(key) : undefined;
    if (existing) return existing;

    const pending = runner.sendWithRetry(
      {
        ...msgHeader(requestId),
        type: "GetSiteStatus",
        safariAccess,
        pluginHealth: sorted.map((q) => ({ siteId: q.siteId, health: q.health })),
      },
      options,
    );
    if (!key) return pending;
    inFlightStatus.set(key, pending);
    try {
      return await pending;
    } finally {
      if (inFlightStatus.get(key) === pending) inFlightStatus.delete(key);
    }
  }

  async function refreshTrackedTabs(
    trigger: BackgroundRefreshTrigger,
    details?: { readonly windowId?: number | undefined; readonly tabId?: number | undefined },
    options?: BridgeCallOptions,
  ): Promise<number> {
    if (
      runner.isShutdown() ||
      !tabs.size ||
      (trigger === "focus" && details?.windowId === (api?.windows?.WINDOW_ID_NONE ?? -1))
    ) {
      return 0;
    }
    const isAct = trigger === "tabActivated";
    const tid = details?.tabId;
    const tab = tid !== undefined ? tabs.get(tid) : undefined;
    const siteIds = isAct
      ? tab
        ? [tab.siteId]
        : []
      : [...new Set([...tabs.values()].map((t) => t.siteId))];
    if (!siteIds.length) return 0;

    const actGen = isAct ? bumpTabGen(tid) : undefined;
    const actUrl = isAct ? tab?.url : undefined;
    const outcome = await queryCoalescedStatus(
      siteIds.map((siteId) => ({
        siteId,
        health: isAct ? getTabPluginHealth(tid, siteId, actUrl) : OK_HEALTH,
        pageUrl: actUrl,
      })),
      `req-bg-${trigger}-${String(++seq)}`,
      options,
    );
    return outcome.kind === "ok" && outcome.value.type === KIND_GET_SITE_STATUS
      ? applyAuthoritativeStatus(
          outcome.value,
          isAct ? { sourceTabId: tid, tabGen: actGen, sourceUrl: actUrl } : undefined,
        )
      : 0;
  }

  async function hydrateImported(options?: BridgeCallOptions): Promise<void> {
    if (importedSites.size) return;
    const st = await queryCoalescedStatus([], `req-bg-imp-${String(++seq)}`, options);
    if (st.kind === "ok" && st.value.type === KIND_GET_SITE_STATUS) {
      await applyAuthoritativeStatus(st.value);
    }
  }

  async function handleContentMessage(
    rawMessage: unknown,
    sender: ExtensionMessageSender | undefined,
    options?: BridgeCallOptions,
  ): Promise<BridgeRejectionWire | Readonly<Record<string, unknown>>> {
    if (runner.isShutdown()) return rej(ERR_BG_RESTARTED, null, null, true);
    const sRes = extractTrustedSenderOrigin(sender, expectedExtensionId);
    if (!sRes.ok) return toBridgeRejectionWire(sRes.error);

    const sUrl = sender?.url ?? sender?.tab?.url ?? sRes.origin;
    if ((rawMessage as { readonly type?: unknown } | null)?.type === "GetImportedSiteDocument") {
      await hydrateImported(options);
      const d = findMatchingImportedSite(sUrl, importedSites.values());
      return d?.documentJson != null ? { ok: true, ...d } : { ok: false };
    }

    const dec = decodeInboundExtensionMessageObject(rawMessage);
    if (!dec.ok) return toBridgeRejectionWire(mapContractDecodeError(dec.error));
    const m = dec.value;
    const { requestId: rid, type: mt } = m;
    const f = (code: BridgeErrorCode, field: string | null = null) => rej(code, field, rid);
    if (
      (mt === "GetPageState" || mt === "RevealItem" || mt === "GetRevealedItems") &&
      m.origin !== sRes.origin
    ) {
      return f(ERR_ORIGIN_MISMATCH, F_ORIGIN);
    }
    if (options?.deadlineEpochMs != null && nowMs() >= options.deadlineEpochMs) {
      return f(ERR_DEADLINE, F_DEADLINE);
    }
    if (!requestRing.recordIfNew(rid)) return f("duplicate_request", "requestId");
    if (mt !== "ReportPluginHealth" && mt !== "GetPageState") {
      return f("unsupported_operation", F_TYPE);
    }
    const { siteId, pageSessionId } = m;
    if (siteId.startsWith("imported-")) await hydrateImported(options);
    if (!siteIdMatchesTrustedHost(siteId, sRes.host, sUrl, catalog, importedSites)) {
      return f(ERR_ORIGIN_MISMATCH, "siteId");
    }
    const tabId = sender?.tab?.id;
    if (mt === "ReportPluginHealth") {
      recordTab(
        tabId,
        siteId,
        pageSessionId,
        sUrl,
        m.health,
        +rid.slice(rid.lastIndexOf("-") + 1) || 0,
      );
      return { ok: true, requestId: rid };
    }
    const reqHsGen = bumpGen(hsGen, tabId);
    bumpTabGen(tabId);
    const existingHealth =
      tabEntry(tabId, siteId)?.sid === pageSessionId
        ? getTabPluginHealth(tabId, siteId, sUrl)
        : OK_HEALTH;

    const out = await queryCoalescedStatus(
      [{ siteId, health: existingHealth, pageUrl: sUrl }],
      rid,
      options,
      true,
    );
    if (out.kind !== "ok") return toBridgeRejectionWire(out.error);
    if (out.value.type !== KIND_GET_SITE_STATUS) return f("malformed_payload", F_TYPE);

    const { sites, effectiveRevision, waitSettings, schemaVersion } = out.value;
    if (lastRevision !== null && isOlderRevision(effectiveRevision, lastRevision)) {
      return f("late_reply");
    }
    const entry = sites.find((s) => s.siteId === siteId);
    if (entry && (tabId === undefined || hsGen.get(tabId) === reqHsGen)) {
      recordTab(tabId, siteId, pageSessionId, sUrl);
    }
    void applyAuthoritativeStatus(out.value, entry ? { excludeTabId: tabId } : undefined);
    if (!entry) {
      return {
        kind: "inert",
        reason: "siteNotActive",
        requestId: rid,
        siteId,
        pageSessionId,
        effectiveRevision,
      };
    }

    return encodeContractMessageObject({
      ...msgHeader(rid, schemaVersion),
      type: "PageStateResponse",
      siteId,
      pageSessionId,
      status: entry.status,
      activeQuestions: entry.activeQuestions,
      effectiveRevision,
      waitSettings,
      activationToken:
        entry.status.kind === "on" && entry.activeQuestions > 0
          ? { instanceId, counter: ++activationCounter }
          : null,
    });
  }

  return {
    instanceId,
    runner,
    handleContentMessage,
    applyAuthoritativeStatus,
    refreshTrackedTabs,
    clearTabHealth,
    getTabPluginHealth,
    hasTabPluginReport,
    bumpTabGen,
    getImportedSites: () => [...importedSites.values()],
    shutdownForRestart: runner.shutdownForRestart,
  };
}
