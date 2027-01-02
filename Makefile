SHELL := /bin/sh
UV ?= uv
REPO_PY := $(if $(wildcard .venv/bin/python),.venv/bin/python,$(UV) run --isolated --frozen --link-mode=copy --quiet python)
HOST_PY ?= python3
PRE_SYNC_PY := $(if $(wildcard .venv/bin/python),.venv/bin/python,$(HOST_PY))
STAGED ?= 0
BASE_SHA ?=
BEFORE_SHA ?=
EVENT_NAME ?=
REF_NAME ?=
COMMIT ?=
DEVICE_CLASS ?=
RECORDS ?=
PAYLOAD ?=
MODE ?=
LIVE_CI ?=
CHECK_COMMITTED_HISTORY ?=
ENFORCE_REGRESSIONS ?=
REQUIRE_EXPLORATORY ?=
HEAD_REF ?=
FORMAT ?=
MODULE ?=
MODULE_LANG ?=
PROP_BUDGET ?=
DRY_RUN ?= 0
REUSE_RESULTS ?=
RESULTS_DIR ?=
REGISTRY ?=
TARGET ?= all
SELECTOR ?=
IOS_DESTINATION ?=
MACOS_DESTINATION ?=
E2E_IOS_DEVICE ?=
E2E_CACHE_DIR ?=
XCRESULT_ROOT ?=
PROFILE ?= all
CACHE_DIR ?=
OUT_DIR ?=
IOS_APP ?=
MACOS_APP ?=
DERIVED_DATA ?=
CONFIGURATION ?= Release
PLATFORM ?= all
_EFFECTIVE_MODULE_LANG = $(if $(filter command line,$(origin LANG)),$(LANG),$(MODULE_LANG))
INSTALL_ACTIONLINT ?= 1
ARCH_SOURCE ?= ../unpolar-architecture
ARCH_REF ?= HEAD
SKILLS_SOURCE ?=
REF ?=
PERF_REPO ?= $(UNPOLAR_PERFORMANCE_REPO)
REPORT_COMMIT ?= HEAD
_IS_DARWIN := $(filter Darwin,$(shell (uname -s || /usr/bin/uname -s || /bin/uname -s) 2>/dev/null))
_SHOULD_OFFLOAD := $(if $(and $(_IS_DARWIN),$(strip $(UNPOLAR_LINUX_HOST)),$(if $(filter 1,$(UNPOLAR_LOCAL_ONLY)),,yes),$(if $(filter 1,$(STAGED)),,yes)),1,0)

export UNPOLAR_OFFLOAD_CMD = $(value CMD)

.PHONY: help bootstrap sync-ts sync-macos-tools preflight sync-architecture skills-sync gen-skill-links gen-acknowledgements gen-steps check-steps gen-arch-diagram check-arch-diagram gen-tokens check-tokens gen-sites check-sites check-pins check-pins-remote check-ai-instruction-urls check-ai-instruction-urls-live visual-check check-release generate-project fetch-models model-size-built check-models check-artifact check-conformance impact module-check-local module-check module-mutation-local module-mutation check-formal-canary-local check-formal-canary changed-files plan policy-gate ci-gate check-docs check-agents-catalog check-hooks-and-ci check-harness-safeguards check-source-quality check-web-extension check-ts-local check-ts check-graph check-licenses check-security check-privacy check-memory-ledger check-budgets check-fast-portable-local check-fast-portable check-fast-swift check-fast-staged check-swift check-changelog check-behavioral-coverage-local check-behavioral-coverage check-behavioral-evidence check-traceability check-repo check-hygiene check-workflows-local check-workflows device-lab-select check-device-lab check-r1-performance check-pre-push-perf check-perf-reports check-ux-reports check-visual-reports check-apple apple-test apple-smoke check-e2e-ios check-e2e-macos check-e2e check-fast check check-all-portable-local check-all-portable check-all-macos check-all test mac-preflight offload-check-host offload-fast-portable offload-ts offload-all-portable offload-cmd

help:
	@echo "Targets: bootstrap, sync-ts, sync-macos-tools, preflight, sync-architecture, skills-sync, gen-skill-links, gen-acknowledgements, gen-steps, check-steps, gen-arch-diagram, check-arch-diagram, gen-tokens, check-tokens, gen-sites, check-sites, check-pins, check-pins-remote, visual-check, check-release, generate-project, fetch-models, model-size-built, check-models, check-artifact, check-conformance, impact, module-check, module-mutation, check-formal-canary, changed-files, plan, policy-gate, ci-gate, check-docs, check-agents-catalog, check-hooks-and-ci, check-harness-safeguards, check-source-quality, check-web-extension, check-ts, check-graph, check-licenses, check-security, check-privacy, check-memory-ledger, check-budgets, check-fast, check-fast-portable, check-fast-swift, check-fast-staged, check-swift, check-changelog, check-behavioral-coverage, check-behavioral-evidence, check-traceability, check-repo, check-hygiene, check-workflows, device-lab-select, check-device-lab, check-r1-performance, check-pre-push-perf, check-perf-reports, check-ux-reports, check-visual-reports, check-apple, apple-test, apple-smoke, check-e2e-ios, check-e2e-macos, check-e2e, check, check-all-portable, check-all-macos, check-all, test, offload-check-host, offload-fast-portable, offload-ts, offload-all-portable, offload-cmd"

preflight:
	@if [ -x .venv/bin/python ]; then \
		.venv/bin/python tools/repo preflight; \
	else \
		set -e; \
		command -v $(HOST_PY) >/dev/null 2>&1 || { echo "BOOTSTRAP: missing required tool 'python3' (expected >=3.12.0,<3.15.0). Safe next step: install python3 and re-run 'make preflight'." >&2; exit 1; }; \
		$(HOST_PY) -m tools.repo.toolchain --root . --pre-sync --quiet && \
		$(UV) run --isolated --frozen --link-mode=copy --quiet python tools/repo preflight; \
	fi

sync-ts:
	@if [ -f package.json ]; then \
		pnpm install --frozen-lockfile; \
	fi

sync-macos-tools:
	@if [ "$$(uname -s)" = "Darwin" ]; then \
		missing=""; \
		command -v swiftlint >/dev/null 2>&1 || missing="$$missing swiftlint"; \
		command -v xcodegen >/dev/null 2>&1 || missing="$$missing xcodegen"; \
		if [ -n "$$missing" ]; then \
			HOMEBREW_NO_AUTO_UPDATE=1 brew install $$missing; \
		fi; \
	fi

bootstrap:
	@command -v $(PRE_SYNC_PY) >/dev/null 2>&1 || { echo "BOOTSTRAP: missing required tool 'python3' (expected >=3.12.0,<3.15.0). Safe next step: install python3 and re-run 'make bootstrap'." >&2; exit 1; }
	@$(PRE_SYNC_PY) -m tools.repo.toolchain --root . --pre-sync --quiet
	@$(UV) sync --frozen --no-install-project --link-mode=copy --quiet
	@if [ -f package.json ]; then pnpm install --frozen-lockfile --silent; fi
	@.venv/bin/python tools/repo preflight
	@.venv/bin/python tools/repo install-hooks

sync-architecture:
	@$(REPO_PY) tools/repo sync-architecture --source "$(ARCH_SOURCE)" --ref "$(ARCH_REF)"

skills-sync:
	@if [ -z "$(REF)" ]; then echo "skills-sync: REF=<commit> is required" >&2; exit 1; fi
	@if [ -n "$(SKILLS_SOURCE)" ]; then \
		$(REPO_PY) tools/repo skills-sync --ref "$(REF)" --source "$(SKILLS_SOURCE)"; \
	else \
		$(REPO_PY) tools/repo skills-sync --ref "$(REF)"; \
	fi

gen-skill-links:
	@$(REPO_PY) tools/repo gen-skill-links

gen-acknowledgements:
	@$(REPO_PY) tools/repo gen-acknowledgements

gen-steps:
	@set -- tools/repo gen-steps; \
	if [ -n "$(REGISTRY)" ]; then set -- "$$@" --registry "$(REGISTRY)"; fi; \
	$(REPO_PY) "$$@"

check-steps:
	@set -- tools/repo gen-steps --check; \
	if [ "$(STAGED)" = "1" ]; then set -- "$$@" --staged; fi; \
	if [ -n "$(REGISTRY)" ]; then set -- "$$@" --registry "$(REGISTRY)"; fi; \
	$(REPO_PY) "$$@"

gen-arch-diagram:
	@set -- tools/repo gen-arch-diagram; \
	if [ -n "$(REGISTRY)" ]; then set -- "$$@" --registry "$(REGISTRY)"; fi; \
	$(REPO_PY) "$$@"

check-arch-diagram:
	@set -- tools/repo gen-arch-diagram --check; \
	if [ -n "$(REGISTRY)" ]; then set -- "$$@" --registry "$(REGISTRY)"; fi; \
	$(REPO_PY) "$$@"

gen-tokens:
	@$(REPO_PY) tools/repo gen-tokens

check-tokens:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo gen-tokens --check --staged; \
	else \
		$(REPO_PY) tools/repo gen-tokens --check; \
	fi

gen-sites:
	@$(REPO_PY) tools/repo gen-sites

check-sites:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo gen-sites --check --staged; \
	else \
		$(REPO_PY) tools/repo gen-sites --check; \
	fi

check-pins:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-pins --staged; \
	else \
		$(REPO_PY) tools/repo check-pins; \
	fi

check-pins-remote:
	@$(REPO_PY) tools/repo check-pins --verify-remote

check-ai-instruction-urls:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-ai-instruction-urls --staged; \
	else \
		$(REPO_PY) tools/repo check-ai-instruction-urls; \
	fi

check-ai-instruction-urls-live:
	@$(REPO_PY) tools/repo check-ai-instruction-urls --live

visual-check:
	@$(REPO_PY) tools/repo visual-check

check-release:
	@set -- tools/repo check-release; \
	if [ "$(STAGED)" = "1" ]; then set -- "$$@" --staged; fi; \
	if [ -n "$(MODE)" ]; then set -- "$$@" --mode "$(MODE)"; fi; \
	if [ -n "$(REGISTRY)" ]; then set -- "$$@" --registry "$(REGISTRY)"; fi; \
	if [ -n "$(PAYLOAD)" ]; then set -- "$$@" --payload "$(PAYLOAD)"; fi; \
	$(REPO_PY) "$$@"

generate-project:
	@xcodegen generate --spec project.yml

fetch-models:
	@set -- tools/repo fetch-artifact --from-lock perf/bundled-models.lock.json --profile "$(PROFILE)"; \
	if [ -n "$(CACHE_DIR)" ]; then set -- "$$@" --cache-dir "$(CACHE_DIR)"; fi; \
	if [ -n "$(OUT_DIR)" ]; then set -- "$$@" --out-dir "$(OUT_DIR)"; fi; \
	$(REPO_PY) "$$@"

model-size-built:
	@set -- tools/repo model-size-built --configuration "$(CONFIGURATION)" --platform "$(PLATFORM)"; \
	if [ -n "$(IOS_APP)" ]; then set -- "$$@" --ios-app "$(IOS_APP)"; fi; \
	if [ -n "$(MACOS_APP)" ]; then set -- "$$@" --macos-app "$(MACOS_APP)"; fi; \
	if [ -n "$(DERIVED_DATA)" ]; then set -- "$$@" --derived-data "$(DERIVED_DATA)"; fi; \
	$(REPO_PY) "$$@"

check-models: mac-preflight
	@set -- tools/repo check-models --profile "$(PROFILE)"; \
	$(REPO_PY) "$$@"

check-artifact: mac-preflight
	@if [ "$(PROFILE)" = "all" ] || [ -z "$(PROFILE)" ]; then \
		echo "check-artifact: PROFILE=<ios-decision|macos-decision> is required" >&2; \
		exit 1; \
	fi; \
	set -- tools/repo check-artifact --profile "$(PROFILE)"; \
	if [ -n "$(PAYLOAD)" ]; then set -- "$$@" --payload "$(PAYLOAD)"; fi; \
	$(REPO_PY) "$$@"

check-conformance: mac-preflight
	@set -- tools/repo check-conformance; \
	if [ "$(ALLOW_SMOKE_ONLY)" = "1" ]; then set -- "$$@" --allow-smoke-only; fi; \
	$(REPO_PY) "$$@"

impact:
	@set -- tools/repo affected; \
	if [ "$(STAGED)" = "1" ]; then set -- "$$@" --staged; fi; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	if [ -n "$(HEAD_REF)" ]; then set -- "$$@" --head "$(HEAD_REF)"; fi; \
	if [ -n "$(FORMAT)" ]; then set -- "$$@" --format "$(FORMAT)"; fi; \
	$(REPO_PY) "$$@"

module-check-local:
	@mod_lang="$(_EFFECTIVE_MODULE_LANG)"; \
	if [ -z "$(MODULE)" ] || [ -z "$$mod_lang" ]; then \
		echo "module-check: MODULE=<id> and LANG=<swift|typescript|python> are required" >&2; \
		exit 1; \
	fi; \
	set -- tools/repo module-check --module "$(MODULE)" --lang "$$mod_lang"; \
	if [ -n "$(PROP_BUDGET)" ]; then set -- "$$@" --prop-budget "$(PROP_BUDGET)"; fi; \
	if [ "$(DRY_RUN)" = "1" ]; then set -- "$$@" --dry-run; fi; \
	$(REPO_PY) "$$@"

ifeq ($(and $(filter 1,$(_SHOULD_OFFLOAD)),$(filter typescript python,$(_EFFECTIVE_MODULE_LANG))),)
module-check: $(if $(filter swift,$(_EFFECTIVE_MODULE_LANG)),mac-preflight) module-check-local
else
module-check:
	@$(HOST_PY) tools/rex-offload -- sh -c 'uv sync --frozen --no-install-project --link-mode=copy --quiet && pnpm install --frozen-lockfile --silent && make module-check-local MODULE="$$1" MODULE_LANG="$$2" PROP_BUDGET="$$3" DRY_RUN="$$4"' _ "$(MODULE)" "$(_EFFECTIVE_MODULE_LANG)" "$(PROP_BUDGET)" "$(DRY_RUN)"
endif

module-mutation-local:
	@mod_lang="$(_EFFECTIVE_MODULE_LANG)"; \
	if [ -z "$(MODULE)" ] || [ -z "$$mod_lang" ]; then \
		echo "module-mutation: MODULE=<id> and LANG=<typescript|swift> are required" >&2; \
		exit 1; \
	fi; \
	set -- tools/repo module-mutation --module "$(MODULE)" --lang "$$mod_lang"; \
	if [ "$(DRY_RUN)" = "1" ]; then set -- "$$@" --dry-run; fi; \
	$(REPO_PY) "$$@"

ifeq ($(and $(filter 1,$(_SHOULD_OFFLOAD)),$(filter typescript,$(_EFFECTIVE_MODULE_LANG))),)
module-mutation: $(if $(filter swift,$(_EFFECTIVE_MODULE_LANG)),mac-preflight) module-mutation-local
else
module-mutation:
	@$(HOST_PY) tools/rex-offload -- sh -c 'uv sync --frozen --no-install-project --link-mode=copy --quiet && pnpm install --frozen-lockfile --silent && make module-mutation-local MODULE="$$1" MODULE_LANG="typescript" DRY_RUN="$$2"' _ "$(MODULE)" "$(DRY_RUN)"
endif

check-formal-canary-local:
	@$(REPO_PY) tools/repo check-formal-canary

ifeq ($(_SHOULD_OFFLOAD),1)
check-formal-canary:
	@$(HOST_PY) tools/rex-offload -- sh -c 'uv sync --frozen --no-install-project --link-mode=copy --quiet && make check-formal-canary-local'
else
check-formal-canary: check-formal-canary-local
endif

changed-files:
	@set -- tools/repo affected --changed-files; \
	if [ "$(STAGED)" = "1" ]; then set -- "$$@" --staged; fi; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	if [ -n "$(HEAD_REF)" ]; then set -- "$$@" --head "$(HEAD_REF)"; fi; \
	$(REPO_PY) "$$@"

plan:
	@set -- tools/repo affected --format github-outputs --event "$(EVENT_NAME)" --ref "$(REF_NAME)" --before "$(BEFORE_SHA)" --base "$(BASE_SHA)"; \
	if [ -n "$(HEAD_REF)" ]; then set -- "$$@" --head "$(HEAD_REF)"; fi; \
	if [ -n "$(GITHUB_OUTPUT)" ]; then set -- "$$@" --github-output "$(GITHUB_OUTPUT)"; fi; \
	$(REPO_PY) "$$@"

policy-gate:
	@base_ref="$${BASE_SHA:-origin/main}"; \
	if [ -n "$(GITHUB_OUTPUT)" ]; then \
		$(REPO_PY) tools/repo policy-gate --base "$$base_ref" --github-output "$(GITHUB_OUTPUT)"; \
	else \
		$(REPO_PY) tools/repo policy-gate --base "$$base_ref"; \
	fi

ci-gate:
	@$(REPO_PY) tools/repo ci-gate

check-docs:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-docs --staged; \
	elif [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-docs --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-docs; \
	fi

check-agents-catalog:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-agents-catalog --staged; \
	else \
		$(REPO_PY) tools/repo check-agents-catalog; \
	fi

check-hooks-and-ci:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-hooks-and-ci --staged; \
	else \
		$(REPO_PY) tools/repo check-hooks-and-ci; \
	fi

check-harness-safeguards:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-harness-safeguards --staged; \
	else \
		$(REPO_PY) tools/repo check-harness-safeguards; \
	fi

check-source-quality:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-source-quality --staged; \
	else \
		$(REPO_PY) tools/repo check-source-quality; \
	fi

check-web-extension:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-web-extension --staged; \
	else \
		$(REPO_PY) tools/repo check-web-extension; \
	fi

check-ts-local:
	@if [ ! -f package.json ]; then \
		echo "TYPE-01: missing root package.json for make check-ts" >&2; \
		exit 1; \
	fi
	@pnpm run format:check
	@pnpm run lint
	@pnpm run typecheck
	@$(REPO_PY) tools/repo check-web-extension
	@PROP_BUDGET="$(PROP_BUDGET)" pnpm run test

ifeq ($(_SHOULD_OFFLOAD),1)
check-ts:
	@$(HOST_PY) tools/rex-offload -- sh -c 'pnpm install --frozen-lockfile --silent && make check-ts-local PROP_BUDGET="$$1"' _ "$(PROP_BUDGET)"
else
check-ts: check-ts-local
endif

check-graph:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-graph --staged; \
	else \
		$(REPO_PY) tools/repo check-graph; \
	fi

check-licenses:
	@set -- tools/repo check-licenses; \
	if [ "$(STAGED)" = "1" ]; then set -- "$$@" --staged; fi; \
	if [ -n "$(MODE)" ]; then set -- "$$@" --mode "$(MODE)"; fi; \
	if [ -n "$(PAYLOAD)" ]; then set -- "$$@" --payload "$(PAYLOAD)"; fi; \
	$(REPO_PY) "$$@" && \
	if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo gen-acknowledgements --check --staged; \
	else \
		$(REPO_PY) tools/repo gen-acknowledgements --check; \
	fi

check-security:
	@set -- tools/repo check-security; \
	if [ "$(STAGED)" = "1" ]; then set -- "$$@" --staged; fi; \
	if [ -n "$(MODE)" ]; then set -- "$$@" --mode "$(MODE)"; fi; \
	if [ -n "$(PAYLOAD)" ]; then set -- "$$@" --payload "$(PAYLOAD)"; fi; \
	$(REPO_PY) "$$@"

check-privacy:
	@set -- tools/repo check-privacy; \
	if [ "$(STAGED)" = "1" ]; then set -- "$$@" --staged; fi; \
	$(REPO_PY) "$$@"

check-memory-ledger:
	@set -- tools/repo check-memory-ledger; \
	if [ "$(STAGED)" = "1" ]; then set -- "$$@" --staged; fi; \
	if [ -n "$(MODE)" ]; then set -- "$$@" --mode "$(MODE)"; fi; \
	$(REPO_PY) "$$@"

check-budgets:
	@set -- tools/repo check-budgets; \
	if [ "$(STAGED)" = "1" ]; then set -- "$$@" --staged; fi; \
	if [ -n "$(MODE)" ]; then set -- "$$@" --mode "$(MODE)"; fi; \
	$(REPO_PY) "$$@"

check-fast-swift:
	@if [ "$$(uname -s)" != "Darwin" ]; then \
		echo "FMT-01/LINT-01: make check-fast-swift requires macOS (Darwin); never passes as a stub on Linux" >&2; \
		exit 1; \
	fi
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-source-quality --staged --swift-tools; \
	elif [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-source-quality --base "$(BASE_SHA)" --swift-tools; \
	else \
		$(REPO_PY) tools/repo check-source-quality --swift-tools; \
	fi

check-fast-portable-local: preflight
	@$(REPO_PY) tools/repo sync-architecture --check
	@$(REPO_PY) tools/repo check-ownership
	@$(REPO_PY) tools/repo check-release
	@$(REPO_PY) tools/repo gen-steps --check
	@$(REPO_PY) tools/repo gen-tokens --check
	@$(REPO_PY) tools/repo check-skills
	@$(REPO_PY) tools/repo gen-skill-links --check
	@if [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-docs --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-docs; \
	fi
	@$(REPO_PY) tools/repo check-agents-catalog
	@$(REPO_PY) tools/repo check-hooks-and-ci
	@$(REPO_PY) tools/repo check-harness-safeguards
	@$(REPO_PY) tools/repo check-open-source
	@$(REPO_PY) tools/repo check-licenses
	@$(REPO_PY) tools/repo gen-acknowledgements --check
	@$(REPO_PY) tools/repo check-security
	@$(REPO_PY) tools/repo check-privacy
	@$(REPO_PY) tools/repo check-memory-ledger
	@$(REPO_PY) tools/repo check-budgets
	@if [ -f perf/bundled-models.lock.json ]; then $(REPO_PY) tools/repo fetch-artifact --from-lock perf/bundled-models.lock.json --validate-lock-only; fi
	@$(REPO_PY) tools/repo check-source-quality
	@if [ -f package.json ]; then $(REPO_PY) tools/repo check-pins; fi
	@$(REPO_PY) tools/repo check-ai-instruction-urls
	@if [ -f package.json ]; then $(REPO_PY) tools/repo gen-sites --check; fi
	@if [ -f package.json ]; then $(REPO_PY) tools/repo check-web-extension; fi
	@$(REPO_PY) tools/repo check-graph
	@env -u BASE_SHA -u BEFORE_SHA -u COMMIT -u REUSE_RESULTS -u HEAD_REF \
		-u DEVICE_CLASS -u EVENT_NAME -u REF_NAME -u UNPOLAR_RELEASE \
		-u MAKEFLAGS -u MFLAGS -u MAKELEVEL -u STAGED \
		-u GITHUB_EVENT_NAME -u GITHUB_REF -u GITHUB_STEP_SUMMARY -u GITHUB_OUTPUT \
		UNPOLAR_IN_TEST=1 $(REPO_PY) tools/repo run-python-tests --results-dir build/results

ifeq ($(_SHOULD_OFFLOAD),1)
check-fast-portable:
	@$(HOST_PY) tools/rex-offload -- sh -c 'uv sync --frozen --no-install-project --link-mode=copy --quiet && pnpm install --frozen-lockfile --silent && make check-fast-portable-local BASE_SHA="$$1"' _ "$(BASE_SHA)"
else
check-fast-portable: check-fast-portable-local
endif

check-fast-staged:
	@$(REPO_PY) tools/repo sync-architecture --check
	@$(REPO_PY) tools/repo check-docs --staged
	@$(REPO_PY) tools/repo check-agents-catalog --staged
	@$(REPO_PY) tools/repo check-hooks-and-ci --staged
	@$(REPO_PY) tools/repo check-harness-safeguards --staged
	@$(REPO_PY) tools/repo check-ownership --staged
	@$(REPO_PY) tools/repo check-release --staged
	@$(REPO_PY) tools/repo gen-steps --check --staged
	@$(REPO_PY) tools/repo gen-tokens --check --staged
	@$(REPO_PY) tools/repo check-skills --staged
	@$(REPO_PY) tools/repo gen-skill-links --check --staged
	@$(REPO_PY) tools/repo check-open-source --staged
	@$(REPO_PY) tools/repo check-licenses --staged
	@$(REPO_PY) tools/repo gen-acknowledgements --check --staged
	@$(REPO_PY) tools/repo check-security --staged
	@$(REPO_PY) tools/repo check-privacy --staged
	@$(REPO_PY) tools/repo check-memory-ledger --staged
	@$(REPO_PY) tools/repo check-budgets --staged
	@$(REPO_PY) tools/repo check-source-quality --staged
	@if [ -f package.json ]; then $(REPO_PY) tools/repo check-pins --staged; fi
	@$(REPO_PY) tools/repo check-ai-instruction-urls --staged
	@if [ -f package.json ]; then $(REPO_PY) tools/repo gen-sites --check --staged; fi
	@if [ -f package.json ]; then $(REPO_PY) tools/repo check-web-extension --staged; fi
	@$(REPO_PY) tools/repo check-graph --staged
	@$(REPO_PY) tools/repo check-hygiene --staged
	@if [ "$$(uname -s)" = "Darwin" ]; then \
		$(REPO_PY) tools/repo check-source-quality --staged --swift-tools; \
	fi
	@$(REPO_PY) tools/repo check-apple --staged

check-changelog:
	@if [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-changelog --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-changelog; \
	fi

check-behavioral-coverage-local:
	@set -- tools/repo check-behavioral-coverage; \
	if [ -n "$(REUSE_RESULTS)" ]; then set -- "$$@" --reuse-results "$(REUSE_RESULTS)"; fi; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	if [ -n "$(COMMIT)" ]; then set -- "$$@" --commit "$(COMMIT)"; fi; \
	$(REPO_PY) "$$@"

ifeq ($(and $(filter 1,$(_SHOULD_OFFLOAD)),$(if $(strip $(REUSE_RESULTS)),,yes)),yes)
check-behavioral-coverage:
	@$(HOST_PY) tools/rex-offload -- sh -c 'uv sync --frozen --no-install-project --link-mode=copy --quiet && make check-behavioral-coverage-local BASE_SHA="$$1" COMMIT="$$2"' _ "$(BASE_SHA)" "$(COMMIT)"
else
check-behavioral-coverage: check-behavioral-coverage-local
endif

check-behavioral-evidence:
	@set -- tools/repo check-behavioral-coverage --verify-results; \
	if [ -n "$(RESULTS_DIR)" ]; then set -- "$$@" --results-dir "$(RESULTS_DIR)"; fi; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	if [ -n "$(COMMIT)" ]; then set -- "$$@" --commit "$(COMMIT)"; fi; \
	$(REPO_PY) "$$@"

device-lab-select:
	@if [ -z "$(DEVICE_CLASS)" ]; then echo "device-lab-select: DEVICE_CLASS=<floor-mobile|floor-mac> is required" >&2; exit 1; fi
	@set -- tools/repo device-lab-select --device "$(DEVICE_CLASS)"; \
	if [ -n "$(EVENT_NAME)" ]; then set -- "$$@" --event "$(EVENT_NAME)"; fi; \
	if [ -n "$(REF_NAME)" ]; then set -- "$$@" --ref "$(REF_NAME)"; fi; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	$(REPO_PY) "$$@"

check-device-lab:
	@if [ -z "$(DEVICE_CLASS)" ]; then echo "check-device-lab: DEVICE_CLASS=<floor-mobile|floor-mac> is required" >&2; exit 1; fi
	@set -- tools/repo check-device-lab --device "$(DEVICE_CLASS)"; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	if [ -n "$(COMMIT)" ]; then set -- "$$@" --commit "$(COMMIT)"; fi; \
	$(REPO_PY) "$$@"

check-r1-performance: mac-preflight
	@set -- tools/repo check-r1-performance; \
	if [ -n "$(RECORDS)" ]; then set -- "$$@" --records "$(RECORDS)"; fi; \
	if [ -n "$(DEVICE_CLASS)" ]; then set -- "$$@" --device "$(DEVICE_CLASS)"; fi; \
	if [ -n "$(PAYLOAD)" ]; then set -- "$$@" --payload "$(PAYLOAD)"; fi; \
	if [ "$(LIVE_CI)" = "1" ]; then set -- "$$@" --live-ci; fi; \
	if [ "$(CHECK_COMMITTED_HISTORY)" = "1" ]; then set -- "$$@" --check-committed-history; fi; \
	if [ "$(ENFORCE_REGRESSIONS)" = "1" ]; then set -- "$$@" --enforce-regressions; fi; \
	if [ "$(REQUIRE_EXPLORATORY)" = "1" ]; then set -- "$$@" --require-exploratory; fi; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	if [ -n "$(HEAD_REF)" ]; then set -- "$$@" --head "$(HEAD_REF)"; fi; \
	$(REPO_PY) "$$@"

check-pre-push-perf:
	@set -- tools/repo check-r1-performance --pre-push; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	if [ -n "$(REF_NAME)" ]; then set -- "$$@" --ref "$(REF_NAME)"; fi; \
	if [ -n "$(HEAD_REF)" ]; then set -- "$$@" --head "$(HEAD_REF)"; fi; \
	$(REPO_PY) "$$@" </dev/null

check-perf-reports:
	@perf_repo="$(PERF_REPO)"; \
	if [ -z "$$perf_repo" ]; then \
		common_dir="$$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"; \
		if [ -n "$$common_dir" ]; then \
			perf_repo="$$(dirname "$$(dirname "$$common_dir")")/unpolar-performance"; \
		else \
			perf_repo="../unpolar-performance"; \
		fi; \
	fi; \
	if [ ! -f "$$perf_repo/scripts/check_reports.py" ]; then \
		echo "PERF-12: missing unpolar-performance checkout at '$$perf_repo' (clone https://github.com/bajor/unpolar-performance or set UNPOLAR_PERFORMANCE_REPO / PERF_REPO)." >&2; \
		exit 1; \
	fi; \
	target_sha="$$(git rev-parse --verify "$(REPORT_COMMIT)^{commit}")"; \
	$(HOST_PY) "$$perf_repo/scripts/check_reports.py" --covers unpolar "$$target_sha" --source .

check-ux-reports:
	@ios_rc=0; macos_rc=0; \
	if [ "$$(uname -s)" = "Darwin" ] && [ -d Unpolar.xcodeproj ]; then \
		$(REPO_PY) platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --routes simulator --output-dir build/ux-verification/ios || ios_rc=$$?; \
		if $(REPO_PY) -c "from pathlib import Path; from tools.repo.apple_verify import _macos_automation_mode_ready; raise SystemExit(0 if _macos_automation_mode_ready(Path('.')) else 1)"; then \
			$(REPO_PY) platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --routes macos --output-dir build/ux-verification/macos || macos_rc=$$?; \
		else \
			$(REPO_PY) platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/macos || macos_rc=$$?; \
		fi; \
	else \
		$(REPO_PY) platform/apple/ios/.agents/skills/ios-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/ios || ios_rc=$$?; \
		$(REPO_PY) platform/apple/macos/.agents/skills/macos-app-ux/scripts/ux_verify.py --routes static --output-dir build/ux-verification/macos || macos_rc=$$?; \
	fi; \
	test "$$ios_rc" -eq 0 && test "$$macos_rc" -eq 0

check-visual-reports:
	@ios_rc=0; macos_rc=0; \
	if [ "$$(uname -s)" = "Darwin" ] && [ -d Unpolar.xcodeproj ]; then \
		$(REPO_PY) platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py --routes simulator --output-dir build/visual-verification/ios || ios_rc=$$?; \
		if $(REPO_PY) -c "from pathlib import Path; from tools.repo.apple_verify import _macos_automation_mode_ready; raise SystemExit(0 if _macos_automation_mode_ready(Path('.')) else 1)"; then \
			$(REPO_PY) platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --routes macos --output-dir build/visual-verification/macos || macos_rc=$$?; \
		else \
			$(REPO_PY) platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --routes static --output-dir build/visual-verification/macos || macos_rc=$$?; \
		fi; \
	else \
		$(REPO_PY) platform/apple/ios/.agents/skills/ios-app-visual/scripts/visual_review.py --routes static --output-dir build/visual-verification/ios || ios_rc=$$?; \
		$(REPO_PY) platform/apple/macos/.agents/skills/macos-app-visual/scripts/visual_review.py --routes static --output-dir build/visual-verification/macos || macos_rc=$$?; \
	fi; \
	test "$$ios_rc" -eq 0 && test "$$macos_rc" -eq 0

check-swift: mac-preflight
	@if [ "$$(uname -s)" != "Darwin" ]; then \
		echo "TYPE-01/PROP-01: make check-swift requires macOS (Darwin); never passes as a stub on Linux" >&2; \
		exit 1; \
	fi
	@set -- tools/repo module-check --all-swiftpm; \
	if [ -n "$(PROP_BUDGET)" ]; then set -- "$$@" --prop-budget "$(PROP_BUDGET)"; fi; \
	$(REPO_PY) "$$@"

check-apple: mac-preflight
	@$(REPO_PY) tools/repo check-apple

apple-test: mac-preflight
	@set -- tools/repo apple-test --target "$(TARGET)"; \
	if [ -n "$(COMMIT)" ]; then set -- "$$@" --commit "$(COMMIT)"; fi; \
	if [ "$(origin SELECTOR)" = "command line" ] || [ -n "$(SELECTOR)" ]; then set -- "$$@" --selector "$(SELECTOR)"; fi; \
	if [ -n "$(IOS_DESTINATION)" ]; then set -- "$$@" --ios-destination "$(IOS_DESTINATION)"; fi; \
	if [ -n "$(MACOS_DESTINATION)" ]; then set -- "$$@" --macos-destination "$(MACOS_DESTINATION)"; fi; \
	if [ -n "$(XCRESULT_ROOT)" ]; then set -- "$$@" --xcresult-root "$(XCRESULT_ROOT)"; fi; \
	$(REPO_PY) "$$@"

apple-smoke: mac-preflight
	@set -- tools/repo apple-smoke --target "$(TARGET)"; \
	if [ -n "$(COMMIT)" ]; then set -- "$$@" --commit "$(COMMIT)"; fi; \
	if [ "$(origin SELECTOR)" = "command line" ] || [ -n "$(SELECTOR)" ]; then set -- "$$@" --selector "$(SELECTOR)"; fi; \
	if [ -n "$(IOS_DESTINATION)" ]; then set -- "$$@" --ios-destination "$(IOS_DESTINATION)"; fi; \
	if [ -n "$(MACOS_DESTINATION)" ]; then set -- "$$@" --macos-destination "$(MACOS_DESTINATION)"; fi; \
	if [ -n "$(XCRESULT_ROOT)" ]; then set -- "$$@" --xcresult-root "$(XCRESULT_ROOT)"; fi; \
	$(REPO_PY) "$$@"

check-e2e-ios: mac-preflight
	@set -- tools/repo check-e2e --platform ios; \
	if [ -n "$(E2E_IOS_DEVICE)" ]; then set -- "$$@" --device "$(E2E_IOS_DEVICE)"; fi; \
	if [ -n "$(IOS_APP)" ]; then set -- "$$@" --app-path "$(IOS_APP)"; fi; \
	if [ -n "$(E2E_CACHE_DIR)" ]; then set -- "$$@" --cache-dir "$(E2E_CACHE_DIR)"; fi; \
	if [ -n "$(DERIVED_DATA)" ]; then set -- "$$@" --derived-data "$(DERIVED_DATA)"; fi; \
	$(REPO_PY) "$$@"

check-e2e-macos: mac-preflight
	@set -- tools/repo check-e2e --platform macos; \
	if [ -n "$(MACOS_APP)" ]; then set -- "$$@" --app-path "$(MACOS_APP)"; fi; \
	if [ -n "$(E2E_CACHE_DIR)" ]; then set -- "$$@" --cache-dir "$(E2E_CACHE_DIR)"; fi; \
	if [ -n "$(DERIVED_DATA)" ]; then set -- "$$@" --derived-data "$(DERIVED_DATA)"; fi; \
	$(REPO_PY) "$$@"

check-e2e:
	@set -- tools/repo check-e2e --platform auto; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	if [ -n "$(HEAD_REF)" ]; then set -- "$$@" --head "$(HEAD_REF)"; fi; \
	if [ -n "$(E2E_IOS_DEVICE)" ]; then set -- "$$@" --device "$(E2E_IOS_DEVICE)"; fi; \
	if [ -n "$(E2E_CACHE_DIR)" ]; then set -- "$$@" --cache-dir "$(E2E_CACHE_DIR)"; fi; \
	if [ -n "$(DERIVED_DATA)" ]; then set -- "$$@" --derived-data "$(DERIVED_DATA)"; fi; \
	$(REPO_PY) "$$@" </dev/null

check-traceability:
	@set -- tools/repo check-traceability; \
	if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
	if [ -n "$(HEAD_REF)" ]; then set -- "$$@" --head "$(HEAD_REF)"; fi; \
	if [ -n "$(REGISTRY)" ]; then set -- "$$@" --registry "$(REGISTRY)"; fi; \
	$(REPO_PY) "$$@"

check-repo: check-changelog check-behavioral-coverage check-traceability

check-hygiene:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-hygiene --staged; \
	elif [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-hygiene --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-hygiene; \
	fi

check-workflows-local:
	@$(REPO_PY) tools/repo check-workflows \
		$(if $(filter 0,$(INSTALL_ACTIONLINT)),--no-install-actionlint)

ifeq ($(_SHOULD_OFFLOAD),1)
check-workflows:
	@$(HOST_PY) tools/rex-offload -- sh -c 'uv sync --frozen --no-install-project --link-mode=copy --quiet && make check-workflows-local INSTALL_ACTIONLINT="$$1"' _ "$(INSTALL_ACTIONLINT)"
else
check-workflows: check-workflows-local
endif

check-fast:
	@if [ "$(STAGED)" = "1" ]; then \
		$(MAKE) check-fast-staged; \
	else \
		$(MAKE) check-fast-portable BASE_SHA="$(BASE_SHA)" && \
		$(MAKE) check-hygiene BASE_SHA="$(BASE_SHA)" && \
		if [ "$$(uname -s)" = "Darwin" ] && [ -f project.yml ]; then \
			$(MAKE) check-fast-swift; \
		fi; \
	fi

check-all-portable-local: check-fast-portable-local
	@if [ -f package.json ]; then \
		$(MAKE) check-ts-local PROP_BUDGET="$(PROP_BUDGET)"; \
	fi
	@$(MAKE) check-repo BASE_SHA="$(BASE_SHA)" COMMIT="$(COMMIT)" REUSE_RESULTS=build/results/python-unittest.json
	@$(MAKE) check-hygiene BASE_SHA="$(BASE_SHA)"
	@$(MAKE) check-workflows-local

ifeq ($(_SHOULD_OFFLOAD),1)
check-all-portable:
	@$(HOST_PY) tools/rex-offload -- sh -c 'uv sync --frozen --no-install-project --link-mode=copy --quiet && pnpm install --frozen-lockfile --silent && make check-all-portable-local BASE_SHA="$$1" PROP_BUDGET="$$2" COMMIT="$$3"' _ "$(BASE_SHA)" "$(PROP_BUDGET)" "$(COMMIT)"
	@if [ -z "$(BASE_SHA)" ]; then $(REPO_PY) tools/repo check-hygiene --staged; fi
else
check-all-portable: check-all-portable-local
endif

check-all-macos:
	@if [ "$$(uname -s)" != "Darwin" ]; then \
		echo "CHECK-ALL-MACOS: make check-all-macos requires macOS (Darwin); run make check-all-portable on Linux" >&2; \
		exit 1; \
	fi
	@$(MAKE) check-all-portable BASE_SHA="$(BASE_SHA)"
	@if [ -f project.yml ] || [ -f Package.swift ]; then \
		$(MAKE) check-fast-swift && \
		{ [ ! -f Package.swift ] || $(MAKE) check-swift PROP_BUDGET="$(PROP_BUDGET)"; } && \
		{ [ ! -f project.yml ] || $(MAKE) check-apple; } && \
		{ [ ! -f perf/bundled-models.lock.json ] || { if [ "$(CI)" = "true" ]; then $(MAKE) check-models PROFILE=ios-decision; else $(MAKE) check-models; fi; }; }; \
	fi

check-all:
	@if [ "$$(uname -s)" = "Darwin" ]; then \
		$(MAKE) check-all-macos BASE_SHA="$(BASE_SHA)"; \
	else \
		$(MAKE) check-all-portable BASE_SHA="$(BASE_SHA)" && \
		echo "Notice: Apple-only tasks omitted on $$(uname -s) (run on macOS): make check-fast-swift, make check-swift, make check-apple"; \
	fi

check-pre-push-apple:
	@if [ "$$(uname -s)" = "Darwin" ] && { [ -f project.yml ] || [ -f Package.swift ]; }; then \
		set -- tools/repo check-pre-push-apple; \
		if [ -n "$(BASE_SHA)" ]; then set -- "$$@" --base "$(BASE_SHA)"; fi; \
		if [ -n "$(HEAD_REF)" ]; then set -- "$$@" --head "$(HEAD_REF)"; fi; \
		if [ -n "$(PROP_BUDGET)" ]; then set -- "$$@" --prop-budget "$(PROP_BUDGET)"; fi; \
		$(REPO_PY) "$$@" </dev/null; \
	fi

check: check-all-portable check-pre-push-apple

test: check

mac-preflight:
	@if [ -n "$(_IS_DARWIN)" ]; then $(HOST_PY) tools/rex-offload --mac-preflight; fi

offload-check-host:
	@$(HOST_PY) tools/rex-offload --check

offload-fast-portable:
	@$(HOST_PY) tools/rex-offload -- sh -c 'uv sync --frozen --no-install-project --link-mode=copy --quiet && pnpm install --frozen-lockfile --silent && make check-fast-portable-local'

offload-ts:
	@$(HOST_PY) tools/rex-offload -- sh -c 'pnpm install --frozen-lockfile --silent && make check-ts-local'

offload-all-portable:
	@$(HOST_PY) tools/rex-offload -- sh -c 'uv sync --frozen --no-install-project --link-mode=copy --quiet && pnpm install --frozen-lockfile --silent && make check-all-portable-local'

offload-cmd:
	@$(HOST_PY) tools/rex-offload --cmd-env UNPOLAR_OFFLOAD_CMD
