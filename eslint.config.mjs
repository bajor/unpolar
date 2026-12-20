// Explicit TypeScript lint configuration (LINT-01, TYPE-01, PURE-01, PERF-05, DEV-01; Tasks 010 & 019).
// Protected by POL-01 (tools/repo/protected-paths.yaml).

import js from "@eslint/js";
import functional from "eslint-plugin-functional";
import tseslint from "typescript-eslint";

const PERF_05_RESTRICTED_SYNTAX = [
  {
    selector: "CallExpression[callee.property.name='addEventListener'][arguments.0.value='scroll']",
    message: "PERF-05: Use IntersectionObserver instead of scroll listeners on hot paths.",
  },
  {
    selector: "AssignmentExpression[left.property.name='onscroll']",
    message: "PERF-05: Use IntersectionObserver instead of onscroll handlers on hot paths.",
  },
  {
    selector: "CallExpression[callee.property.name='sendNativeMessage']",
    message: "PERF-05: sendNativeMessage is allowed only inside the batching module.",
  },
  {
    selector: "CallExpression[callee.name='setInterval']",
    message: "PERF-05: Polling timers (setInterval) are forbidden in the Safari extension.",
  },
  {
    selector: "CallExpression[callee.property.name='setInterval']",
    message: "PERF-05: Polling timers (setInterval) are forbidden in the Safari extension.",
  },
  {
    selector:
      "VariableDeclarator[id.name=/cache/i][init.type='NewExpression'][init.callee.name=/^(?:Map|Set)$/]",
    message: "PERF-05: Unbounded cache collections (Map/Set) are forbidden; use a bounded cache.",
  },
  {
    selector: "MemberExpression[object.name='navigator'][property.name='deviceMemory']",
    message: "DEV-01: Device memory checks (deviceMemory) are forbidden outside perf/.",
  },
  {
    selector: "MemberExpression[object.name='navigator'][property.name='hardwareConcurrency']",
    message: "DEV-01: Hardware probes (navigator.hardwareConcurrency) are forbidden outside perf/.",
  },
  {
    selector: "MemberExpression[object.name='navigator'][property.name='userAgentData']",
    message: "DEV-01: Device-model probes (navigator.userAgentData) are forbidden outside perf/.",
  },
];

function storageAreaSelectors(area, message) {
  return [
    {
      selector: `MemberExpression[object.type='MemberExpression'][object.property.name='storage'][property.name='${area}']`,
      message,
    },
    {
      selector: `MemberExpression[object.type='MemberExpression'][object.property.name='storage'][computed=true][property.value='${area}']`,
      message,
    },
    {
      selector: `VariableDeclarator[init.type='MemberExpression'][init.property.name='storage'] > ObjectPattern > Property[key.name='${area}']`,
      message,
    },
    {
      selector: `VariableDeclarator[init.type='MemberExpression'][init.property.name='storage'] > ObjectPattern > Property[key.value='${area}']`,
      message,
    },
  ];
}

const ALWAYS_FORBIDDEN_STORAGE_SYNTAX = [
  {
    selector: "MemberExpression[property.name='localStorage']",
    message: "STORAGE-01: localStorage is forbidden in extension and site adapters.",
  },
  {
    selector: "MemberExpression[computed=true][property.value='localStorage']",
    message: "STORAGE-01: localStorage is forbidden in extension and site adapters.",
  },
  {
    selector: "MemberExpression[property.name='sessionStorage']",
    message: "STORAGE-01: sessionStorage is forbidden in extension and site adapters.",
  },
  {
    selector: "MemberExpression[computed=true][property.value='sessionStorage']",
    message: "STORAGE-01: sessionStorage is forbidden in extension and site adapters.",
  },
  ...storageAreaSelectors(
    "local",
    "STORAGE-01: browser.storage.local is forbidden in extension and site adapters.",
  ),
  ...storageAreaSelectors(
    "sync",
    "STORAGE-01: browser.storage.sync is forbidden in extension and site adapters.",
  ),
];

const SESSION_STORAGE_SYNTAX = storageAreaSelectors(
  "session",
  "STORAGE-01: browser.storage.session is allowed only in the dedicated trusted-background reveal-LRU module (platform/web-extension/src/background/revealLru.ts).",
);

const STORAGE_RESTRICTED_GLOBALS = [
  {
    name: "localStorage",
    message: "STORAGE-01: localStorage is forbidden in extension and site adapters.",
  },
  {
    name: "sessionStorage",
    message: "STORAGE-01: sessionStorage is forbidden in extension and site adapters.",
  },
];

const PURE_01_RESTRICTED_GLOBALS = [
  { name: "window", message: "PURE-01: DOM globals are forbidden in pure targets." },
  { name: "document", message: "PURE-01: DOM globals are forbidden in pure targets." },
  { name: "fetch", message: "PURE-01: Network IO is forbidden in pure targets." },
  { name: "localStorage", message: "PURE-01: Ambient storage is forbidden in pure targets." },
  { name: "sessionStorage", message: "PURE-01: Ambient storage is forbidden in pure targets." },
  { name: "browser", message: "PURE-01: Extension runtime globals are forbidden in pure targets." },
  { name: "chrome", message: "PURE-01: Extension runtime globals are forbidden in pure targets." },
  { name: "setTimeout", message: "PURE-01: Timers are forbidden in pure targets." },
  { name: "setInterval", message: "PURE-01: Timers are forbidden in pure targets." },
];

const PURE_01_RESTRICTED_SYNTAX = [
  {
    selector: "NewExpression[callee.name='Date']",
    message: "PURE-01: Ambient clock reads (new Date) are forbidden in pure targets.",
  },
  {
    selector: "CallExpression[callee.object.name='Date'][callee.property.name='now']",
    message: "PURE-01: Ambient clock reads (Date.now) are forbidden in pure targets.",
  },
  {
    selector: "CallExpression[callee.object.name='Math'][callee.property.name='random']",
    message: "PURE-01: Ambient randomness (Math.random) is forbidden in pure targets.",
  },
  {
    selector: "CallExpression[callee.object.name='crypto'][callee.property.name='randomUUID']",
    message: "PURE-01: Ambient UUID generation (crypto.randomUUID) is forbidden in pure targets.",
  },
  {
    selector: "ImportExpression",
    message: "PURE-01: Dynamic import() is forbidden in pure targets.",
  },
];

const BASE_RESTRICTED_SYNTAX = [
  ...PERF_05_RESTRICTED_SYNTAX,
  ...ALWAYS_FORBIDDEN_STORAGE_SYNTAX,
  ...SESSION_STORAGE_SYNTAX,
];

export default tseslint.config(
  {
    ignores: [
      "**/dist/**",
      "**/build/**",
      "node_modules/**",
      "docs/**",
      ".agents/**",
      ".build/**",
      ".venv/**",
    ],
  },
  js.configs.recommended,
  {
    files: ["**/*.{ts,tsx,mts,cts}"],
    extends: [...tseslint.configs.strictTypeChecked],
    linterOptions: {
      noInlineConfig: true,
      reportUnusedDisableDirectives: "error",
    },
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "no-restricted-globals": ["error", ...STORAGE_RESTRICTED_GLOBALS],
      "no-restricted-syntax": ["error", ...BASE_RESTRICTED_SYNTAX],
      "@typescript-eslint/ban-ts-comment": [
        "error",
        {
          "ts-expect-error": true,
          "ts-ignore": true,
          "ts-nocheck": true,
        },
      ],
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/consistent-type-imports": [
        "error",
        { prefer: "type-imports", fixStyle: "inline-type-imports" },
      ],
    },
  },
  {
    files: ["**/*.{js,mjs,cjs}"],
    linterOptions: {
      noInlineConfig: true,
      reportUnusedDisableDirectives: "error",
    },
    languageOptions: {
      ecmaVersion: 2023,
      sourceType: "module",
      globals: {
        Buffer: "readonly",
        console: "readonly",
        process: "readonly",
        URL: "readonly",
      },
    },
    rules: {
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "no-restricted-globals": ["error", ...STORAGE_RESTRICTED_GLOBALS],
      "no-restricted-syntax": ["error", ...BASE_RESTRICTED_SYNTAX],
    },
  },
  {
    files: ["platform/web-extension/src/background/revealLru.ts"],
    rules: {
      "no-restricted-syntax": [
        "error",
        ...PERF_05_RESTRICTED_SYNTAX,
        ...ALWAYS_FORBIDDEN_STORAGE_SYNTAX,
      ],
    },
  },
  {
    files: ["**/batch*.{ts,tsx,js,mjs,cjs}", "**/batching/**/*.{ts,tsx,js,mjs,cjs}"],
    rules: {
      "no-restricted-syntax": [
        "error",
        ...BASE_RESTRICTED_SYNTAX.filter((rule) => !rule.selector.includes("sendNativeMessage")),
      ],
    },
  },
  {
    files: ["perf/**/*.{ts,tsx,js,mjs,cjs}"],
    rules: {
      "no-restricted-syntax": [
        "error",
        ...BASE_RESTRICTED_SYNTAX.filter((rule) => !rule.message.startsWith("DEV-01:")),
      ],
    },
  },
  {
    files: [
      "shared/contracts/ts/src/**/*.{ts,tsx}",
      "features/*/ts/src/{Domain,Application}/**/*.{ts,tsx}",
    ],
    plugins: {
      functional,
    },
    rules: {
      "no-restricted-globals": ["error", ...PURE_01_RESTRICTED_GLOBALS],
      "no-restricted-syntax": ["error", ...BASE_RESTRICTED_SYNTAX, ...PURE_01_RESTRICTED_SYNTAX],
      "functional/immutable-data": "error",
      "functional/no-let": "error",
      "functional/no-classes": "error",
      "functional/no-this-expressions": "error",
    },
  },
);
