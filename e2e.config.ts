import type { E2EConfig } from "e2e";
import { desktop } from "@e2e-dev/desktop";
import { mobile } from "@e2e-dev/mobile";
import { buildMacosLaunchArgumentsFromEnv, MACOS_BUNDLE_ID } from "./tests/e2e/helpers/macosLaunch";

const iosDevice = process.env["UNPOLAR_E2E_IOS_DEVICE"]?.trim() || undefined;
const iosAppPath = process.env["UNPOLAR_E2E_IOS_APP_PATH"]?.trim() || "build/e2e/ios/Unpolar.app";
const macosAppPath =
  process.env["UNPOLAR_E2E_MACOS_APP_PATH"]?.trim() || "build/e2e/macos/Unpolar.app";
const macosLaunchArguments = buildMacosLaunchArgumentsFromEnv(process.env);
const cacheDir = process.env["E2E_CACHE_DIR"]?.trim() || ".e2e/cache";

export default {
  projectId: "unpolar-e2e",
  tests: ["tests/e2e/ios/**/*.e2e.ts", "tests/e2e/macos/**/*.e2e.ts"],
  output: ".e2e",
  workers: 1,
  retries: 0,
  timeout: 180_000,
  launchTimeout: 120_000,
  actionTimeout: 30_000,
  assertionTimeout: 15_000,
  trace: "retain-on-failure",
  video: "off",
  cache: {
    mode: "read-write",
    dir: cacheDir,
  },
  targets: [
    {
      name: "ios",
      engine: mobile({
        platform: "ios",
        device: iosDevice,
      }),
      app: {
        bundleId: "app.unpolar.ios",
        appPath: iosAppPath,
      },
    },
    {
      name: "macos",
      engine: desktop({
        maxDepth: 32,
      }),
      app: {
        bundleId: MACOS_BUNDLE_ID,
        appPath: macosAppPath,
        launchArguments: [...macosLaunchArguments],
      },
    },
  ],
} satisfies E2EConfig;
