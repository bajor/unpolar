// Explicit TypeScript lint configuration (LINT-01, PURE-01, PERF-05, DEV-01; Task 010).
// Protected by POL-01 (tools/repo/protected-paths.yaml).
// Activated with locked npm packages (`eslint`, `typescript-eslint`, `eslint-plugin-functional`, `prettier`) in Task 019.

const PERF_05_RESTRICTED_SYNTAX = [
  {
    selector:
      "CallExpression[callee.property.name='addEventListener'][arguments.0.value='scroll']",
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

const PURE_01_RESTRICTED_GLOBALS = [
  { name: "window", message: "PURE-01: DOM globals are forbidden in Domain/Application." },
  { name: "document", message: "PURE-01: DOM globals are forbidden in Domain/Application." },
  { name: "fetch", message: "PURE-01: Network IO is forbidden in Domain/Application." },
  { name: "localStorage", message: "PURE-01: Ambient storage is forbidden in Domain/Application." },
  { name: "sessionStorage", message: "PURE-01: Ambient storage is forbidden in Domain/Application." },
  { name: "browser", message: "PURE-01: Extension runtime globals are forbidden in Domain/Application." },
  { name: "chrome", message: "PURE-01: Extension runtime globals are forbidden in Domain/Application." },
];

export default [
  {
    ignores: ["**/dist/**", "**/build/**", "node_modules/**", "docs/**", ".agents/**"],
  },
  {
    files: ["**/*.{ts,tsx,js,mjs,cjs}"],
    linterOptions: {
      noInlineConfig: true,
      reportUnusedDisableDirectives: "error",
    },
    rules: {
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "no-restricted-syntax": ["error", ...PERF_05_RESTRICTED_SYNTAX],
    },
  },
  {
    files: ["**/batch*.{ts,tsx,js,mjs,cjs}", "**/batching/**/*.{ts,tsx,js,mjs,cjs}"],
    rules: {
      "no-restricted-syntax": [
        "error",
        ...PERF_05_RESTRICTED_SYNTAX.filter(
          (rule) => !rule.selector.includes("sendNativeMessage"),
        ),
      ],
    },
  },
  {
    files: ["perf/**/*.{ts,tsx,js,mjs,cjs}"],
    rules: {
      "no-restricted-syntax": [
        "error",
        ...PERF_05_RESTRICTED_SYNTAX.filter((rule) => !rule.message.startsWith("DEV-01:")),
      ],
    },
  },
  {
    files: ["features/*/ts/src/{Domain,Application}/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-globals": ["error", ...PURE_01_RESTRICTED_GLOBALS],
    },
  },
];
