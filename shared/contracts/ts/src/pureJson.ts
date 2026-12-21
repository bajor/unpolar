/**
 * Pure functional strict UTF-8 validator, RFC 8259 JSON parser, and canonical serializer (PURE-01, CON-01).
 */

import { type ContractResult, contractErr, contractOk } from "./errorsAndLimits.js";

export type PureJsonValue =
  | { readonly kind: "null" }
  | { readonly kind: "bool"; readonly value: boolean }
  | { readonly kind: "int"; readonly value: number }
  | { readonly kind: "double"; readonly value: number }
  | { readonly kind: "string"; readonly value: string }
  | { readonly kind: "array"; readonly value: readonly PureJsonValue[] }
  | { readonly kind: "object"; readonly value: Readonly<Record<string, PureJsonValue>> };

interface Utf8DfaState {
  readonly ok: boolean;
  readonly error: string;
  readonly remaining: number;
  readonly codepoint: number;
  readonly minNext: number;
  readonly maxNext: number;
  readonly chunks: readonly string[];
}

const INITIAL_UTF8_STATE: Utf8DfaState = Object.freeze({
  ok: true,
  error: "",
  remaining: 0,
  codepoint: 0,
  minNext: 0x80,
  maxNext: 0xbf,
  chunks: Object.freeze([]),
});

function utf8Fail(error: string): Utf8DfaState {
  return Object.freeze({ ...INITIAL_UTF8_STATE, ok: false, error });
}

function stepUtf8Byte(state: Utf8DfaState, byte: number): Utf8DfaState {
  if (!state.ok) return state;
  if (state.remaining === 0) {
    if (byte < 0x80) {
      return { ...state, chunks: [...state.chunks, String.fromCharCode(byte)] };
    }
    if (byte >= 0xc2 && byte <= 0xdf) {
      return { ...state, remaining: 1, codepoint: byte & 0x1f, minNext: 0x80, maxNext: 0xbf };
    }
    if (byte === 0xe0) {
      return { ...state, remaining: 2, codepoint: 0, minNext: 0xa0, maxNext: 0xbf };
    }
    if ((byte >= 0xe1 && byte <= 0xec) || byte === 0xee || byte === 0xef) {
      return { ...state, remaining: 2, codepoint: byte & 0x0f, minNext: 0x80, maxNext: 0xbf };
    }
    if (byte === 0xed) {
      return { ...state, remaining: 2, codepoint: byte & 0x0f, minNext: 0x80, maxNext: 0x9f };
    }
    if (byte === 0xf0) {
      return { ...state, remaining: 3, codepoint: 0, minNext: 0x90, maxNext: 0xbf };
    }
    if (byte >= 0xf1 && byte <= 0xf3) {
      return { ...state, remaining: 3, codepoint: byte & 0x07, minNext: 0x80, maxNext: 0xbf };
    }
    if (byte === 0xf4) {
      return { ...state, remaining: 3, codepoint: byte & 0x07, minNext: 0x80, maxNext: 0x8f };
    }
    return utf8Fail("Invalid UTF-8 lead byte.");
  }

  if (byte < state.minNext || byte > state.maxNext) {
    return utf8Fail("Invalid UTF-8 continuation byte or overlong/surrogate sequence.");
  }
  const nextCp = (state.codepoint << 6) | (byte & 0x3f);
  const nextRem = state.remaining - 1;
  if (nextRem === 0) {
    return { ...INITIAL_UTF8_STATE, chunks: [...state.chunks, String.fromCodePoint(nextCp)] };
  }
  return {
    ...state,
    remaining: nextRem,
    codepoint: nextCp,
    minNext: 0x80,
    maxNext: 0xbf,
  };
}

/** Strictly decode UTF-8 bytes rejecting truncated multi-byte sequences, overlongs, and surrogates. */
export function decodeStrictUtf8(bytes: Uint8Array): ContractResult<string> {
  const CHUNK_SIZE = 512;
  const chunkCount = Math.ceil(bytes.length / CHUNK_SIZE);
  const finalState = Array.from({ length: chunkCount }, (_, i) =>
    bytes.subarray(i * CHUNK_SIZE, Math.min(bytes.length, (i + 1) * CHUNK_SIZE)),
  ).reduce<Utf8DfaState>((outer, slice) => {
    if (!outer.ok) return outer;
    const inner = Array.from(slice).reduce<Utf8DfaState>(stepUtf8Byte, {
      ...outer,
      chunks: Object.freeze([]),
    });
    if (!inner.ok) return inner;
    return { ...inner, chunks: [...outer.chunks, inner.chunks.join("")] };
  }, INITIAL_UTF8_STATE);

  if (!finalState.ok) {
    return contractErr("invalid_utf8", null, finalState.error);
  }
  if (finalState.remaining !== 0) {
    return contractErr("invalid_utf8", null, "Truncated multi-byte UTF-8 sequence.");
  }
  return contractOk(finalState.chunks.join(""));
}

/** Encode a validated string into UTF-8 bytes without platform globals (`PURE-01`). */
export function encodeStrictUtf8(text: string): Uint8Array {
  const bytes = Array.from(text).flatMap<number>((ch) => {
    const cp = ch.codePointAt(0) ?? 0;
    if (cp <= 0x7f) return [cp];
    if (cp <= 0x7ff) return [0xc0 | (cp >> 6), 0x80 | (cp & 0x3f)];
    if (cp <= 0xffff) {
      return [0xe0 | (cp >> 12), 0x80 | ((cp >> 6) & 0x3f), 0x80 | (cp & 0x3f)];
    }
    return [
      0xf0 | (cp >> 18),
      0x80 | ((cp >> 12) & 0x3f),
      0x80 | ((cp >> 6) & 0x3f),
      0x80 | (cp & 0x3f),
    ];
  });
  return Uint8Array.from(bytes);
}

type TokenKind = "punct" | "string" | "number" | "true" | "false" | "null" | "invalid";

interface JsonToken {
  readonly kind: TokenKind;
  readonly raw: string;
}

const JSON_TOKEN_RE =
  /([ \t\r\n]+)|([{}[\]:,])|("(?:[^"\\]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*")|(-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)|(true)|(false)|(null)|([\s\S])/g;

const MAX_JSON_TOKENS = 8192;
const MAX_CONTAINER_ELEMENTS = 600;
const MAX_JSON_NODES = 4096;

function tokenizeJson(text: string): ContractResult<readonly JsonToken[]> {
  const tokens: readonly JsonToken[] = Array.from(text.matchAll(JSON_TOKEN_RE))
    .map<JsonToken | null>((m) => {
      if (m[1] !== undefined) return null;
      if (m[2] !== undefined) return { kind: "punct", raw: m[2] };
      if (m[3] !== undefined) return { kind: "string", raw: m[3] };
      if (m[4] !== undefined) return { kind: "number", raw: m[4] };
      if (m[5] !== undefined) return { kind: "true", raw: m[5] };
      if (m[6] !== undefined) return { kind: "false", raw: m[6] };
      if (m[7] !== undefined) return { kind: "null", raw: m[7] };
      return { kind: "invalid", raw: m[8] ?? "" };
    })
    .filter((tok): tok is JsonToken => tok !== null);

  if (tokens.length > MAX_JSON_TOKENS) {
    return contractErr("malformed_json", null, "JSON token count exceeded.");
  }
  if (tokens.some((tok) => tok.kind === "invalid")) {
    return contractErr("malformed_json", null, "Malformed token in JSON input.");
  }
  return contractOk(tokens);
}

const STRING_PART_RE = /\\(?:u([0-9a-fA-F]{4})|(["\\/bfnrt]))|([^"\\]+)/g;

function decodeJsonStringLiteral(raw: string): ContractResult<string> {
  const inner = raw.slice(1, -1);
  if (Array.from(inner).some((ch) => (ch.codePointAt(0) ?? 0) < 0x20)) {
    return contractErr("malformed_json", null, "Unescaped control character in JSON string.");
  }
  const parts = Array.from(inner.matchAll(STRING_PART_RE));
  const decoded = parts.reduce<{
    readonly ok: boolean;
    readonly errCode: "invalid_utf8" | "malformed_json";
    readonly errDetail: string;
    readonly pendingHigh: number | null;
    readonly out: readonly string[];
  }>(
    (acc, m) => {
      if (!acc.ok) return acc;
      const hex = m[1];
      const simple = m[2];
      const literal = m[3];
      if (hex !== undefined) {
        const unit = Number.parseInt(hex, 16);
        if (acc.pendingHigh !== null) {
          if (unit < 0xdc00 || unit > 0xdfff) {
            return {
              ...acc,
              ok: false,
              errCode: "invalid_utf8",
              errDetail: "Invalid UTF-16 low surrogate escape.",
            };
          }
          const cp = 0x10000 + (((acc.pendingHigh - 0xd800) << 10) | (unit - 0xdc00));
          return { ...acc, pendingHigh: null, out: [...acc.out, String.fromCodePoint(cp)] };
        }
        if (unit >= 0xd800 && unit <= 0xdbff) {
          return { ...acc, pendingHigh: unit };
        }
        if (unit >= 0xdc00 && unit <= 0xdfff) {
          return {
            ...acc,
            ok: false,
            errCode: "invalid_utf8",
            errDetail: "Unpaired UTF-16 low surrogate escape.",
          };
        }
        return { ...acc, out: [...acc.out, String.fromCharCode(unit)] };
      }
      if (acc.pendingHigh !== null) {
        return {
          ...acc,
          ok: false,
          errCode: "invalid_utf8",
          errDetail: "Unpaired UTF-16 high surrogate escape.",
        };
      }
      if (simple !== undefined) {
        const map: Readonly<Record<string, string>> = {
          '"': '"',
          "\\": "\\",
          "/": "/",
          b: "\b",
          f: "\f",
          n: "\n",
          r: "\r",
          t: "\t",
        };
        return { ...acc, out: [...acc.out, map[simple] ?? simple] };
      }
      return { ...acc, out: [...acc.out, literal ?? ""] };
    },
    { ok: true, errCode: "malformed_json", errDetail: "", pendingHigh: null, out: [] },
  );

  if (!decoded.ok) {
    return contractErr(decoded.errCode, null, decoded.errDetail);
  }
  if (decoded.pendingHigh !== null) {
    return contractErr("invalid_utf8", null, "Unpaired UTF-16 high surrogate at end of string.");
  }
  return contractOk(decoded.out.join(""));
}

const MAX_NESTING_DEPTH = 32;

interface ParseStep {
  readonly value: PureJsonValue;
  readonly next: number;
  readonly remainingNodes: number;
}

function parseValueAt(
  tokens: readonly JsonToken[],
  index: number,
  depth: number,
  remainingNodes: number,
): ContractResult<ParseStep> {
  if (depth > MAX_NESTING_DEPTH) {
    return contractErr("malformed_json", null, "JSON nesting depth exceeded.");
  }
  if (remainingNodes <= 0) {
    return contractErr("malformed_json", null, "JSON total node count exceeded.");
  }
  const budget = remainingNodes - 1;
  const tok = tokens[index];
  if (tok === undefined) {
    return contractErr("malformed_json", null, "Unexpected end of JSON input.");
  }
  if (tok.kind === "punct" && tok.raw === "{") {
    return parseObjectAt(tokens, index + 1, depth + 1, Object.freeze({}), budget);
  }
  if (tok.kind === "punct" && tok.raw === "[") {
    return parseArrayAt(tokens, index + 1, depth + 1, Object.freeze([]), budget);
  }
  if (tok.kind === "string") {
    const strRes = decodeJsonStringLiteral(tok.raw);
    if (!strRes.ok) return strRes;
    return contractOk({
      value: Object.freeze({ kind: "string", value: strRes.value }),
      next: index + 1,
      remainingNodes: budget,
    });
  }
  if (tok.kind === "true") {
    return contractOk({
      value: Object.freeze({ kind: "bool", value: true }),
      next: index + 1,
      remainingNodes: budget,
    });
  }
  if (tok.kind === "false") {
    return contractOk({
      value: Object.freeze({ kind: "bool", value: false }),
      next: index + 1,
      remainingNodes: budget,
    });
  }
  if (tok.kind === "null") {
    return contractOk({
      value: Object.freeze({ kind: "null" }),
      next: index + 1,
      remainingNodes: budget,
    });
  }
  if (tok.kind === "number") {
    const isFloat = tok.raw.includes(".") || tok.raw.includes("e") || tok.raw.includes("E");
    const num = Number(tok.raw);
    if (!Number.isFinite(num)) {
      return contractErr("invalid_number", null, "JSON number is not finite.");
    }
    if (!isFloat && Number.isSafeInteger(num)) {
      return contractOk({
        value: Object.freeze({ kind: "int", value: num === 0 ? 0 : num }),
        next: index + 1,
        remainingNodes: budget,
      });
    }
    return contractOk({
      value: Object.freeze({ kind: "double", value: num === 0 ? 0 : num }),
      next: index + 1,
      remainingNodes: budget,
    });
  }
  return contractErr("malformed_json", null, `Unexpected JSON token '${tok.raw}'.`);
}

function parseObjectAt(
  tokens: readonly JsonToken[],
  index: number,
  depth: number,
  acc: Readonly<Record<string, PureJsonValue>>,
  remainingNodes: number,
): ContractResult<ParseStep> {
  const current = tokens[index];
  if (current === undefined) {
    return contractErr("malformed_json", null, "Unterminated JSON object.");
  }
  if (current.kind === "punct" && current.raw === "}" && Object.keys(acc).length === 0) {
    return contractOk({
      value: Object.freeze({ kind: "object", value: acc }),
      next: index + 1,
      remainingNodes,
    });
  }
  if (current.kind !== "string") {
    return contractErr("malformed_json", null, "Expected string key in JSON object.");
  }
  if (Object.keys(acc).length >= MAX_CONTAINER_ELEMENTS) {
    return contractErr("malformed_json", null, "JSON object entry bound exceeded.");
  }
  const keyRes = decodeJsonStringLiteral(current.raw);
  if (!keyRes.ok) return keyRes;
  if (Object.prototype.hasOwnProperty.call(acc, keyRes.value)) {
    return contractErr("malformed_json", null, `Duplicate JSON object key '${keyRes.value}'.`);
  }
  const colon = tokens[index + 1];
  if (colon === undefined || colon.kind !== "punct" || colon.raw !== ":") {
    return contractErr("malformed_json", null, "Expected ':' after JSON object key.");
  }
  const valRes = parseValueAt(tokens, index + 2, depth, remainingNodes);
  if (!valRes.ok) return valRes;
  const nextAcc: Readonly<Record<string, PureJsonValue>> = Object.freeze({
    ...acc,
    [keyRes.value]: valRes.value.value,
  });
  const sep = tokens[valRes.value.next];
  if (sep === undefined || sep.kind !== "punct") {
    return contractErr("malformed_json", null, "Expected ',' or '}' in JSON object.");
  }
  if (sep.raw === "}") {
    return contractOk({
      value: Object.freeze({ kind: "object", value: nextAcc }),
      next: valRes.value.next + 1,
      remainingNodes: valRes.value.remainingNodes,
    });
  }
  if (sep.raw === ",") {
    const afterComma = tokens[valRes.value.next + 1];
    if (afterComma === undefined || (afterComma.kind === "punct" && afterComma.raw === "}")) {
      return contractErr("malformed_json", null, "Trailing comma forbidden in JSON object.");
    }
    return parseObjectAt(
      tokens,
      valRes.value.next + 1,
      depth,
      nextAcc,
      valRes.value.remainingNodes,
    );
  }
  return contractErr("malformed_json", null, "Expected ',' or '}' in JSON object.");
}

function parseArrayAt(
  tokens: readonly JsonToken[],
  index: number,
  depth: number,
  acc: readonly PureJsonValue[],
  remainingNodes: number,
): ContractResult<ParseStep> {
  const current = tokens[index];
  if (current === undefined) {
    return contractErr("malformed_json", null, "Unterminated JSON array.");
  }
  if (current.kind === "punct" && current.raw === "]" && acc.length === 0) {
    return contractOk({
      value: Object.freeze({ kind: "array", value: acc }),
      next: index + 1,
      remainingNodes,
    });
  }
  if (acc.length >= MAX_CONTAINER_ELEMENTS) {
    return contractErr("malformed_json", null, "JSON array element bound exceeded.");
  }
  const valRes = parseValueAt(tokens, index, depth, remainingNodes);
  if (!valRes.ok) return valRes;
  const nextAcc = Object.freeze([...acc, valRes.value.value]);
  const sep = tokens[valRes.value.next];
  if (sep === undefined || sep.kind !== "punct") {
    return contractErr("malformed_json", null, "Expected ',' or ']' in JSON array.");
  }
  if (sep.raw === "]") {
    return contractOk({
      value: Object.freeze({ kind: "array", value: nextAcc }),
      next: valRes.value.next + 1,
      remainingNodes: valRes.value.remainingNodes,
    });
  }
  if (sep.raw === ",") {
    const afterComma = tokens[valRes.value.next + 1];
    if (afterComma === undefined || (afterComma.kind === "punct" && afterComma.raw === "]")) {
      return contractErr("malformed_json", null, "Trailing comma forbidden in JSON array.");
    }
    return parseArrayAt(tokens, valRes.value.next + 1, depth, nextAcc, valRes.value.remainingNodes);
  }
  return contractErr("malformed_json", null, "Expected ',' or ']' in JSON array.");
}

/** Parse UTF-8 JSON bytes strictly (rejecting invalid UTF-8, duplicate keys, trailing data). */
export function parseStrictJsonUtf8(bytes: Uint8Array): ContractResult<PureJsonValue> {
  const textRes = decodeStrictUtf8(bytes);
  if (!textRes.ok) return textRes;
  const tokRes = tokenizeJson(textRes.value);
  if (!tokRes.ok) return tokRes;
  const valRes = parseValueAt(tokRes.value, 0, 0, MAX_JSON_NODES);
  if (!valRes.ok) return valRes;
  if (valRes.value.next !== tokRes.value.length) {
    return contractErr("malformed_json", null, "Unexpected trailing data after JSON root value.");
  }
  return contractOk(valRes.value.value);
}

function escapeJsonString(text: string): string {
  const escaped = Array.from(text)
    .map((ch) => {
      const cp = ch.codePointAt(0) ?? 0;
      if (cp === 0x08) return "\\b";
      if (cp === 0x09) return "\\t";
      if (cp === 0x0a) return "\\n";
      if (cp === 0x0c) return "\\f";
      if (cp === 0x0d) return "\\r";
      if (cp === 0x22) return '\\"';
      if (cp === 0x5c) return "\\\\";
      if (cp < 0x20) return `\\u${cp.toString(16).padStart(4, "0")}`;
      return ch;
    })
    .join("");
  return `"${escaped}"`;
}

function compareUtf16(a: string, b: string): number {
  const minLen = Math.min(a.length, b.length);
  const diffIdx = Array.from({ length: minLen }, (_, i) => i).find(
    (i) => a.charCodeAt(i) !== b.charCodeAt(i),
  );
  if (diffIdx !== undefined) {
    return a.charCodeAt(diffIdx) - b.charCodeAt(diffIdx);
  }
  return a.length - b.length;
}

/** Encode a `PureJsonValue` deterministically matching Swift `PureJSON.encodeCanonicalString`. */
export function encodeCanonicalJsonString(value: PureJsonValue): string {
  switch (value.kind) {
    case "null":
      return "null";
    case "bool":
      return value.value ? "true" : "false";
    case "int":
      return String(value.value);
    case "double":
      if (!Number.isFinite(value.value)) return "null";
      return value.value === 0 ? "0" : String(value.value);
    case "string":
      return escapeJsonString(value.value);
    case "array":
      return `[${value.value.map(encodeCanonicalJsonString).join(",")}]`;
    case "object": {
      const pairs = Object.keys(value.value)
        .sort(compareUtf16)
        .map((key) => {
          const entry = value.value[key];
          return entry === undefined
            ? ""
            : `${escapeJsonString(key)}:${encodeCanonicalJsonString(entry)}`;
        });
      return `{${pairs.join(",")}}`;
    }
  }
}

export function encodeCanonicalJsonUtf8(value: PureJsonValue): Uint8Array {
  return encodeStrictUtf8(encodeCanonicalJsonString(value));
}
