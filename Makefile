SHELL := /bin/sh
UV ?= uv
REPO_PY := $(if $(wildcard .venv/bin/python),.venv/bin/python,$(UV) run --frozen --no-install-project --link-mode=copy python)
STAGED ?= 0
BASE_SHA ?=
ARCH_SOURCE ?= ../unpolar-architecture
ARCH_REF ?= HEAD
SKILLS_SOURCE ?=
REF ?=

.PHONY: help bootstrap sync-architecture skills-sync gen-skill-links changed-files check-fast-portable check-fast-staged check-changelog check-behavioral-coverage check-repo check-hygiene check-workflows check-fast check test

help:
	@echo "Targets: bootstrap, sync-architecture, skills-sync, gen-skill-links, changed-files, check-fast, check-fast-portable, check-changelog, check-behavioral-coverage, check-repo, check-hygiene, check-workflows, check, test"

bootstrap:
	@command -v $(UV) >/dev/null 2>&1 || { echo "bootstrap: uv is required" >&2; exit 1; }
	@command -v make >/dev/null 2>&1 || { echo "bootstrap: make is required" >&2; exit 1; }
	@$(UV) sync --frozen --no-install-project --link-mode=copy
	@.venv/bin/python tools/repo check-runtime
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

check-fast-portable:
	@$(REPO_PY) tools/repo sync-architecture --check
	@$(REPO_PY) tools/repo check-ownership
	@$(REPO_PY) tools/repo check-skills
	@$(REPO_PY) tools/repo gen-skill-links --check
	@if [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-docs --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-docs; \
	fi
	@$(REPO_PY) tools/repo check-open-source
	@env -u BASE_SHA -u MAKEFLAGS -u MFLAGS -u MAKELEVEL -u STAGED \
		-u GITHUB_EVENT_NAME -u GITHUB_REF -u GITHUB_STEP_SUMMARY -u GITHUB_OUTPUT \
		$(REPO_PY) tools/repo run-python-tests --results-dir build/results

check-fast-staged:
	@$(REPO_PY) tools/repo sync-architecture --check
	@$(REPO_PY) tools/repo check-docs --staged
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
	@if [ -n "$(BASE_SHA)" ]; then \
		$(REPO_PY) tools/repo check-behavioral-coverage --base "$(BASE_SHA)"; \
	else \
		$(REPO_PY) tools/repo check-behavioral-coverage; \
	fi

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
	@ruby -ryaml -e 'files = Dir.glob(".github/workflows/*.yml") + Dir.glob(".github/workflows/*.yaml"); abort("No workflow files found") if files.empty?; files.each { |f| YAML.safe_load(File.read(f), aliases: true); puts "YAML OK: #{f}" }'
	@if command -v actionlint >/dev/null 2>&1; then \
		actionlint .github/workflows/*.yml; \
	else \
		echo "NOTE: local actionlint not installed; GitHub Actions enforces actionlint in CI."; \
	fi

check-fast: check-fast-portable check-hygiene

check: check-fast-portable check-changelog
	@if [ -z "$$(git status --porcelain=v1)" ] && [ -f build/results/python-unittest.json ]; then \
		if [ -n "$(BASE_SHA)" ]; then \
			$(REPO_PY) tools/repo check-behavioral-coverage --verify-results --base "$(BASE_SHA)"; \
		else \
			$(REPO_PY) tools/repo check-behavioral-coverage --verify-results; \
		fi; \
	else \
		$(MAKE) check-behavioral-coverage BASE_SHA="$(BASE_SHA)"; \
	fi
	@$(MAKE) check-hygiene BASE_SHA="$(BASE_SHA)"
	@$(MAKE) check-workflows

test: check
