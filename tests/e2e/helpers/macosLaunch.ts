import { buildIosLaunchArguments, makeSandboxSubdir, type IosLaunchOptions } from "./iosLaunch";

export const MACOS_BUNDLE_ID = "app.unpolar.macos";

export type MacosLaunchOptions = IosLaunchOptions;

export type MacosCatalogMode = "fixture" | "live";

export interface MacosEnvConfig {
  readonly UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_CATALOG_MODE?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_ACCEPT_CONSENT?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_SAFARI_ACCESS?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_CLEANUP_ON_DONE?: string | undefined;
  readonly UNPOLAR_E2E_MACOS_LANGUAGE?: string | undefined;
}

export function buildMacosLaunchArguments(options: MacosLaunchOptions): readonly string[] {
  return buildIosLaunchArguments(options);
}

export function parseMacosCatalogMode(raw: string | undefined): MacosCatalogMode {
  return raw?.trim().toLowerCase() === "live" ? "live" : "fixture";
}

export function buildMacosLaunchArgumentsFromEnv(
  env: MacosEnvConfig,
  fallbackSandboxSubdir?: string,
): readonly string[] {
  const catalogMode = parseMacosCatalogMode(env.UNPOLAR_E2E_MACOS_CATALOG_MODE);
  const sandboxSubdir =
    env.UNPOLAR_E2E_MACOS_SANDBOX_SUBDIR?.trim() ||
    fallbackSandboxSubdir ||
    makeSandboxSubdir(`macos-${catalogMode}`);
  const language = env.UNPOLAR_E2E_MACOS_LANGUAGE?.trim().toLowerCase() === "pl" ? "pl" : "en";
  const acceptConsent = env.UNPOLAR_E2E_MACOS_ACCEPT_CONSENT?.trim() === "1";
  const cleanupOnDone = env.UNPOLAR_E2E_MACOS_CLEANUP_ON_DONE?.trim() === "1";
  const rawSafariAccess = env.UNPOLAR_E2E_MACOS_SAFARI_ACCESS?.trim();
  const safariAccess =
    rawSafariAccess && rawSafariAccess.length > 0
      ? rawSafariAccess
      : catalogMode === "live"
        ? "x:granted,instagram:granted"
        : undefined;

  return buildMacosLaunchArguments({
    sandboxSubdir,
    language,
    acceptConsent,
    useTwoSiteFixtureCatalog: catalogMode === "fixture",
    ...(safariAccess === undefined ? {} : { safariAccess }),
    cleanupOnDone,
  });
}
