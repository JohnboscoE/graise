SHELL := /bin/bash
# The venv and the database live outside the repo: both are slow on a Windows drive under WSL.
GRAISE_HOME ?= $(HOME)/.graise
export GRAISE_HOME
export PYTHONPATH := src
SPLIT ?= dev
# Size of the fixed page sample; empty means the whole split.
PAGES ?=
PY := $(GRAISE_HOME)/venv/bin/python

.PHONY: setup data check test embed ingest demo web db-start db-stop db-status

setup: $(GRAISE_HOME)/venv/.installed db-start check

$(GRAISE_HOME)/venv/.installed: pyproject.toml
	test -x $(PY) || python3 -m venv $(GRAISE_HOME)/venv
	$(PY) -c 'import tomllib; p = tomllib.load(open("pyproject.toml", "rb"))["project"]; print(*p["dependencies"], *p["optional-dependencies"]["dev"], sep="\n")' | $(PY) -m pip install -q -r /dev/stdin
	touch $@

data:
	python3 scripts/get_timeqa.py

check:
	$(PY) scripts/check_setup.py

db-start:
	bash scripts/hydradb.sh start

db-stop:
	bash scripts/hydradb.sh stop

db-status:
	bash scripts/hydradb.sh status

test:
	$(PY) -m pytest -q

# Passage vectors for the vector RAG baseline. Resumable; about an hour per split on a laptop CPU.
embed:
	$(PY) -m graise.embed $(SPLIT) $(PAGES)

# Extraction is cached per page, so running it again costs nothing.
ingest:
	$(PY) -m graise.ingest --split $(SPLIT) $(if $(PAGES),--pages $(PAGES))

# No LLM key needed: the facts are in demo/people.json and HydraDB answers every check.
demo: db-start
	$(PY) -m graise.demo

# Rebuild the demo site. Needs Node; the built site is committed, so `make demo` does not.
web:
	cd web && npm ci && npm run build
