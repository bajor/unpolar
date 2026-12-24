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
  if (
    !Number.isSafeInteger(major) ||
    !Number.isSafeInteger(minor) ||
    !Number.isSafeInteger(patch)
  ) {
    return Object.freeze({ ok: false, error: "invalidFormat" });
  }
  if (major < 1) {
    return Object.freeze({ ok: false, error: "nonPositiveMajor" });
  }
  if (minor < 0 || patch < 0) {
    return Object.freeze({ ok: false, error: "negativeComponent" });
  }
  return Object.freeze({
    ok: true,
    value: Object.freeze({ major, minor, patch }),
  });
}

/** Format a ContractSchemaVersion as canonical `major.minor.patch`. */
export function formatContractSchemaVersion(version: ContractSchemaVersion): string {
  return `${String(version.major)}.${String(version.minor)}.${String(version.patch)}`;
}

/** Parse a canonical `major.minor.patch` string with no leading zeroes or whitespace. */
export function parseContractSchemaVersion(raw: string): ContractSchemaVersionResult {
  const match = SEMVER_RE.exec(raw);
  if (match === null) {
    return Object.freeze({ ok: false, error: "invalidFormat" });
  }
  return createContractSchemaVersion(Number(match[1]), Number(match[2]), Number(match[3]));
}
