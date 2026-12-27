/**
 * Pure TypeScript contract primitives and R1 message schemas mirrored with Swift `SharedContracts`
 * (Tasks 019 & 020, CON-01).
 */

import { CURRENT_CONTRACT_SCHEMA_VERSION, formatContractSchemaVersion } from "./schemaVersion.js";

export * from "./schemaVersion.js";

/** Explicit site catalog state; in task 019 (before 037), the no-site state is explicit. */
export type SiteCatalogState =
  | {
      readonly kind: "empty";
      readonly sites: readonly [];
      readonly contractSchemaVersion: string;
    }
  | {
      readonly kind: "configured";
      readonly sites: readonly string[];
      readonly contractSchemaVersion: string;
    };

export const EMPTY_SITE_CATALOG_STATE: SiteCatalogState = Object.freeze({
  kind: "empty",
  sites: Object.freeze([] as const),
  contractSchemaVersion: formatContractSchemaVersion(CURRENT_CONTRACT_SCHEMA_VERSION),
});

export * from "./errorsAndLimits.js";
export * from "./limitSpecs.js";
export * from "./primitives.js";
export * from "./messages.js";
export * from "./pureJson.js";
export * from "./codec.js";
export * from "./objectCodec.js";
export * from "./contentCodec.js";
export * from "./inboundExtensionCodec.js";
export * from "./controlResponseCodec.js";
export * from "./siteCatalog.js";
