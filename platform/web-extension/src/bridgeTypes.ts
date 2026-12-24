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
export interface BridgeRejectionWire {
  readonly bridgeOutcome: "rejected";
  readonly code: BridgeErrorCode;
  readonly field: string | null;
  readonly requestId: string | null;
  readonly retryable: boolean;
}

/** Explicit outcome union guaranteeing timeouts/cancellations/restarts never fabricate `saved` (B4). */
export type BridgeOutcome<T> =
  | { readonly kind: "ok"; readonly value: T; readonly attempts: number }
  | {
      readonly kind: "rejected";
      readonly error: BridgeError;
      readonly attempts: number;
      readonly saved: false;
    }
  | {
      readonly kind: "timed_out";
      readonly error: BridgeError;
      readonly attempts: number;
      readonly saved: false;
    }
  | {
      readonly kind: "cancelled";
      readonly error: BridgeError;
      readonly attempts: number;
      readonly saved: false;
    }
  | {
      readonly kind: "restarted";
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
  return Object.freeze({ code, field, requestId, retryable });
}

/** Format a bridge error without ever incorporating message payload text (B5). */
export function formatBridgeError(error: BridgeError): string {
  const field = error.field ?? "none";
  return `bridge_error(code=${error.code},field=${field},retryable=${String(error.retryable)})`;
}

export function toBridgeRejectionWire(error: BridgeError): BridgeRejectionWire {
  return Object.freeze({
    bridgeOutcome: "rejected",
    code: error.code,
    field: error.field,
    requestId: error.requestId,
    retryable: error.retryable,
  });
}

function isBridgeErrorCode(value: unknown): value is BridgeErrorCode {
  return typeof value === "string" && (BRIDGE_ERROR_CODES as readonly string[]).includes(value);
}

/** Parse a privacy-safe wire rejection dictionary if present; returns null otherwise. */
export function parseBridgeRejectionWire(raw: unknown): BridgeError | null {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) return null;
  const rec = raw as Readonly<Record<string, unknown>>;
  if (rec["bridgeOutcome"] !== "rejected") return null;
  const code = isBridgeErrorCode(rec["code"]) ? rec["code"] : "malformed_payload";
  const field = typeof rec["field"] === "string" && rec["field"].length <= 64 ? rec["field"] : null;
  const requestId =
    typeof rec["requestId"] === "string" && /^[A-Za-z0-9._:-]{1,128}$/.test(rec["requestId"])
      ? rec["requestId"]
      : null;
  const retryable = rec["retryable"] === true;
  return createBridgeError(code, field, requestId, retryable);
}

/** Map a `ContractDecodeError` to a privacy-safe `BridgeError` without echoing `detail` (B5). */
export function mapContractDecodeError(
  error: ContractDecodeError,
  requestId: string | null = null,
): BridgeError {
  let code: BridgeErrorCode = "malformed_payload";
  if (error.code === "generic_envelope_forbidden") {
    code = "forbidden_envelope";
  } else if (error.code === "invalid_enum" && error.field === "type") {
    code = "unsupported_operation";
  } else if (
    error.code === "utf8_byte_bound_exceeded" ||
    error.code === "char_bound_exceeded" ||
    error.code === "collection_bound_exceeded"
  ) {
    code = "bound_exceeded";
  }
  return createBridgeError(code, error.field, requestId, false);
}

/** Fixed-capacity FIFO request-ID deduplication ring (B3, PERF-05). */
export interface BoundedRequestRing {
  readonly capacity: number;
  recordIfNew(requestId: string): boolean;
  size(): number;
}

export function createBoundedRequestRing(capacity = 64): BoundedRequestRing {
  const cap = Number.isSafeInteger(capacity) && capacity >= 1 ? capacity : 64;
  const ordered: string[] = [];
  return {
    capacity: cap,
    recordIfNew(requestId: string): boolean {
      if (ordered.includes(requestId)) {
        return false;
      }
      if (ordered.length >= cap) {
        ordered.shift();
      }
      ordered.push(requestId);
      return true;
    },
    size(): number {
      return ordered.length;
    },
  };
}
