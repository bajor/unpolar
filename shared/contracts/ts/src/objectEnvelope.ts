/**
 * Minimal plain-object <-> PureJsonValue envelope adapter (Task 021, CON-01, PERF-04).
 */

import {
  MAX_SUPPORTED_CONTRACT_MINOR,
  SUPPORTED_CONTRACT_MAJOR,
  type ContractCapability,
  type ContractResult,
  contractErr,
  contractOk,
} from "./contractCore.js";
import type { ContractMessage } from "./messages.js";
import { hasUnpairedSurrogate, utf8ByteLength } from "./primitives.js";
import type { PureJsonValue } from "./pureJson.js";
import { parseContractSchemaVersion } from "./schemaVersion.js";
import {
  type JsonObject,
  decodeCapabilities,
  rejectForbiddenKeys,
  requireExactKeys,
  requireObject,
  requireString,
} from "./codecHelpers.js";

const MAX_DEPTH = 16;
const MAX_NODES = 4096;

interface NodeCounter {
  readonly n: number;
  readonly b: number;
}

type Step = ContractResult<{ readonly v: PureJsonValue; readonly c: NodeCounter }>;

function foldValues<A, B>(
  items: readonly A[],
  c0: NodeCounter,
  fn: (item: A, c: NodeCounter) => ContractResult<{ readonly v: B; readonly c: NodeCounter }>,
): ContractResult<{ readonly xs: readonly B[]; readonly c: NodeCounter }> {
  return items.reduce<ContractResult<{ readonly xs: readonly B[]; readonly c: NodeCounter }>>(
    (acc, el) => {
      if (!acc.ok) return acc;
      const step = fn(el, acc.value.c);
      return step.ok ? contractOk({ xs: [...acc.value.xs, step.value.v], c: step.value.c }) : step;
    },
    contractOk({ xs: [], c: c0 }),
  );
}

function convert(val: unknown, depth: number, c: NodeCounter): Step {
  const n = c.n + 1;
  if (depth > MAX_DEPTH || n > MAX_NODES) return contractErr("malformed_json", "root", "bound");
  if (val === null) return contractOk({ v: { kind: "null" }, c: { n, b: c.b + 4 } });
  const t = typeof val;
  if (t === "boolean") {
    return contractOk({ v: { kind: "bool", value: val as boolean }, c: { n, b: c.b + 5 } });
  }
  if (t === "string") {
    const s = val as string;
    return hasUnpairedSurrogate(s)
      ? contractErr("invalid_utf8", "root", "surrogate")
      : contractOk({ v: { kind: "string", value: s }, c: { n, b: c.b + utf8ByteLength(s) + 2 } });
  }
  if (t === "number") {
    const num = val as number;
    if (!Number.isFinite(num)) return contractErr("invalid_number", "root", "num");
    const norm = num === 0 ? 0 : num;
    return contractOk({
      v: { kind: Number.isSafeInteger(norm) ? "int" : "double", value: norm },
      c: { n, b: c.b + String(norm).length },
    });
  }
  if (Array.isArray(val)) {
    const res = foldValues(val, { n, b: c.b + 2 }, (el, nc) => {
      const it = convert(el, depth + 1, nc);
      return it.ok
        ? contractOk({ v: it.value.v, c: { n: it.value.c.n, b: it.value.c.b + 1 } })
        : it;
    });
    return res.ok ? contractOk({ v: { kind: "array", value: res.value.xs }, c: res.value.c }) : res;
  }
  if (t !== "object") return contractErr("invalid_type", "root", "type");
  const proto: unknown = Object.getPrototypeOf(val);
  if (proto !== Object.prototype && proto !== null)
    return contractErr("invalid_type", "root", "proto");
  const res = foldValues(
    Object.entries(val as Readonly<Record<string, unknown>>),
    { n, b: c.b + 2 },
    ([k, el], nc) => {
      if (hasUnpairedSurrogate(k)) return contractErr("invalid_utf8", "root", "surrogate");
      const it = convert(el, depth + 1, nc);
      return it.ok
        ? contractOk({
            v: [k, it.value.v] as const,
            c: { n: it.value.c.n, b: it.value.c.b + utf8ByteLength(k) + 4 },
          })
        : it;
    },
  );
  return res.ok
    ? contractOk({ v: { kind: "object", value: Object.fromEntries(res.value.xs) }, c: res.value.c })
    : res;
}

export interface ParsedEnvelopeHeader {
  readonly msgType: string;
  readonly obj: JsonObject;
  readonly schemaVersion: string;
  readonly requiredCapabilities: readonly ContractCapability[];
  readonly estimatedBytes: number;
}

export function parseObjectEnvelopeWithRegistry(
  raw: unknown,
  registry: Readonly<Record<string, readonly string[]>>,
): ContractResult<ParsedEnvelopeHeader> {
  const converted = convert(raw, 0, { n: 0, b: 0 });
  if (!converted.ok) return converted;
  const rootRes = requireObject(converted.value.v, "root");
  if (!rootRes.ok) return rootRes;
  const guard = rejectForbiddenKeys(rootRes.value, true);
  if (!guard.ok) return guard;
  const verStr = requireString(rootRes.value, "schemaVersion");
  if (!verStr.ok) return verStr;
  const ver = parseContractSchemaVersion(verStr.value);
  if (
    !ver.ok ||
    ver.value.major !== SUPPORTED_CONTRACT_MAJOR ||
    ver.value.minor > MAX_SUPPORTED_CONTRACT_MINOR
  ) {
    return contractErr("unsupported_version", "schemaVersion", "schemaVersion");
  }
  const caps = decodeCapabilities(rootRes.value);
  if (!caps.ok) return caps;
  const typeRes = requireString(rootRes.value, "type");
  if (!typeRes.ok) return typeRes;
  const allowed = Object.prototype.hasOwnProperty.call(registry, typeRes.value)
    ? registry[typeRes.value]
    : undefined;
  if (allowed === undefined) return contractErr("invalid_enum", "type", typeRes.value);
  const exact = requireExactKeys(rootRes.value, allowed);
  if (!exact.ok) return exact;
  return contractOk({
    msgType: typeRes.value,
    obj: rootRes.value,
    schemaVersion: verStr.value,
    requiredCapabilities: caps.value,
    estimatedBytes: converted.value.c.b,
  });
}

function toWireObjectValue(value: unknown): unknown {
  if (value === null || typeof value !== "object") return value === 0 ? 0 : value;
  if (Array.isArray(value)) return value.map(toWireObjectValue);
  return Object.fromEntries(
    Object.entries(value as Readonly<Record<string, unknown>>)
      .filter(([k, v]) => v !== undefined && !(k === "prefetchedEnteredViewportDelta" && v === 0))
      .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
      .map(([k, v]) => [k === "windowSnapshot" ? "window" : k, toWireObjectValue(v)] as const),
  );
}

/** Encode a validated `ContractMessage` into a plain Safari-IPC wire object (`CON-01`). */
export function encodeContractMessageObject(
  message: ContractMessage,
): Readonly<Record<string, unknown>> {
  return toWireObjectValue(message) as Readonly<Record<string, unknown>>;
}
