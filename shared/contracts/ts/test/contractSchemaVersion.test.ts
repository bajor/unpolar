import * as fc from "fast-check";
import { describe, expect, it } from "vitest";

import {
  CURRENT_CONTRACT_SCHEMA_VERSION,
  EMPTY_SITE_CATALOG_STATE,
  createContractSchemaVersion,
  formatContractSchemaVersion,
  parseContractSchemaVersion,
} from "../src/index.js";

const NIGHTLY_RUNS = 1000;
const PR_RUNS = 100;

function propertyNumRuns(): number {
  const rawEnv = (globalThis as { process?: { env?: Record<string, string | undefined> } }).process
    ?.env?.["PROP_BUDGET"];
  return rawEnv === "nightly" ? NIGHTLY_RUNS : PR_RUNS;
}

describe("SharedContracts TypeScript primitives @task-019", () => {
  it("keeps current schema version 1.0.0 and explicit empty site catalog state @task-019 @REQ-SITE-CHOICE", () => {
    expect(formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION)).toBe("1.0.0");
    expect(EMPTY_SITE_CATALOG_STATE.kind).toBe("empty");
    expect(EMPTY_SITE_CATALOG_STATE.sites).toHaveLength(0);
    expect(EMPTY_SITE_CATALOG_STATE.contractSchemaVersion).toBe("1.0.0");
  });

  it("round-trips valid ContractSchemaVersion values via fast-check @task-019", async () => {
    await fc.assert(
      fc.property(
        fc.integer({ min: 1, max: 10000 }),
        fc.integer({ min: 0, max: 10000 }),
        fc.integer({ min: 0, max: 10000 }),
        (major, minor, patch) => {
          const created = createContractSchemaVersion(major, minor, patch);
          expect(created.ok).toBe(true);
          if (!created.ok) {
            return;
          }
          const text = formatContractSchemaVersion(created.value);
          const reparsed = parseContractSchemaVersion(text);
          expect(reparsed).toEqual(created);
        },
      ),
      { numRuns: propertyNumRuns() },
    );
  });

  it("rejects non-positive major, negative minor/patch, and malformed strings @task-019", async () => {
    await fc.assert(
      fc.property(
        fc.integer({ min: -1000, max: 0 }),
        fc.integer({ min: 0, max: 1000 }),
        fc.integer({ min: 0, max: 1000 }),
        (major, minor, patch) => {
          const res = createContractSchemaVersion(major, minor, patch);
          expect(res).toEqual({ ok: false, error: "nonPositiveMajor" });
        },
      ),
      { numRuns: propertyNumRuns() },
    );

    await fc.assert(
      fc.property(
        fc.integer({ min: 1, max: 1000 }),
        fc.integer({ min: -1000, max: -1 }),
        fc.integer({ min: 0, max: 1000 }),
        (major, minor, patch) => {
          expect(createContractSchemaVersion(major, minor, patch)).toEqual({
            ok: false,
            error: "negativeComponent",
          });
          expect(createContractSchemaVersion(major, patch, minor)).toEqual({
            ok: false,
            error: "negativeComponent",
          });
        },
      ),
      { numRuns: propertyNumRuns() },
    );

    for (const invalid of ["", "1.0", "1.0.0.0", "01.0.0", "1.00.0", "1.0.0 ", "v1.0.0", "0.1.0"]) {
      const parsed = parseContractSchemaVersion(invalid);
      expect(parsed.ok).toBe(false);
    }
  });
});
