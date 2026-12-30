import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

import { decodeSiteCatalogObject } from "../src/index.js";

const REPO_ROOT = resolve(import.meta.dirname, "../../../..");

describe("SiteCatalog pure TypeScript contract @task-037 @REQ-SITE-CHOICE", () => {
  it("decodes the live empty catalog.json generated before 045a @task-037 @REQ-SITE-CHOICE", () => {
    const emptyDecoded = decodeSiteCatalogObject({ schema: 1, sites: [] });
    expect(emptyDecoded.ok).toBe(true);
    if (emptyDecoded.ok) {
      expect(emptyDecoded.value.schema).toBe(1);
      expect(emptyDecoded.value.sites).toHaveLength(0);
    }

    const raw: unknown = JSON.parse(
      readFileSync(resolve(REPO_ROOT, "shared/contracts/sites/catalog.json"), "utf8"),
    );
    const decoded = decodeSiteCatalogObject(raw);
    expect(decoded.ok).toBe(true);
    if (!decoded.ok) return;
    expect(decoded.value.schema).toBe(1);
    expect(decoded.value.sites.map((s) => s.siteId)).toEqual(["x", "instagram"]);
  });

  it("decodes live catalog.json Instagram expanded post comments read scope @task-045a @REQ-SITE-CHOICE @entry-shared-contracts-20261230-01", () => {
    const raw: unknown = JSON.parse(
      readFileSync(resolve(REPO_ROOT, "shared/contracts/sites/catalog.json"), "utf8"),
    );
    const decoded = decodeSiteCatalogObject(raw);
    expect(decoded.ok).toBe(true);
    if (!decoded.ok) return;
    expect(decoded.value.sites.find((s) => s.siteId === "instagram")?.reads).toEqual([
      "post captions",
      "post comments",
    ]);
  });

  it("decodes a scope-only fixture catalog entry and rejects activation state or broad patterns @task-037 @REQ-SITE-CHOICE", () => {
    const validFixture = {
      schema: 1,
      sites: [
        {
          siteId: "example-feed",
          name: "Example Feed",
          matches: [
            {
              pattern: "https://example.com/*",
              registrableDomain: "example.com",
              canonicalDomain: "example.com",
            },
            {
              pattern: "https://alias.example.org/*",
              registrableDomain: "example.org",
              canonicalDomain: "example.com",
            },
          ],
          reads: ["post text"],
        },
      ],
    };
    const okRes = decodeSiteCatalogObject(validFixture);
    expect(okRes.ok).toBe(true);
    if (okRes.ok) {
      expect(okRes.value.sites[0]?.matches[1]?.canonicalDomain).toBe("example.com");
    }

    const withActivation = {
      schema: 1,
      sites: [{ ...validFixture.sites[0], enabled: true }],
    };
    const badActivation = decodeSiteCatalogObject(withActivation);
    expect(badActivation.ok).toBe(false);
    if (!badActivation.ok) {
      expect(badActivation.error.code).toBe("unknown_field");
      expect(badActivation.error.field).toBe("enabled");
    }

    const broadPattern = ["<", "all_urls>"].join("");
    for (const badPattern of [broadPattern, "https://*.example.com/*", "http://example.com/*"]) {
      const invalidMatch = {
        schema: 1,
        sites: [
          {
            ...validFixture.sites[0],
            matches: [
              {
                pattern: badPattern,
                registrableDomain: "example.com",
                canonicalDomain: "example.com",
              },
            ],
          },
        ],
      };
      expect(decodeSiteCatalogObject(invalidMatch).ok).toBe(false);
    }
  });
});
