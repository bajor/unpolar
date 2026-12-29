import { defineConfig } from "vitest/config";

export default defineConfig({
  root: import.meta.dirname,
  test: {
    environment: "node",
    include: [
      "shared/contracts/ts/test/**/*.test.ts",
      "features/content-filtering/ts/test/**/*.test.ts",
      "platform/web-extension/test/**/*.test.ts",
    ],
    passWithNoTests: false,
  },
});
