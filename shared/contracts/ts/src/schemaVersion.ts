/**
 * Pure ContractSchemaVersion primitive shared by `index.ts`, `codec.ts`, and `objectCodec.ts`.
 */

export type ContractSchemaVersionErrorCode =
  "nonPositiveMajor" | "negativeComponent" | "invalidFormat";

export interface ContractSchemaVersion {
  readonly major: number;
  readonly minor: number;
  readonly patch: number;
}

export type ContractSchemaVersionResult =
  | { readonly ok: true; readonly value: ContractSchemaVersion }
  | { readonly ok: false; readonly error: ContractSchemaVersionErrorCode };

export const CURRENT_CONTRACT_SCHEMA_VERSION: ContractSchemaVersion = Object.freeze({
  major: 1,
  minor: 0,
  patch: 0,
});

const SEMVER_RE = /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/;

/** Construct a validated, immutable ContractSchemaVersion matching Swift invariants. */
export function createContractSchemaVersion(
  major: number,
  minor: number,
  patch: number,
): ContractSchemaVersionResult {
  if (![major, minor, patch].every(Number.isSafeInteger))
    return { ok: false, error: "invalidFormat" };
  if (major < 1) return { ok: false, error: "nonPositiveMajor" };
  return minor < 0 || patch < 0
    ? { ok: false, error: "negativeComponent" }
    : { ok: true, value: { major, minor, patch } };
}

/** Format a ContractSchemaVersion as canonical `major.minor.patch`. */
export function formatContractSchemaVersion(v: ContractSchemaVersion): string {
  return `${String(v.major)}.${String(v.minor)}.${String(v.patch)}`;
}

/** Parse a canonical `major.minor.patch` string with no leading zeroes or whitespace. */
export function parseContractSchemaVersion(raw: string): ContractSchemaVersionResult {
  const m = SEMVER_RE.exec(raw);
  return m === null
    ? { ok: false, error: "invalidFormat" }
    : createContractSchemaVersion(Number(m[1]), Number(m[2]), Number(m[3]));
}
