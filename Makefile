# ROOT is the tree to check: the working tree, or the staged copy the pre-commit hook makes.
ROOT ?= .
VENV := $(CURDIR)/.venv
PYTHON := $(VENV)/bin/python

check: $(VENV)/installed
	$(PYTHON) -m unittest discover --start-directory $(ROOT)/tests
	$(PYTHON) $(ROOT)/scripts/check_site.py $(ROOT)/site
	$(PYTHON) $(ROOT)/scripts/check_style.py $(ROOT)/site

# The stamp is a copy of the installed requirements, so the hook's fresh staged copy
# reinstalls only when its content differs.
$(VENV)/installed: $(ROOT)/requirements.txt
	cmp -s $< $@ || { python3 -m venv $(VENV) \
	  && $(PYTHON) -m pip install --quiet --require-hashes --requirement $< && cp $< $@; }

hooks:
	git config core.hooksPath .githooks

.PHONY: check hooks
