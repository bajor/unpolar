/**
 * Minimal typed Safari Web Extension API boundary (Tasks 019, 021 & 023).
 * Holds zero domain decisions and accesses no browser storage directly.
 */

export interface ExtensionI18nApi {
  readonly getMessage: (messageName: string, substitutions?: string | readonly string[]) => string;
}

export interface ExtensionMessageSender {
  readonly id?: string;
  readonly url?: string;
  readonly origin?: string;
  readonly tab?: {
    readonly id?: number;
    readonly url?: string;
    readonly windowId?: number;
    readonly incognito?: boolean;
  };
}

export type RuntimeMessageListener = (
  message: unknown,
  sender: ExtensionMessageSender,
) => Promise<unknown> | undefined;

export interface ExtensionRuntimeApi {
  readonly id?: string;
  readonly getManifest?: () => Readonly<Record<string, unknown>>;
  readonly onInstalled?: {
    readonly addListener: (listener: () => void) => void;
  };
  readonly onMessage?: {
    readonly addListener: (listener: RuntimeMessageListener) => void;
    readonly removeListener?: (listener: RuntimeMessageListener) => void;
  };
  readonly sendMessage?: (message: unknown) => Promise<unknown>;
}

export interface ExtensionPermissionsApi {
  readonly contains?: (permissions: { readonly origins?: readonly string[] }) => Promise<boolean>;
  readonly request?: (permissions: { readonly origins?: readonly string[] }) => Promise<boolean>;
}

export interface ExtensionRegisteredContentScript {
  readonly id: string;
  readonly matches?: readonly string[];
  readonly js?: readonly string[];
  readonly runAt?: "document_start" | "document_end" | "document_idle";
  readonly persistAcrossSessions?: boolean;
}

export interface ExtensionScriptingApi {
  readonly registerContentScripts?: (
    scripts: readonly ExtensionRegisteredContentScript[],
  ) => Promise<void>;
  readonly unregisterContentScripts?: (filter?: {
    readonly ids?: readonly string[];
  }) => Promise<void>;
  readonly getRegisteredContentScripts?: (filter?: {
    readonly ids?: readonly string[];
  }) => Promise<readonly ExtensionRegisteredContentScript[]>;
}

export interface ExtensionActionApi {
  readonly setBadgeText?: (details: {
    readonly text: string;
    readonly tabId?: number;
  }) => Promise<void>;
  readonly getBadgeText?: (details: { readonly tabId?: number }) => Promise<string>;
}

export interface ExtensionWindowInfo {
  readonly id?: number;
  readonly focused?: boolean;
}

export interface ExtensionWindowsApi {
  readonly WINDOW_ID_NONE?: number;
  readonly onFocusChanged?: {
    readonly addListener: (listener: (windowId: number) => void) => void;
  };
  readonly getAll?: () => Promise<readonly ExtensionWindowInfo[]>;
  readonly getLastFocused?: () => Promise<ExtensionWindowInfo>;
}

export interface ExtensionTabInfo {
  readonly id?: number;
  readonly url?: string;
  readonly active?: boolean;
  readonly windowId?: number;
}

export interface ExtensionTabsApi {
  readonly onActivated?: {
    readonly addListener: (
      listener: (activeInfo: { readonly tabId: number; readonly windowId: number }) => void,
    ) => void;
  };
  readonly onRemoved?: {
    readonly addListener: (listener: (tabId: number) => void) => void;
  };
  readonly sendMessage?: (tabId: number, message: unknown) => Promise<unknown>;
  readonly query?: (queryInfo: {
    readonly active?: boolean;
    readonly currentWindow?: boolean;
    readonly lastFocusedWindow?: boolean;
    readonly windowId?: number;
    readonly url?: string;
  }) => Promise<readonly ExtensionTabInfo[]>;
}

export interface ExtensionSessionStorageArea {
  readonly get: (keys: string | readonly string[]) => Promise<Record<string, unknown>>;
  readonly set: (items: Readonly<Record<string, unknown>>) => Promise<void>;
}

export interface SafariExtensionApi {
  readonly i18n?: ExtensionI18nApi;
  readonly runtime?: ExtensionRuntimeApi;
  readonly permissions?: ExtensionPermissionsApi;
  readonly scripting?: ExtensionScriptingApi;
  readonly action?: ExtensionActionApi;
  readonly windows?: ExtensionWindowsApi;
  readonly tabs?: ExtensionTabsApi;
  readonly storage?: {
    readonly session?: ExtensionSessionStorageArea;
  };
}

/** Return the Safari Web Extension global namespace when running inside an extension context. */
export function getSafariExtensionApi(): SafariExtensionApi | undefined {
  const scope = globalThis as { readonly browser?: SafariExtensionApi };
  return scope.browser;
}

/** Resolve a localized message via browser.i18n with an explicit English fallback. */
export function resolveLocalizedMessage(
  api: SafariExtensionApi | undefined,
  key: string,
  fallback: string,
  substitutions?: readonly string[],
): string {
  const localized = api?.i18n?.getMessage(key, substitutions);
  if (typeof localized === "string" && localized.length > 0) return localized;
  if (substitutions === undefined || substitutions.length === 0) return fallback;
  return substitutions.reduce(
    (text, val, idx) => text.replaceAll(`$${String(idx + 1)}`, val),
    fallback,
  );
}
