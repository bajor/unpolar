SHELL := /bin/sh
UV ?= uv
REPO_PY := $(if $(wildcard .venv/bin/python),.venv/bin/python,$(UV) run --frozen --no-install-project --link-mode=copy python)
STAGED ?= 0
BASE_SHA ?=
BEFORE_SHA ?=
EVENT_NAME ?=
REF_NAME ?=
COMMIT ?=
DEVICE_CLASS ?=
INSTALL_ACTIONLINT ?= 1
ARCH_SOURCE ?= ../unpolar-architecture
ARCH_REF ?= HEAD
SKILLS_SOURCE ?=
REF ?=

.PHONY: help bootstrap preflight sync-architecture skills-sync gen-skill-links changed-files plan policy-gate ci-gate check-docs check-agents-catalog check-hooks-and-ci check-fast-portable check-fast-staged check-changelog check-behavioral-coverage check-repo check-hygiene check-workflows device-lab-select check-device-lab check-fast check test

help:
	@echo "Targets: bootstrap, preflight, sync-architecture, skills-sync, gen-skill-links, changed-files, plan, policy-gate, ci-gate, check-docs, check-agents-catalog, check-hooks-and-ci, check-fast, check-fast-portable, check-fast-staged, check-changelog, check-behavioral-coverage, check-repo, check-hygiene, check-workflows, device-lab-select, check-device-lab, check, test"

preflight:
	@$(REPO_PY) tools/repo preflight

bootstrap:
	@command -v $(UV) >/dev/null 2>&1 || { echo "BOOTSTRAP: missing required tool 'uv' (expected >=0.11.7,<0.12.0). Safe next step: install uv 0.11.7 and re-run 'make bootstrap'." >&2; exit 1; }
	@command -v make >/dev/null 2>&1 || { echo "BOOTSTRAP: missing required tool 'make' (expected >=3.81). Safe next step: install GNU Make >=3.81 and re-run 'make bootstrap'." >&2; exit 1; }
	@command -v git >/dev/null 2>&1 || { echo "BOOTSTRAP: missing required tool 'git' (expected >=2.39.0). Safe next step: install git >=2.39.0 and re-run 'make bootstrap'." >&2; exit 1; }
	@$(UV) sync --frozen --no-install-project --link-mode=copy --quiet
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

changed-files:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo changed-files --staged; \
	elif [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo changed-files --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo changed-files; \
	fi

plan:
	@if [ -n "$(GITHUB_OUTPUT)" ]; then \
		$(REPO_PY) tools/repo plan --event "$(EVENT_NAME)" --ref "$(REF_NAME)" --before "$(BEFORE_SHA)" --base "$(BASE_SHA)" --github-output "$(GITHUB_OUTPUT)"; \
	else \
		$(REPO_PY) tools/repo plan --event "$(EVENT_NAME)" --ref "$(REF_NAME)" --before "$(BEFORE_SHA)" --base "$(BASE_SHA)"; \
	fi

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

check-fast-portable:
	@$(REPO_PY) tools/repo preflight
	@$(REPO_PY) tools/repo sync-architecture --check
	@$(REPO_PY) tools/repo check-ownership
	@$(REPO_PY) tools/repo check-skills
	@$(REPO_PY) tools/repo gen-skill-links --check
	@if [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-docs --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-docs; \
	fi
	@$(REPO_PY) tools/repo check-agents-catalog
	@$(REPO_PY) tools/repo check-hooks-and-ci
	@$(REPO_PY) tools/repo check-open-source
	@env -u BASE_SHA -u MAKEFLAGS -u MFLAGS -u MAKELEVEL -u STAGED \
		-u GITHUB_EVENT_NAME -u GITHUB_REF -u GITHUB_STEP_SUMMARY -u GITHUB_OUTPUT \
		$(REPO_PY) tools/repo run-python-tests --results-dir build/results

check-fast-staged:
	@$(REPO_PY) tools/repo sync-architecture --check
	@$(REPO_PY) tools/repo check-docs --staged
	@$(REPO_PY) tools/repo check-agents-catalog --staged
	@$(REPO_PY) tools/repo check-hooks-and-ci --staged
	@$(REPO_PY) tools/repo check-ownership --staged
	@$(REPO_PY) tools/repo check-skills --staged
	@$(REPO_PY) tools/repo gen-skill-links --check --staged
	@$(REPO_PY) tools/repo check-open-source
	@$(REPO_PY) tools/repo check-hygiene --staged

check-changelog:
	@if [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-changelog --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-changelog; \
	fi

check-behavioral-coverage:
	@set -- tools/repo check-behavioral-coverage; \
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

check-repo: check-changelog check-behavioral-coverage

check-hygiene:
	@if [ "$(STAGED)" = "1" ]; then \
		$(REPO_PY) tools/repo check-hygiene --staged; \
	elif [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-hygiene --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-hygiene; \
	fi

check-workflows:
	@$(REPO_PY) tools/repo check-workflows \
		$(if $(filter 0,$(INSTALL_ACTIONLINT)),--no-install-actionlint)

check-fast:
	@if [ "$(STAGED)" = "1" ]; then \
		$(MAKE) check-fast-staged; \
	else \
		$(MAKE) check-fast-portable BASE_SHA="$(BASE_SHA)" && \
		$(MAKE) check-hygiene BASE_SHA="$(BASE_SHA)"; \
	fi

check: check-fast-portable check-changelog
	@if [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-behavioral-coverage --reuse-results build/results/python-unittest.json --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-behavioral-coverage --reuse-results build/results/python-unittest.json; \
	fi
	@$(MAKE) check-hygiene BASE_SHA="$(BASE_SHA)"
	@$(MAKE) check-workflows

test: check
