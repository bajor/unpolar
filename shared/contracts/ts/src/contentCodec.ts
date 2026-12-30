/**
 * Lightweight tree-shakable content-script inbound plain-object decoders for `PageStateResponse`
 * and `SiteStateChanged` (Tasks 021 & 042, CON-01, PERF-04).
 */

import { type ContractResult, contractOk } from "./contractCore.js";
import type { ExtensionMessage } from "./messages.js";
import {
  SITE_STATE_TRANSITIONS,
  type DecisionWaitSettingsDTO,
  type EffectiveStateRevision,
  type WaitLimits,
  validateSiteId,
} from "./primitives.js";
import {
  ENVELOPE_KEYS,
  E_INV,
  E_TYPE,
  ce,
  decPlainRevision,
  decPlainStatus,
  decPlainToken,
  decPlainWait,
  decPlainWaitDefault,
  parsePlainEnvelope,
  reqPlainBool,
  reqPlainEnum,
  reqPlainId,
  reqPlainIntRange,
  reqPlainNullable,
  reqPlainObjKeys,
  reqPlainSlug,
} from "./plainObjectHelpers.js";

export type PageStateResponseMessage = Extract<
  ExtensionMessage,
  { readonly type: "PageStateResponse" }
>;

export type SiteStateChangedMessage = Extract<
  ExtensionMessage,
  { readonly type: "SiteStateChanged" }
>;

export type ContentCodecLimits = WaitLimits & { readonly questionsMaxMacOS: number };

export const DEFAULT_CONTENT_LIMITS: ContentCodecLimits = {
  timeoutMsMin: 1000,
  timeoutMsMax: 60000,
  timeoutMsStep: 1000,
  windowMaxBelowItems: 20,
  lookaheadItemsMax: 10,
  windowMaxVisibleItems: 16,
  classificationCapPerMinuteMin: 10,
  classificationCapPerMinuteMax: 120,
  classificationCapPerMinuteStep: 5,
  cacheEntriesMin: 0,
  cacheEntriesMax: 10000,
  cacheEntriesStep: 100,
  questionsMaxMacOS: 9,
};

const F_ACTIVE_Q = "activeQuestions";
const F_EFF_REV = "effectiveRevision";
const F_SITE = "siteId";
const F_STATUS = "status";
const F_WAIT = "waitSettings";
const F_TOK = "activationToken";
const F_SESS = "pageSessionId";
const F_RESUB = "reSubmitVisibleItems";
const F_TR = "transition";

const ENVELOPE = [...ENVELOPE_KEYS, F_ACTIVE_Q, F_EFF_REV, F_SITE, F_STATUS, F_WAIT] as const;

function decodeContentObj<T extends PageStateResponseMessage | SiteStateChangedMessage>(
  raw: unknown,
  isPage: boolean,
  maxQ: number,
  decWait: (v: unknown) => ContractResult<DecisionWaitSettingsDTO>,
): ContractResult<T> {
  const expectedType = isPage ? "PageStateResponse" : "SiteStateChanged";
  const allowed = isPage ? [...ENVELOPE, F_TOK, F_SESS] : [...ENVELOPE, F_RESUB, F_TR];
  const env = parsePlainEnvelope(raw, { [expectedType]: allowed });
  if (!env.ok) return env;
  const { obj, schemaVersion, requiredCapabilities, requestId } = env.value;
  // Match codecExtensionMessages.ts field validation order for CON-01 parity.
  const siteId = isPage
    ? reqPlainSlug(obj, F_SITE)
    : reqPlainNullable(obj, F_SITE, (v) =>
        typeof v === "string" ? validateSiteId(v, F_SITE) : ce(E_TYPE, F_SITE),
      );
  if (!siteId.ok) return siteId;
  const pageSessionId = isPage ? reqPlainId(obj, F_SESS) : null;
  if (pageSessionId !== null && !pageSessionId.ok) return pageSessionId;
  const status = decPlainStatus(obj[F_STATUS], F_STATUS);
  if (!status.ok) return status;
  const aq = reqPlainIntRange(obj, F_ACTIVE_Q, 0, maxQ);
  if (!aq.ok) return aq;
  const rev = decPlainRevision(obj[F_EFF_REV], F_EFF_REV);
  if (!rev.ok) return rev;
  const tr = isPage ? null : reqPlainEnum(obj, F_TR, SITE_STATE_TRANSITIONS);
  if (tr !== null && !tr.ok) return tr;
  const wait = decWait(obj[F_WAIT]);
  if (!wait.ok) return wait;
  const base = {
    schemaVersion,
    requiredCapabilities,
    requestId,
    type: expectedType,
    siteId: siteId.value,
    status: status.value,
    activeQuestions: aq.value,
    effectiveRevision: rev.value,
    waitSettings: wait.value,
  };
  if (isPage) {
    const tok = reqPlainNullable(obj, F_TOK, (v) => decPlainToken(v, F_TOK));
    return tok.ok
      ? contractOk({
          ...base,
          pageSessionId: pageSessionId !== null ? pageSessionId.value : "",
          activationToken: tok.value,
        } as T)
      : tok;
  }
  const rs = reqPlainBool(obj, F_RESUB);
  if (!rs.ok) return rs;
  const trVal = tr !== null ? tr.value : "stopAndReveal";
  const expectRs = trVal === "reEvaluateCached" || trVal === "reClassify";
  return rs.value !== expectRs
    ? ce(E_INV, F_RESUB)
    : contractOk({ ...base, transition: trVal, reSubmitVisibleItems: rs.value } as T);
}

/** Strictly decode a plain JS object into a `PageStateResponse` using default R1 limits (`PERF-04`). */
export const decodeDefaultPageStateResponseObject = (
  raw: unknown,
): ContractResult<PageStateResponseMessage> =>
  decodeContentObj(raw, true, 9, (v) => decPlainWaitDefault(v, F_WAIT));

/** Strictly decode a plain JS object into a `SiteStateChanged` using default R1 limits (`PERF-04`). */
export const decodeDefaultSiteStateChangedObject = (
  raw: unknown,
): ContractResult<SiteStateChangedMessage> =>
  decodeContentObj(raw, false, 9, (v) => decPlainWaitDefault(v, F_WAIT));

/** Explicit JS<->JS inert reply when a static bundled site is removed or suppressed (ADR-0098, 082a). */
export interface PageStateInertReply {
  readonly kind: "inert";
  readonly reason: "siteNotActive";
  readonly effectiveRevision: EffectiveStateRevision;
  readonly requestId: string;
  readonly siteId: string;
  readonly pageSessionId: string;
}

/** Decode an explicit `{ kind: "inert", reason: "siteNotActive", effectiveRevision }` reply or return null. */
export function decodePageStateInertObject(raw: unknown): PageStateInertReply | null {
  const o = reqPlainObjKeys(raw, "root", [
    F_EFF_REV,
    "kind",
    F_SESS,
    "reason",
    "requestId",
    F_SITE,
  ]);
  if (!o.ok || o.value["kind"] !== "inert" || o.value["reason"] !== "siteNotActive") return null;
  const v = o.value;
  const rev = decPlainRevision(v[F_EFF_REV], F_EFF_REV);
  const reqId = reqPlainId(v, "requestId");
  const siteId = reqPlainSlug(v, F_SITE);
  const sess = reqPlainId(v, F_SESS);
  return rev.ok && reqId.ok && siteId.ok && sess.ok
    ? {
        kind: "inert",
        reason: "siteNotActive",
        effectiveRevision: rev.value,
        requestId: reqId.value,
        siteId: siteId.value,
        pageSessionId: sess.value,
      }
    : null;
}

/** Strictly decode a plain JS object into a `PageStateResponse` (`CON-01`, `PERF-04`). */
export const decodePageStateResponseObject = (
  raw: unknown,
  limits?: ContentCodecLimits,
): ContractResult<PageStateResponseMessage> =>
  decodeContentObj(raw, true, limits?.questionsMaxMacOS ?? 9, (v) =>
    decPlainWait(v, F_WAIT, limits),
  );

/** Strictly decode a plain JS object into a `SiteStateChanged` (`CON-01`, `PERF-04`). */
export const decodeSiteStateChangedObject = (
  raw: unknown,
  limits?: ContentCodecLimits,
): ContractResult<SiteStateChangedMessage> =>
  decodeContentObj(raw, false, limits?.questionsMaxMacOS ?? 9, (v) =>
    decPlainWait(v, F_WAIT, limits),
  );
