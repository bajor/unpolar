# ROOT is the tree to check: the working tree, or the staged copy the pre-commit hook makes.
ROOT ?= .
VENV := $(CURDIR)/.venv
PYTHON := $(VENV)/bin/python

check: $(VENV)/installed
	$(PYTHON) -m unittest discover --start-directory $(ROOT)/tests
	$(PYTHON) $(ROOT)/scripts/check_site.py $(ROOT)/site
	$(PYTHON) $(ROOT)/scripts/check_style.py $(ROOT)/site

$(VENV)/installed: $(ROOT)/requirements.txt
	python3 -m venv $(VENV)
	$(PYTHON) -m pip install --quiet --require-hashes --requirement $(ROOT)/requirements.txt
	touch $@

hooks:
	git config core.hooksPath .githooks

.PHONY: check hooks
