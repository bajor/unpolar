# Agent-Harness Safeguards and Local R1 Verification Guidance

This document records the Task `015` qualification of project-local agent-harness
safeguards (`PreToolUse` and `Stop` hooks, section 20.6), the read-only
`xcrun mcpbridge` availability and gap check, and the local R1 verification
commands that exist at this commit.

All project-local harness hooks delegate to one stdlib-only Python entry point,
`tools/repo/harness_hooks.py` (also exposed via `tools/repo harness-hook`), so
enforcement works consistently across harnesses without duplicating rules or
modifying any setting outside this repository.

## Harness Safeguard Qualification Record

Every configured harness hook file below is protected under `POL-01` in
`tools/repo/protected-paths.yaml` and `.github/CODEOWNERS`. Personal MCP,
authentication, capture, upload, and model-spend settings outside this
repository remain untouched.

| Harness | Verified Version | Project Hook Config | Pre-Tool (`B1` / `B3`) | End-of-Turn (`B2`) | Qualification Status |
|---|---|---|---|---|---|
| Claude Code | `2.1.311` | `.claude/settings.json` (preserves Entire CLI hooks) | Qualified (`PreToolUse` on `Bash`; exit `2` + stderr) | Qualified (`Stop`; exit `2` + stderr with `make check-fast` output) | **Qualified** (fixture `B1`–`B3` and fresh-session `@agent` `B4` observed blocking `git commit --no-verify`) |
| Antigravity CLI (`agy`) | `1.6.0` | `.agents/hooks.json` | Qualified (`PreToolUse` on `run_command`; exit `0` + JSON `decision: "deny"`) | Qualified (`Stop`; exit `0` + JSON `decision: "continue"` with `make check-fast` output) | **Qualified with caveat** (fixture `B1`–`B3` verified; `agy` fails open on non-zero exit so hook emits strict JSON and exits `0`; nested non-interactive `agy -p` timed out inside an outer `agy` session during `B4`) |
| Codex CLI | `codex-cli 0.167.0` | `.codex/hooks.json` | Configured (`PreToolUse` on `Bash`; exit `2` + stderr; `hooks` feature `stable`) | Configured (`Stop`; exit `2` + stderr with `make check-fast` output) | **Configured with recorded trust limitation** (fixture `B1`–`B3` verified; Codex skips project `.codex/hooks.json` until the owner trusts the repository in `~/.codex/config.toml` interactively, which Task `015` does not modify) |
| OpenCode | `v2.2.5` (`opencode-v2`) | None | Recorded limitation | Recorded limitation | **Recorded limitation** (not a passing safeguard): installed `opencode v2.2.5` exposes static `permission` rules and notification-only `session.idle`, with no project-local command hook mechanism to run `make check-fast` before `entire trail create` or block turn completion. Git hooks and GitHub Actions `ci-gate` remain authoritative |
| Pi | `0.73.1` | None | Recorded limitation | Recorded limitation | **Recorded limitation** (not a passing safeguard): `agent_end` / `turn_end` extensions cannot block turn completion, and TypeScript toolchain activation is deferred until task `019`. Git hooks and GitHub Actions `ci-gate` remain authoritative |
| Gemini CLI | `0.31.0` | None | Recorded limitation | Recorded limitation | **Recorded limitation** (not a passing safeguard): not an active configured R1 harness for `unpolar` (section 20.6); no `.gemini/settings.json` hook is installed. Git hooks and GitHub Actions `ci-gate` remain authoritative |

### Enforced Hook Rules (Section 20.6 and Task P14)

1. **Validation-bypass refusal (`B1`):** `PreToolUse` denies
   `git commit --no-verify`, `git commit -n` (including combined short flags),
   `git push --no-verify`, force pushes (`--force`, `-f`, `--force-with-lease`,
   `--force-if-includes`, `+<refspec>`), and changes to `core.hooksPath`
   (`git config`, `git -c`, `--config-env`, or `GIT_CONFIG*` env overrides)
   while permitting read-only queries such as `git config --get core.hooksPath`.
2. **End-of-turn fast-check gate (`B2`):** `Stop` executes `make check-fast`
   at the repository root and blocks turn completion with the failure output
   whenever `make check-fast` exits non-zero.
3. **Trail-creation safeguard (`B3`):** Because task `P14` recorded in
   [hooks-and-checks.md](hooks-and-checks.md#observed-entire-trail-create-hook-behavior)
   that `entire trail create` does not guarantee Git `pre-push` execution across
   all flows, `PreToolUse` intercepts `entire trail create`, executes
   `make check-fast`, denies trail creation on failure, and allows it only when
   `make check-fast` passes.

## Read-Only `xcrun mcpbridge` Availability and Gap Check

Probed read-only with active Xcode `26.6` (`Build 17F113`) via
`xcrun --find mcpbridge` and `xcrun mcpbridge run-agent --dry-run <agent>`
without altering personal MCP or harness configuration:

- **`xcrun mcpbridge` binary:** available under the active Xcode developer
  directory (`make preflight` verifies `xcrun --find mcpbridge`).
- **`claude`:** supported by `xcrun mcpbridge run-agent --dry-run claude`
  (resolves Xcode-managed `claude` binary, `MCP_XCODE_PID`, and an isolated
  Xcode-managed `CLAUDE_CONFIG_DIR`).
- **`codex`:** supported by `xcrun mcpbridge run-agent --dry-run codex`
  (resolves Xcode-managed `codex` binary, `MCP_XCODE_PID`, and an isolated
  Xcode-managed `CODEX_HOME`).
- **`gemini`:** recognized agent name in `mcpbridge`, but unavailable on this
  host (`ACPError: Agent binary not found` in Xcode agent configuration).
- **`opencode`, `agy`, `pi`:** unsupported by `xcrun mcpbridge run-agent`
  (`Unknown agent`; supported list is `claude, claude-ext, codex, gemini, mock-agent`).
  Standard STDIO MCP bridging (`xcrun mcpbridge` without subcommands) remains
  available to MCP-capable harnesses without installing new integrations.

## Local R1 Verification Guidance (Existing Commands Only)

Run only commands that exist at the current commit. Later features extend this
list under protected-path review (`POL-01`, `ADR-0064`). Full-model
performance skill drafts are not R1 prerequisites.

| Command | Purpose |
|---|---|
| `make bootstrap` | Sync `.venv` from `uv.lock`, run preflight, and install untracked local Git hooks |
| `make preflight` | Qualify pinned portable and macOS Apple toolchain prerequisites |
| `make impact` | Show affected modules, dependency/root-set reasons, module checks, and always-run checks |
| `make module-check` | Dispatch language-specific checks for one module (`MODULE=<id> LANG=<lang>`) |
| `make check-fast` | Fast local validation (`GEN-01`, `OWN-01`, `SKL-01`, `DOCS-01`, `OSS-01`, `TEST-01`, `HYG-01`) |
| `make check-fast-staged` | Staged pre-commit checks matching `.githooks/pre-commit` |
| `make check-docs` | Validate Markdown links, `#anchor` fragments, `REQ-*` IDs, specs, and diagrams |
| `make check-agents-catalog` | Verify every `AGENTS.md` rule appears once in `docs/agents-rules-catalog.yaml` |
| `make check-hooks-and-ci` | Verify `.githooks/*` and `.github/workflows/*.yml` delegate checks to `make` targets |
| `make check-harness-safeguards` | Verify harness hook configs and confirm every command named in this guide exists (`A2`) |
| `make check-changelog` | Enforce `CHG-01` component changelog entries or `No-Behavior-Change` trailers |
| `make check-behavioral-coverage` | Enforce `BDD-01` changelog-to-test links and exact-commit native test runs |
| `make check-traceability` | Enforce `TRACE-01` REQ traceability and `TINV-01` test-inventory removal reporting |
| `make check-repo` | Maintained repository check (`CHG-01`, `BDD-01`, `TRACE-01`, `TINV-01`) |
| `make check-hygiene` | Run pinned `bajor/github-workflows` `HYG-01` secrets and repo-hygiene checks |
| `make check-workflows` | Validate GitHub Actions workflow YAML and `actionlint` |
| `make check-apple` | Run macOS/iOS Simulator builds, unit tests, and product audits on macOS |
| `make check-pre-push-apple` | Change-scoped macOS pre-push dispatcher (runs Swift, Apple, and model checks only when affected) |
| `make check-e2e` | Change-scoped local `pre-push` `npx e2e` suite (`SMK-02`, Stage `P` only; skipped when no app/E2E files changed) |
| `make check-e2e-ios` | Run local iOS `npx e2e` behavioral suite against `UnpolarIOS` (`SMK-02`) |
| `make check-ux-reports` | Run per-app `ios-app-ux` and `macos-app-ux` verification reports |
| `make check-r1-performance` | Validate `PERF-03` memory ledger and `PERF-09` R1 performance history |
| `make check-perf-reports` | Advisory `PERF-12` check verifying `unpolar-performance` covers `HEAD` |
| `make check` | Local pre-push gate (portable checks, `CHG-01`, `BDD-01`, `HYG-01`, workflows, and change-scoped Apple/Swift/model checks on macOS) |
| `make policy-gate` | Preview `POL-01` protected-path matches against `origin/main` |

Direct `tools/repo` entry points used by these checks and hooks:

- `tools/repo harness-hook` (`pre-tool` / `stop` safeguard handler)
- `tools/repo check-harness-safeguards` (static harness config and guidance check)
- `tools/repo affected` (and its `tools/repo changed-files` alias for changed-file listing, Task `009`)
- `tools/repo module-check` (language-aware module-check dispatcher, Task `009`)
- `tools/repo policy-gate` (evaluate `tools/repo/protected-paths.yaml`)
- `tools/repo check-skills` and `tools/repo gen-skill-links` (`SKL-01` and `GEN-01` skill discovery)
- `tools/repo sync-architecture` (verify or refresh read-only `docs/architecture/`)
- `tools/repo check-changelog`, `tools/repo check-behavioral-coverage`, and `tools/repo check-traceability` (`CHG-01`, `BDD-01`, `TRACE-01`, and `TINV-01`)
- `tools/repo check-pre-push-apple` and `tools/repo check-e2e` (change-scoped macOS pre-push Apple/Swift/model and `SMK-02` E2E dispatchers)
