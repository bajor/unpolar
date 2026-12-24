/**
 * Minimal typed Safari Web Extension API boundary (Tasks 019 & 021).
 * Holds zero domain decisions and accesses no browser storage directly.
 */

export interface ExtensionI18nApi {
  readonly getMessage: (messageName: string) => string;
}

export interface ExtensionMessageSender {
  readonly id?: string;
  readonly url?: string;
  readonly origin?: string;
  readonly tab?: {
    readonly id?: number;
    readonly url?: string;
    readonly incognito?: boolean;
  };
}

export type RuntimeMessageListener = (
  message: unknown,
  sender: ExtensionMessageSender,
) => Promise<unknown> | undefined;

export interface ExtensionRuntimeApi {
  readonly id?: string;
  readonly onInstalled?: {
    readonly addListener: (listener: () => void) => void;
  };
  readonly onMessage?: {
    readonly addListener: (listener: RuntimeMessageListener) => void;
  };
  readonly sendMessage?: (message: unknown) => Promise<unknown>;
}

export interface ExtensionSessionStorageArea {
  readonly get: (keys: string | readonly string[]) => Promise<Record<string, unknown>>;
  readonly set: (items: Readonly<Record<string, unknown>>) => Promise<void>;
}

export interface SafariExtensionApi {
  readonly i18n?: ExtensionI18nApi;
  readonly runtime?: ExtensionRuntimeApi;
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
): string {
  const localized = api?.i18n?.getMessage(key);
  return typeof localized === "string" && localized.length > 0 ? localized : fallback;
}
