/**
 * Maintained PostCSS AST extractor for STYLE-01 `make visual-check` (Task P11).
 * Parses one or more CSS files with pinned `postcss` and emits structured JSON
 * declarations or exact parse-error diagnostics (B3).
 */

import fs from "node:fs";
import path from "node:path";
import process from "node:process";

import postcss from "postcss";

function parseCondition(node) {
  const parts = [];
  let current = node.parent;
  while (current !== undefined && current !== null && current.type !== "root") {
    if (current.type === "atrule") {
      const compactParams = current.params.replace(/\s+/g, "");
      parts.unshift(`@${current.name.toLowerCase()}${compactParams}`);
    }
    current = current.parent;
  }
  return parts.join(" > ");
}

function inspectCssFile(absPath, relLabel) {
  const text = fs.readFileSync(absPath, "utf8");
  let root;
  try {
    root = postcss.parse(text, { from: relLabel });
  } catch (err) {
    return {
      file: relLabel,
      parse_error: {
        line: typeof err?.line === "number" ? err.line : 1,
        message: typeof err?.reason === "string" ? err.reason : String(err),
      },
      declarations: [],
    };
  }

  const declarations = [];
  root.walkAtRules((atRule) => {
    if (atRule.name.toLowerCase() !== "import") {
      return;
    }
    declarations.push({
      selector: "",
      prop: "@import",
      value: atRule.params.trim(),
      line: atRule.source?.start?.line ?? 1,
      condition: parseCondition(atRule),
    });
  });
  root.walkDecls((decl) => {
    const parent = decl.parent;
    const selector =
      parent?.type === "rule"
        ? parent.selector.trim()
        : parent?.type === "atrule"
          ? `@${parent.name.toLowerCase()}`
          : "";
    declarations.push({
      selector,
      prop: decl.prop.trim(),
      value: decl.value.trim(),
      line: decl.source?.start?.line ?? 1,
      condition: parseCondition(decl),
    });
  });

  return {
    file: relLabel,
    parse_error: null,
    declarations,
  };
}

function main() {
  const args = process.argv.slice(2);
  let rootDir = process.cwd();
  const files = [];
  for (let i = 0; i < args.length; i += 1) {
    const arg = args[i];
    const next = args[i + 1];
    if (arg === "--root" && next !== undefined) {
      rootDir = path.resolve(next);
      i += 1;
    } else {
      files.push(arg);
    }
  }

  const results = files.map((relPath) => {
    const absPath = path.isAbsolute(relPath) ? relPath : path.resolve(rootDir, relPath);
    const label = path.relative(rootDir, absPath).split(path.sep).join("/");
    return inspectCssFile(absPath, label);
  });

  process.stdout.write(`${JSON.stringify({ parser: "postcss", files: results })}\n`);
}

main();
