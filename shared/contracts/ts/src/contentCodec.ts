/**
 * Lightweight tree-shakable content-script inbound plain-object decoders for `PageStateResponse`
 * and `SiteStateChanged` (Tasks 021 & 042, CON-01, PERF-04).
 */

import { type ContractResult, contractErr, contractOk } from "./contractCore.js";
import type { ExtensionMessage } from "./messages.js";
import {
  DEFAULT_WAIT_LIMITS,
  SITE_STATE_TRANSITIONS,
  type WaitLimits,
  validateIdentifier,
} from "./primitives.js";
import {
  decPlainRevision,
  decPlainStatus,
  decPlainToken,
  decPlainWait,
  parsePlainEnvelope,
  reqPlainBool,
  reqPlainEnum,
  reqPlainId,
  reqPlainIntRange,
  reqPlainNullable,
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
  ...DEFAULT_WAIT_LIMITS,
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

const ENVELOPE = [
  F_ACTIVE_Q,
  F_EFF_REV,
  "requestId",
  "requiredCapabilities",
  "schemaVersion",
  F_SITE,
  F_STATUS,
  "type",
  F_WAIT,
] as const;

function decodeContentObj<T extends PageStateResponseMessage | SiteStateChangedMessage>(
  raw: unknown,
  isPage: boolean,
  limits: ContentCodecLimits,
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
        typeof v === "string"
          ? validateIdentifier(v, F_SITE, 64, true)
          : contractErr("invalid_type", F_SITE, F_SITE),
      );
  if (!siteId.ok) return siteId;
  const pageSessionId = isPage ? reqPlainId(obj, F_SESS) : null;
  if (pageSessionId !== null && !pageSessionId.ok) return pageSessionId;
  const status = decPlainStatus(obj[F_STATUS], F_STATUS);
  if (!status.ok) return status;
  const aq = reqPlainIntRange(obj, F_ACTIVE_Q, 0, limits.questionsMaxMacOS);
  if (!aq.ok) return aq;
  const rev = decPlainRevision(obj[F_EFF_REV], F_EFF_REV);
  if (!rev.ok) return rev;
  const tr = isPage ? null : reqPlainEnum(obj, F_TR, SITE_STATE_TRANSITIONS);
  if (tr !== null && !tr.ok) return tr;
  const wait = decPlainWait(obj[F_WAIT], F_WAIT, limits);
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
    ? contractErr("invariant_violation", F_RESUB, F_RESUB)
    : contractOk({ ...base, transition: trVal, reSubmitVisibleItems: rs.value } as T);
}

/** Strictly decode a plain JS object into a `PageStateResponse` (`CON-01`, `PERF-04`). */
export const decodePageStateResponseObject = (
  raw: unknown,
  limits: ContentCodecLimits = DEFAULT_CONTENT_LIMITS,
): ContractResult<PageStateResponseMessage> => decodeContentObj(raw, true, limits);

/** Strictly decode a plain JS object into a `SiteStateChanged` (`CON-01`, `PERF-04`). */
export const decodeSiteStateChangedObject = (
  raw: unknown,
  limits: ContentCodecLimits = DEFAULT_CONTENT_LIMITS,
): ContractResult<SiteStateChangedMessage> => decodeContentObj(raw, false, limits);
