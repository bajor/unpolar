import { buildIosLaunchArguments } from "./iosLaunch";

export const MACOS_BUNDLE_ID = "app.unpolar.macos";

export type MacosCatalogMode = "fixture" | "live";

export interface MacosEnvConfig {
  readonly UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_CATALOG_MODE?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_ACCEPT_CONSENT?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_SAFARI_ACCESS?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_CLEANUP_ON_DONE?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_SEED_TUNING_STATS?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_SAFARI_STATES?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_LANGUAGE?: string | undefined;
}

export function parseMacosCatalogMode(raw: string | undefined): MacosCatalogMode {
  return raw?.trim().toLowerCase() === "live" ? "live" : "fixture";
}

export function buildMacosLaunchArgumentsFromEnv(env: MacosEnvConfig): readonly string[] {
  const catalogMode = parseMacosCatalogMode(env.UNPOLAR_E2E_MACOS_CATALOG_MODE);
  const sandboxSubdir =
    env.UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR?.trim() || `unpolar-e2e-macos-${catalogMode}`;
  const language = env.UNPOLAR_E2E_MACOS_LANGUAGE?.trim().toLowerCase() === "pl" ? "pl" : "en";
  const acceptConsent = env.UNPOLAR_E2E_MACOS_ACCEPT_CONSENT?.trim() === "1";
  const cleanupOnDone = env.UNPOLAR_E2E_MACOS_CLEANUP_ON_DONE?.trim() === "1";
  const seedTuningStats = env.UNPOLAR_E2E_MACOS_SEED_TUNING_STATS?.trim() === "1";
  const macosSafariStates = env.UNPOLAR_E2E_MACOS_SAFARI_STATES?.trim() || undefined;
  const safariAccess =
    env.UNPOLAR_E2E_MACOS_SAFARI_ACCESS?.trim() ||
    (catalogMode === "live" ? "x:granted,instagram:granted" : undefined);

  return buildIosLaunchArguments({
    sandboxSubdir,
    language,
    acceptConsent,
    useTwoSiteFixtureCatalog: catalogMode === "fixture",
    ...(safariAccess === undefined ? {} : { safariAccess }),
    cleanupOnDone,
    seedTuningStats,
    ...(macosSafariStates === undefined ? {} : { macosSafariStates }),
  });
}
