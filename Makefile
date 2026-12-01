VENV := $(CURDIR)/.venv
PYTHON := $(VENV)/bin/python

check: $(VENV)/installed
	$(PYTHON) -m unittest discover --start-directory tests
	$(PYTHON) scripts/check_site.py site

$(VENV)/installed: requirements.txt
	python3 -m venv $(VENV)
	$(PYTHON) -m pip install --quiet --require-hashes --requirement requirements.txt
	touch $@

.PHONY: check
