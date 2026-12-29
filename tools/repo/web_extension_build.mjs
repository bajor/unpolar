/**
 * Deterministic Safari Web Extension bundler, CSS parser check (postcss),
 * and PERF-04 metafile size reporter (Task 019).
 */

import fs from "node:fs";
import path from "node:path";
import process from "node:process";

import * as esbuild from "esbuild";
import postcss from "postcss";

const ENTRY_SPECS = [
  { name: "background.js", source: "platform/web-extension/src/background/index.ts" },
  { name: "popup.js", source: "platform/web-extension/src/popup/index.ts" },
  { name: "content.js", source: "platform/web-extension/src/content/index.ts" },
];

const FIXTURE_CANARY_ENTRY = {
  name: "fixture-canary.js",
  source: "platform/web-extension/test/fixtures/fixtureCanary.ts",
};
const FIXTURE_MANIFEST_SRC = "platform/web-extension/test/fixtures/manifest.fixture.json";

const STATIC_ASSETS = [
  { src: "platform/web-extension/manifest.json", dst: "manifest.json" },
  { src: "platform/web-extension/static/popup.html", dst: "popup.html" },
  { src: "shared/tokens/css/tokens.css", dst: "tokens.css" },
  { src: "platform/web-extension/static/popup.css", dst: "popup.css" },
  {
    src: "platform/web-extension/static/_locales/en/messages.json",
    dst: "_locales/en/messages.json",
  },
  {
    src: "platform/web-extension/static/_locales/pl/messages.json",
    dst: "_locales/pl/messages.json",
  },
  { src: "platform/web-extension/static/icons/icon-16.png", dst: "icons/icon-16.png" },
  { src: "platform/web-extension/static/icons/icon-32.png", dst: "icons/icon-32.png" },
  { src: "platform/web-extension/static/icons/icon-48.png", dst: "icons/icon-48.png" },
  { src: "platform/web-extension/static/icons/icon-96.png", dst: "icons/icon-96.png" },
  { src: "platform/web-extension/static/icons/icon-128.png", dst: "icons/icon-128.png" },
];

function parseArgs(argv) {
  const opts = {
    root: process.cwd(),
    outDir: "platform/web-extension/dist",
    fixtureOutDir: null,
    reportDir: "build/web-extension",
    capsJson: null,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    const next = argv[i + 1];
    if (arg === "--root" && next !== undefined) {
      opts.root = path.resolve(next);
      i += 1;
    } else if (arg === "--out-dir" && next !== undefined) {
      opts.outDir = next;
      i += 1;
    } else if (arg === "--fixture-out-dir" && next !== undefined) {
      opts.fixtureOutDir = next;
      i += 1;
    } else if (arg === "--report-dir" && next !== undefined) {
      opts.reportDir = next;
      i += 1;
    } else if (arg === "--caps-json" && next !== undefined) {
      opts.capsJson = next;
      i += 1;
    } else {
      throw new Error(`Unknown argument: ${arg}`);
    }
  }
  return opts;
}

function canonicalize(value) {
  if (Array.isArray(value)) {
    return value.map(canonicalize);
  }
  if (value !== null && typeof value === "object") {
    const out = {};
    for (const key of Object.keys(value).sort()) {
      out[key] = canonicalize(value[key]);
    }
    return out;
  }
  return value;
}

function toPosix(relPath) {
  return relPath.split(path.sep).join("/");
}

function normalizeMetafilePaths(metafile, outDirAbs, rootAbs) {
  const outPrefix = toPosix(path.relative(rootAbs, outDirAbs));
  const normalizeOutputKey = (rawKey) => {
    const posixKey = toPosix(rawKey);
    if (outPrefix.length > 0 && posixKey.startsWith(`${outPrefix}/`)) {
      return posixKey.slice(outPrefix.length + 1);
    }
    return path.posix.basename(posixKey);
  };

  return canonicalize({
    inputs: Object.fromEntries(
      Object.entries(metafile.inputs).map(([key, info]) => [toPosix(key), info]),
    ),
    outputs: Object.fromEntries(
      Object.entries(metafile.outputs).map(([key, info]) => [normalizeOutputKey(key), info]),
    ),
  });
}

function validateExtensionCss(cssPath) {
  const cssText = fs.readFileSync(cssPath, "utf8");
  const root = postcss.parse(cssText, { from: "popup.css" });
  let declarationCount = 0;
  root.walkDecls(() => {
    declarationCount += 1;
  });
  if (declarationCount === 0) {
    throw new Error("PERF-04/STYLE-01: popup.css contains zero CSS declarations.");
  }
}

const SITE_CATALOG_REL = "shared/contracts/sites/catalog.json";
const VIRTUAL_SITE_PREFIX = "unpolar-site-entry:";
const SITE_ID_RE = /^[a-z][a-z0-9-]{0,31}$/;

function loadCatalogSiteIds(rootAbs) {
  const catalogPath = path.join(rootAbs, SITE_CATALOG_REL);
  if (!fs.existsSync(catalogPath)) return [];
  const doc = JSON.parse(fs.readFileSync(catalogPath, "utf8"));
  if (doc === null || typeof doc !== "object" || !Array.isArray(doc.sites)) return [];
  const ids = [];
  for (const entry of doc.sites) {
    if (entry !== null && typeof entry === "object" && typeof entry.siteId === "string") {
      if (!SITE_ID_RE.test(entry.siteId)) {
        throw new Error(`SITE-01: invalid siteId '${entry.siteId}' in ${SITE_CATALOG_REL}`);
      }
      ids.push(entry.siteId);
    }
  }
  return ids;
}

function createVirtualSiteEntryPlugin(rootAbs, mode = "production") {
  const entryHelper =
    mode === "fixture"
      ? "./platform/web-extension/src/content/fixtureSiteEntry.ts"
      : "./platform/web-extension/src/content/siteEntry.ts";
  const bootstrapFn =
    mode === "fixture" ? "bootstrapFixtureSiteContentScript" : "bootstrapBundledSiteContentScript";
  return {
    name: `unpolar-site-entry-${mode}`,
    setup(build) {
      build.onResolve({ filter: /^unpolar-site-entry:/ }, (args) => ({
        path: args.path.slice(VIRTUAL_SITE_PREFIX.length),
        namespace: "unpolar-site-entry",
      }));
      build.onLoad({ filter: /.*/, namespace: "unpolar-site-entry" }, (args) => {
        const siteId = args.path;
        return {
          resolveDir: rootAbs,
          loader: "ts",
          contents: [
            `import * as siteModule from "@unpolar/sites/plugins/${siteId}";`,
            `import { ${bootstrapFn} } from "${entryHelper}";`,
            `${bootstrapFn}(siteModule);`,
            "",
          ].join("\n"),
        };
      });
    },
  };
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const rootAbs = path.resolve(opts.root);
  const outDirAbs = path.resolve(rootAbs, opts.outDir);
  const reportDirAbs = path.resolve(rootAbs, opts.reportDir);

  fs.rmSync(outDirAbs, { recursive: true, force: true });
  fs.mkdirSync(outDirAbs, { recursive: true });
  fs.mkdirSync(reportDirAbs, { recursive: true });

  const catalogSiteIds = loadCatalogSiteIds(rootAbs);
  const siteEntrySpecs = catalogSiteIds.map((siteId) => ({
    name: `content-${siteId}.js`,
    source: `${VIRTUAL_SITE_PREFIX}${siteId}`,
    reportSource: `@unpolar/sites/plugins/${siteId}`,
  }));
  const allEntrySpecs = [
    ...ENTRY_SPECS.map((spec) => ({ ...spec, reportSource: spec.source })),
    ...siteEntrySpecs,
  ];

  const result = await esbuild.build({
    absWorkingDir: rootAbs,
    entryPoints: allEntrySpecs.map((spec) => ({
      in: spec.source,
      out: spec.name.replace(/\.js$/, ""),
    })),
    outdir: outDirAbs,
    bundle: true,
    minify: true,
    format: "iife",
    platform: "browser",
    target: ["safari17"],
    charset: "utf8",
    legalComments: "none",
    sourcemap: false,
    metafile: true,
    plugins: [createVirtualSiteEntryPlugin(rootAbs)],
    alias: {
      "@unpolar/content-filtering/Composition": path.join(
        rootAbs,
        "features/content-filtering/ts/src/Composition/index.ts",
      ),
      "@unpolar/shared-contracts": path.join(rootAbs, "shared/contracts/ts/src/index.ts"),
    },
  });

  for (const asset of STATIC_ASSETS) {
    const srcAbs = path.join(rootAbs, asset.src);
    const dstAbs = path.join(outDirAbs, asset.dst);
    fs.mkdirSync(path.dirname(dstAbs), { recursive: true });
    fs.copyFileSync(srcAbs, dstAbs);
  }

  validateExtensionCss(path.join(outDirAbs, "tokens.css"));
  validateExtensionCss(path.join(outDirAbs, "popup.css"));

  const normalizedMeta = normalizeMetafilePaths(result.metafile, outDirAbs, rootAbs);
  const caps = opts.capsJson !== null ? JSON.parse(opts.capsJson) : null;

  const entrySizes = {};
  let totalScriptBytes = 0;
  const capErrors = [];
  for (const spec of allEntrySpecs) {
    const bytes = normalizedMeta.outputs[spec.name].bytes;
    totalScriptBytes += bytes;
    const capBytes = caps !== null && typeof caps[spec.name] === "number" ? caps[spec.name] : null;
    entrySizes[spec.name] = {
      bytes,
      cap_bytes: capBytes,
      entry_point: spec.reportSource,
    };
    if (capBytes !== null && bytes > capBytes) {
      capErrors.push(
        `PERF-04: extension entry '${spec.name}' is ${String(bytes)} bytes, exceeding cap of ${String(capBytes)} bytes`,
      );
    }
  }

  const resources = fs
    .readdirSync(outDirAbs, { recursive: true })
    .map((entry) => toPosix(String(entry)))
    .filter((rel) => fs.statSync(path.join(outDirAbs, rel)).isFile())
    .sort();
  const sizeReport = canonicalize({
    schema: 1,
    bundler: `esbuild@${esbuild.version}`,
    css_parser: "postcss",
    site_catalog_state: catalogSiteIds.length === 0 ? "empty" : "configured",
    catalog_sites: catalogSiteIds,
    entries: entrySizes,
    total_script_bytes: totalScriptBytes,
    resources,
  });

  fs.writeFileSync(
    path.join(reportDirAbs, "metafile.json"),
    `${JSON.stringify(normalizedMeta, null, 2)}\n`,
    "utf8",
  );
  fs.writeFileSync(
    path.join(reportDirAbs, "size-report.json"),
    `${JSON.stringify(sizeReport, null, 2)}\n`,
    "utf8",
  );

  if (opts.fixtureOutDir !== null) {
    const fixtureOutDirAbs = path.resolve(rootAbs, opts.fixtureOutDir);
    const siteScriptNames = new Set(siteEntrySpecs.map((spec) => spec.name));
    fs.rmSync(fixtureOutDirAbs, { recursive: true, force: true });
    fs.mkdirSync(fixtureOutDirAbs, { recursive: true });
    for (const rel of resources) {
      if (siteScriptNames.has(rel)) continue;
      const srcAbs = path.join(outDirAbs, rel);
      const dstAbs = path.join(fixtureOutDirAbs, rel);
      fs.mkdirSync(path.dirname(dstAbs), { recursive: true });
      fs.copyFileSync(srcAbs, dstAbs);
    }
    const prodManifest = JSON.parse(fs.readFileSync(path.join(outDirAbs, "manifest.json"), "utf8"));
    const fixtureOverlay = JSON.parse(
      fs.readFileSync(path.join(rootAbs, FIXTURE_MANIFEST_SRC), "utf8"),
    );
    const fixtureSiteScripts = catalogSiteIds.map((siteId) => ({
      matches: [`http://127.0.0.1/fixture-045a/${siteId}/*`],
      js: [`content-${siteId}.js`],
      run_at: "document_idle",
    }));
    const mergedFixtureManifest = {
      ...prodManifest,
      ...fixtureOverlay,
      content_scripts: [...(fixtureOverlay.content_scripts ?? []), ...fixtureSiteScripts],
    };
    fs.writeFileSync(
      path.join(fixtureOutDirAbs, "manifest.json"),
      `${JSON.stringify(mergedFixtureManifest, null, 2)}\n`,
      "utf8",
    );
    const fixtureEntriesResult = await esbuild.build({
      absWorkingDir: rootAbs,
      entryPoints: [
        {
          in: "platform/web-extension/src/content/fixtureBridgeProbe.ts",
          out: "content",
        },
        {
          in: "platform/web-extension/src/background/fixtureLifecycleBackground.ts",
          out: "background",
        },
        {
          in: "platform/web-extension/src/popup/fixtureLifecyclePopup.ts",
          out: "popup",
        },
        ...siteEntrySpecs.map((spec) => ({
          in: spec.source,
          out: spec.name.replace(/\.js$/, ""),
        })),
      ],
      outdir: fixtureOutDirAbs,
      bundle: true,
      minify: true,
      format: "iife",
      platform: "browser",
      target: ["safari17"],
      charset: "utf8",
      legalComments: "none",
      sourcemap: false,
      metafile: true,
      plugins: [createVirtualSiteEntryPlugin(rootAbs, "fixture")],
      alias: {
        "@unpolar/shared-contracts": path.join(rootAbs, "shared/contracts/ts/src/index.ts"),
        "@unpolar/content-filtering/Composition": path.join(
          rootAbs,
          "features/content-filtering/ts/src/Composition/index.ts",
        ),
      },
    });
    const fixtureContentMeta = normalizeMetafilePaths(
      fixtureEntriesResult.metafile,
      fixtureOutDirAbs,
      rootAbs,
    );
    const fixtureContentBytes = fixtureContentMeta.outputs["content.js"].bytes;
    const fixturePopupBytes = fixtureContentMeta.outputs["popup.js"].bytes;
    const canaryResult = await esbuild.build({
      absWorkingDir: rootAbs,
      entryPoints: [
        {
          in: FIXTURE_CANARY_ENTRY.source,
          out: FIXTURE_CANARY_ENTRY.name.replace(/\.js$/, ""),
        },
      ],
      outdir: fixtureOutDirAbs,
      bundle: true,
      minify: true,
      format: "iife",
      platform: "browser",
      target: ["safari17"],
      charset: "utf8",
      legalComments: "none",
      sourcemap: false,
      metafile: true,
    });
    const canaryMeta = normalizeMetafilePaths(canaryResult.metafile, fixtureOutDirAbs, rootAbs);
    const canaryBytes = canaryMeta.outputs[FIXTURE_CANARY_ENTRY.name].bytes;
    // ponytail: Debug fixture background.js includes Task 023 qualification probes and is excluded from
    // Release dist/; only production dist/background.js is gated by the 32 KiB PERF-04 cap.
    const contentCap =
      caps !== null && typeof caps["content.js"] === "number" ? caps["content.js"] : null;
    if (contentCap !== null && fixtureContentBytes > contentCap) {
      capErrors.push(
        `PERF-04: fixture extension entry 'content.js' is ${String(fixtureContentBytes)} bytes, exceeding cap of ${String(contentCap)} bytes`,
      );
    }
    const popupCap =
      caps !== null && typeof caps["popup.js"] === "number" ? caps["popup.js"] : null;
    if (popupCap !== null && fixturePopupBytes > popupCap) {
      capErrors.push(
        `PERF-04: fixture extension entry 'popup.js' is ${String(fixturePopupBytes)} bytes, exceeding cap of ${String(popupCap)} bytes`,
      );
    }
    if (contentCap !== null && canaryBytes > contentCap) {
      capErrors.push(
        `PERF-04: fixture extension entry '${FIXTURE_CANARY_ENTRY.name}' is ${String(canaryBytes)} bytes, exceeding cap of ${String(contentCap)} bytes`,
      );
    }
  }

  if (capErrors.length > 0) {
    for (const err of capErrors) {
      console.error(err);
    }
    process.exit(1);
  }
}

main().catch((err) => {
  console.error(err instanceof Error ? err.message : String(err));
  process.exit(1);
});
