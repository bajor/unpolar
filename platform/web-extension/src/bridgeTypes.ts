/**
 * Privacy-safe native bridge error, outcome, and bounded deduplication types (Task 021, B2-B5, A1).
 */

import type { ContractDecodeError } from "@unpolar/shared-contracts";

export const BRIDGE_ERROR_CODES = [
  "malformed_payload",
  "unsupported_operation",
  "forbidden_envelope",
  "origin_mismatch",
  "origin_unavailable",
  "untrusted_sender",
  "bound_exceeded",
  "deadline_expired",
  "duplicate_request",
  "timeout",
  "cancelled",
  "late_reply",
  "background_restarted",
  "correlation_mismatch",
  "transport_unavailable",
  "retry_budget_exhausted",
  "internal_failure",
] as const;

export type BridgeErrorCode = (typeof BRIDGE_ERROR_CODES)[number];

/** Privacy-safe bridge error carrying zero user or synthetic message text (B5). */
export interface BridgeError {
  readonly code: BridgeErrorCode;
  readonly field: string | null;
  readonly requestId: string | null;
  readonly retryable: boolean;
}

/** Structured privacy-safe rejection payload transmitted across JS<->JS and JS<->Native boundaries. */
export type BridgeRejectionWire = BridgeError & { readonly bridgeOutcome: "rejected" };

export type FailedBridgeKind = "rejected" | "timed_out" | "cancelled" | "restarted";

/** Explicit outcome union guaranteeing timeouts/cancellations/restarts never fabricate `saved` (B4). */
export type BridgeOutcome<T> =
  | { readonly kind: "ok"; readonly value: T; readonly attempts: number }
  | {
      readonly kind: FailedBridgeKind;
      readonly error: BridgeError;
      readonly attempts: number;
      readonly saved: false;
    };

export function createBridgeError(
  code: BridgeErrorCode,
  field: string | null = null,
  requestId: string | null = null,
  retryable = false,
): BridgeError {
  return { code, field, requestId, retryable };
}

export function failedOutcome<T>(
  kind: FailedBridgeKind,
  error: BridgeError,
  attempts: number,
): BridgeOutcome<T> {
  return { kind, error, attempts, saved: false };
}

/** Format a bridge error without ever incorporating message payload text (B5). */
export function formatBridgeError(error: BridgeError): string {
  return `bridge_error(code=${error.code},field=${error.field ?? "none"},retryable=${String(error.retryable)})`;
}

export function toBridgeRejectionWire(error: BridgeError): BridgeRejectionWire {
  return { bridgeOutcome: "rejected", ...error };
}

/** Parse a privacy-safe wire rejection dictionary if present; returns null otherwise. */
export function parseBridgeRejectionWire(raw: unknown): BridgeError | null {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return null;
  const rec = raw as Readonly<Record<string, unknown>>;
  if (rec["bridgeOutcome"] !== "rejected") return null;
  const rawCode = rec["code"];
  const code: BridgeErrorCode =
    typeof rawCode === "string" && (BRIDGE_ERROR_CODES as readonly string[]).includes(rawCode)
      ? (rawCode as BridgeErrorCode)
      : "malformed_payload";
  const field = typeof rec["field"] === "string" && rec["field"].length <= 64 ? rec["field"] : null;
  const reqId =
    typeof rec["requestId"] === "string" && /^[A-Za-z0-9._:-]{1,128}$/.test(rec["requestId"])
      ? rec["requestId"]
      : null;
  return createBridgeError(code, field, reqId, rec["retryable"] === true);
}

const ROOT_ONLY_ERRORS = new Set([
  "unknown_field",
  "invalid_utf8",
  "generic_envelope_forbidden",
  "forbidden_r2_field",
]);

/** Map a `ContractDecodeError` to a privacy-safe `BridgeError` without echoing `detail` or input keys (B5). */
export function mapContractDecodeError(
  error: ContractDecodeError,
  requestId: string | null = null,
): BridgeError {
  const code: BridgeErrorCode =
    error.code === "generic_envelope_forbidden"
      ? "forbidden_envelope"
      : error.code === "invalid_enum" && error.field === "type"
        ? "unsupported_operation"
        : error.code.endsWith("_bound_exceeded")
          ? "bound_exceeded"
          : "malformed_payload";
  const safeField = ROOT_ONLY_ERRORS.has(error.code) ? "root" : error.field;
  return createBridgeError(code, safeField, requestId, false);
}

/** Fixed-capacity FIFO request-ID deduplication ring (B3, PERF-05). */
export interface BoundedRequestRing {
  recordIfNew(requestId: string): boolean;
}

export function createBoundedRequestRing(capacity = 64): BoundedRequestRing {
  const ordered: string[] = [];
  return {
    recordIfNew(requestId: string): boolean {
      if (ordered.includes(requestId)) return false;
      if (ordered.length >= capacity) ordered.shift();
      ordered.push(requestId);
      return true;
    },
  };
}
