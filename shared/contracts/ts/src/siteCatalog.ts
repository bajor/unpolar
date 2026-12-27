/**
 * Pure scope-only bundled site catalog types and strict decoder (`037`, `SITE-01`, `GEN-01`).
 * Declares scope only and carries no activation state or default (`filter-settings` owns site choice).
 */

import { type ContractResult, contractErr, contractOk } from "./contractCore.js";
import { validateIdentifier, validateRegistrableDomain } from "./primitives.js";

export interface SiteCatalogMatch {
  readonly pattern: string;
  readonly registrableDomain: string;
  readonly canonicalDomain: string;
}

export interface SiteCatalogEntry {
  readonly siteId: string;
  readonly name: string;
  readonly matches: readonly SiteCatalogMatch[];
  readonly reads: readonly string[];
}

export interface SiteCatalog {
  readonly schema: 1;
  readonly sites: readonly SiteCatalogEntry[];
}

const SITE_ID_RE = /^[a-z][a-z0-9-]{0,31}$/;
const ALLOWED_CATALOG_KEYS = new Set(["schema", "sites"]);
const ALLOWED_ENTRY_KEYS = new Set(["siteId", "name", "matches", "reads"]);
const ALLOWED_MATCH_KEYS = new Set(["pattern", "registrableDomain", "canonicalDomain"]);

function isPlainObject(value: unknown): value is Readonly<Record<string, unknown>> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function decodeMatch(raw: unknown): ContractResult<SiteCatalogMatch> {
  if (!isPlainObject(raw)) {
    return contractErr("invalid_type", "matches", "match entry must be an object");
  }
  const unknownKey = Object.keys(raw).find((key) => !ALLOWED_MATCH_KEYS.has(key));
  if (unknownKey !== undefined) {
    return contractErr("unknown_field", unknownKey, `unknown match field '${unknownKey}'`);
  }
  const pattern = raw["pattern"];
  if (typeof pattern !== "string" || !pattern.startsWith("https://")) {
    return contractErr("invalid_identifier", "pattern", "match pattern must be literal https://");
  }
  const rest = pattern.slice("https://".length);
  const slashIdx = rest.indexOf("/");
  if (slashIdx <= 0) {
    return contractErr("invalid_identifier", "pattern", "match pattern must include host and path");
  }
  const host = rest.slice(0, slashIdx);
  if (host.includes("*") || !validateRegistrableDomain(host).ok) {
    return contractErr("invalid_identifier", "pattern", "match pattern must use a literal host");
  }
  const pathTail = rest.slice(slashIdx + 1);
  if (/\s/.test(pathTail)) {
    return contractErr(
      "invalid_identifier",
      "pattern",
      "match pattern path must not contain whitespace",
    );
  }
  const starIdx = pathTail.indexOf("*");
  if (starIdx !== -1 && starIdx !== pathTail.length - 1) {
    return contractErr(
      "invalid_identifier",
      "pattern",
      "match pattern allows '*' only as final path char",
    );
  }
  const regRaw = raw["registrableDomain"];
  const canRaw = raw["canonicalDomain"];
  if (typeof regRaw !== "string" || typeof canRaw !== "string") {
    return contractErr("invalid_type", "matches", "domains must be strings");
  }
  const regRes = validateRegistrableDomain(regRaw);
  if (!regRes.ok) return regRes;
  const canRes = validateRegistrableDomain(canRaw);
  if (!canRes.ok) return canRes;
  return contractOk(
    Object.freeze({
      pattern,
      registrableDomain: regRes.value,
      canonicalDomain: canRes.value,
    }),
  );
}

function decodeSiteEntry(raw: unknown): ContractResult<SiteCatalogEntry> {
  if (!isPlainObject(raw)) {
    return contractErr("invalid_type", "sites", "site entry must be an object");
  }
  const unknownKey = Object.keys(raw).find((key) => !ALLOWED_ENTRY_KEYS.has(key));
  if (unknownKey !== undefined) {
    return contractErr("unknown_field", unknownKey, `unknown site catalog field '${unknownKey}'`);
  }
  const siteIdRaw = raw["siteId"];
  if (typeof siteIdRaw !== "string") {
    return contractErr("invalid_type", "siteId", "siteId must be a string");
  }
  if (!SITE_ID_RE.test(siteIdRaw)) {
    return contractErr("invalid_identifier", "siteId", "siteId must match ^[a-z][a-z0-9-]{0,31}$");
  }
  const siteIdRes = validateIdentifier(siteIdRaw, "siteId", 32, true);
  if (!siteIdRes.ok) return siteIdRes;

  const nameRaw = raw["name"];
  if (
    typeof nameRaw !== "string" ||
    nameRaw.length === 0 ||
    nameRaw !== nameRaw.trim() ||
    Array.from(nameRaw).length > 60
  ) {
    return contractErr("invalid_identifier", "name", "site name must be trimmed 1..60 chars");
  }

  const rawMatches = raw["matches"];
  if (!Array.isArray(rawMatches) || rawMatches.length === 0) {
    return contractErr("invalid_type", "matches", "matches must be a non-empty array");
  }
  const decodedMatches = rawMatches.reduce<ContractResult<readonly SiteCatalogMatch[]>>(
    (acc, item) => {
      if (!acc.ok) return acc;
      const mRes = decodeMatch(item);
      if (!mRes.ok) return mRes;
      return contractOk(Object.freeze([...acc.value, mRes.value]));
    },
    contractOk(Object.freeze([])),
  );
  if (!decodedMatches.ok) return decodedMatches;

  const rawReads = raw["reads"];
  if (
    !Array.isArray(rawReads) ||
    rawReads.length === 0 ||
    rawReads.some(
      (r) => typeof r !== "string" || r.length === 0 || r !== r.trim() || Array.from(r).length > 64,
    )
  ) {
    return contractErr("invalid_type", "reads", "reads must be a non-empty string array");
  }
  const reads = rawReads as readonly string[];
  return contractOk(
    Object.freeze({
      siteId: siteIdRes.value,
      name: nameRaw,
      matches: decodedMatches.value,
      reads: Object.freeze([...reads]),
    }),
  );
}

/** Strictly decode a generated site catalog JSON object (rejects unknown or activation-state keys). */
export function decodeSiteCatalogObject(raw: unknown): ContractResult<SiteCatalog> {
  if (!isPlainObject(raw)) {
    return contractErr("invalid_type", "catalog", "site catalog must be an object");
  }
  const unknownKey = Object.keys(raw).find((key) => !ALLOWED_CATALOG_KEYS.has(key));
  if (unknownKey !== undefined) {
    return contractErr("unknown_field", unknownKey, `unknown catalog field '${unknownKey}'`);
  }
  if (raw["schema"] !== 1) {
    return contractErr("unsupported_version", "schema", "site catalog schema must be 1");
  }
  const rawSites = raw["sites"];
  if (!Array.isArray(rawSites)) {
    return contractErr("invalid_type", "sites", "sites must be an array");
  }
  const decodedSites = rawSites.reduce<ContractResult<readonly SiteCatalogEntry[]>>(
    (acc, item) => {
      if (!acc.ok) return acc;
      const entryRes = decodeSiteEntry(item);
      if (!entryRes.ok) return entryRes;
      if (acc.value.some((existing) => existing.siteId === entryRes.value.siteId)) {
        return contractErr(
          "invalid_identifier",
          "siteId",
          `duplicate siteId '${entryRes.value.siteId}'`,
        );
      }
      return contractOk(Object.freeze([...acc.value, entryRes.value]));
    },
    contractOk(Object.freeze([])),
  );
  if (!decodedSites.ok) return decodedSites;
  return contractOk(Object.freeze({ schema: 1, sites: decodedSites.value }));
}
