import { randomUUID } from "node:crypto";

export const IOS_BUNDLE_ID = "app.unpolar.ios";

export interface SiteCatalogFixtureSite {
  readonly siteId: string;
  readonly name: string;
  readonly matches: readonly {
    readonly pattern: string;
    readonly registrableDomain: string;
    readonly canonicalDomain: string;
  }[];
  readonly reads: readonly string[];
}

export interface SiteCatalogFixture {
  readonly schema: 1;
  readonly sites: readonly SiteCatalogFixtureSite[];
}

export const TWO_SITE_FIXTURE_CATALOG: SiteCatalogFixture = {
  schema: 1,
  sites: [
    {
      siteId: "alpha",
      name: "Alpha",
      matches: [
        {
          pattern: "https://alpha.example/*",
          registrableDomain: "alpha.example",
          canonicalDomain: "alpha.example",
        },
      ],
      reads: ["post text"],
    },
    {
      siteId: "beta",
      name: "Beta",
      matches: [
        {
          pattern: "https://beta.example/*",
          registrableDomain: "beta.example",
          canonicalDomain: "beta.example",
        },
      ],
      reads: ["post captions"],
    },
  ],
};

export interface IosLaunchOptions {
  readonly sandboxSubdir: string;
  readonly language?: "en" | "pl";
  readonly acceptConsent?: boolean;
  readonly useTwoSiteFixtureCatalog?: boolean;
  readonly safariAccess?: string;
  readonly cleanupOnDone?: boolean;
  readonly seedTuningStats?: boolean;
  readonly macosSafariStates?: string;
}

export const FORBIDDEN_R1_SCOPE_TOKENS: readonly string[] = [
  "icloud",
  "cloudkit",
  "sync settings",
  "cloud sync",
  "premium",
  "subscription",
  "storekit",
  "import model",
  "custom model",
  "collect feedback",
  "data collection",
  "export samples",
  "upload samples",
  "telemetry",
  "training export",
  "fine-tune",
  "train model",
  "training",
  "lora",
  "minus",
  "undo",
];

export const FORBIDDEN_R1_SCOPE_PATTERNS: readonly {
  readonly label: string;
  readonly pattern: RegExp;
}[] = [
  {
    label: "icloud/sync",
    pattern:
      /\b(?:icloud|cloudkit|cloud\s+sync|sync\s+settings|device\s+sync|sync\s+across\s+devices)\b/i,
  },
  {
    label: "paid/premium",
    pattern: /\b(?:premium|subscription|storekit)\b|\bupgrade\b[^"\n]*\b(?:pro|paid|plan)\b/i,
  },
  {
    label: "model-import",
    pattern: /\bimport\b(?:\s+\w+){0,2}\s+model\b|\bcustom\s+model\b|\bbyom\b/i,
  },
  {
    label: "collection/export",
    pattern:
      /\b(?:collect|send|share)\b(?:\s+\w+){0,2}\s+(?:feedback|data|samples)\b|\bdata\s+collection\b|\b(?:export|upload)\b(?:\s+\w+){0,2}\s+samples\b|\btelemetry\b/i,
  },
  {
    label: "training/fine-tune",
    pattern: /\bfine[- ]?tune\b|\btrain(?:ing)?(?:\s+\w+){0,2}\s+(?:model|export)\b|\blora\b/i,
  },
  { label: "minus/undo", pattern: /\b(?:minus|undo)\b/i },
];

export const FORBIDDEN_PRIVATE_URL_SCHEMES: readonly string[] = [
  ["app", "-prefs:"].join(""),
  ["pre", "fs:"].join(""),
];

export function makeSandboxSubdir(prefix: string): string {
  const sanitized = prefix.replace(/[^a-zA-Z0-9_-]/g, "-").slice(0, 40);
  return `unpolar-e2e-${sanitized}-${randomUUID().slice(0, 8)}`;
}

export function buildIosLaunchArguments(options: IosLaunchOptions): readonly string[] {
  const language = options.language ?? "en";
  const args: string[] = [
    "-AppleLanguages",
    `(${language})`,
    "--unpolar-fixture-mode",
    `--unpolar-app-group-sandbox-subdir=${options.sandboxSubdir}`,
    "--unpolar-fixture-model-readiness=ready",
  ];

  if (options.useTwoSiteFixtureCatalog === true) {
    const encodedCatalog = Buffer.from(JSON.stringify(TWO_SITE_FIXTURE_CATALOG), "utf8").toString(
      "base64",
    );
    args.push(`--unpolar-fixture-catalog-base64=${encodedCatalog}`);
    args.push(
      `--unpolar-fixture-safari-access=${options.safariAccess ?? "alpha:granted,beta:granted"}`,
    );
  } else if (options.safariAccess !== undefined) {
    args.push(`--unpolar-fixture-safari-access=${options.safariAccess}`);
  }

  if (options.acceptConsent === true) {
    args.push("--unpolar-fixture-accept-consent");
  }

  if (options.cleanupOnDone === true) {
    args.push("--unpolar-fixture-cleanup-on-done");
  }

  if (options.seedTuningStats === true) {
    args.push("--unpolar-fixture-seed-tuning-stats");
  }

  if (options.macosSafariStates !== undefined && options.macosSafariStates.trim().length > 0) {
    args.push(`--unpolar-fixture-macos-safari-states=${options.macosSafariStates.trim()}`);
  }

  return args;
}

const INTERACTIVE_CONTROL_ROLE_RE =
  /^\s*#\S+\s+(?:button|switch|checkbox|textbox|radio|tab|link|menuitem|slider|spinbutton|combobox)\b/i;

export function extractInteractiveControlLines(treeText: string): readonly string[] {
  return treeText
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => INTERACTIVE_CONTROL_ROLE_RE.test(line));
}

export function findForbiddenTokens(
  visibleTexts: readonly string[],
  forbiddenTokens: readonly string[],
): readonly string[] {
  const hits: string[] = [];
  for (const raw of visibleTexts) {
    const lowered = raw.toLowerCase();
    for (const token of forbiddenTokens) {
      if (lowered.includes(token.toLowerCase())) {
        hits.push(`${token} (in "${raw.slice(0, 80)}")`);
      }
    }
  }
  return hits;
}

export function findForbiddenScopeControls(visibleTexts: readonly string[]): readonly string[] {
  const hits: string[] = [];
  for (const raw of visibleTexts) {
    for (const { label, pattern } of FORBIDDEN_R1_SCOPE_PATTERNS) {
      if (pattern.test(raw)) {
        hits.push(`${label} (in "${raw.slice(0, 80)}")`);
      }
    }
  }
  return hits;
}
