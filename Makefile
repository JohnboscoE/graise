SHELL := /bin/bash
# The venv and the database live outside the repo: both are slow on a Windows drive under WSL.
GRAISE_HOME ?= $(HOME)/.graise
export GRAISE_HOME
export PYTHONPATH := src
# test is the published final test, dev the practice questions.
SPLIT ?= test
# Size of the fixed page sample; `PAGES=` means the whole split.
PAGES ?= $(if $(filter test,$(SPLIT)),55,20)
# Pages about political offices added to the practice sample, because that is the case Graise is for.
OFFICES ?= $(if $(filter test,$(SPLIT)),0,10)
SAMPLE = --split $(SPLIT) $(if $(PAGES),--pages $(PAGES) --offices $(OFFICES))
# A rerun gets its own folder, so that it can be compared with the published results/<split>.
OUT ?= results/rerun/$(SPLIT)
CONDITIONS ?= A,D,E
# One question at a time, so that the measured times are not inflated by other questions.
WORKERS ?= 1
# FRESH=<any name> ignores the saved replies and asks the model again. Needs a key in .env and costs money.
FRESH ?=
export LLM_FRESH := $(FRESH)
PY := $(GRAISE_HOME)/venv/bin/python
VENV := $(GRAISE_HOME)/venv/.installed
# The last file the download script fetches.
TIMEQA := data/timeqa/dataset/annotated_test.json

.PHONY: setup data check test embed ingest eval report demo try web db-start db-stop db-status

setup: $(VENV) db-start check

$(VENV): pyproject.toml
	test -x $(PY) || python3 -m venv $(GRAISE_HOME)/venv
	$(PY) -c 'import tomllib; p = tomllib.load(open("pyproject.toml", "rb"))["project"]; print(*p["dependencies"], *p["optional-dependencies"]["dev"], sep="\n")' | $(PY) -m pip install -q -r /dev/stdin
	touch $@

data:
	python3 scripts/get_timeqa.py

$(TIMEQA):
	python3 scripts/get_timeqa.py

check:
	$(PY) scripts/check_setup.py

db-start:
	bash scripts/hydradb.sh start

db-stop:
	bash scripts/hydradb.sh stop

db-status:
	bash scripts/hydradb.sh status

test: $(VENV) $(TIMEQA)
	$(PY) -m pytest -q

# Passage vectors for the vector RAG baseline. Resumable; about an hour per split on a laptop CPU.
embed:
	$(PY) -m graise.embed $(SAMPLE)

# Extraction is cached per page, so running it again costs nothing.
ingest:
	$(PY) -m graise.ingest $(SAMPLE) --out $(OUT)

# Every number again: retrieval, HydraDB queries and scores are computed now. The model's replies come from the
# ones saved in results/, so no key is needed.
eval: $(VENV) $(TIMEQA) db-start
	rm -f $(OUT)/[A-E].jsonl
	$(PY) -m graise.embed $(SAMPLE)
	$(PY) -m graise.ingest $(SAMPLE) --out $(OUT)
	$(PY) -m graise.run $(SAMPLE) --conditions $(CONDITIONS) --workers $(WORKERS) --out $(OUT)
	$(PY) -m graise.report $(OUT)

# Only the tables, from the published answers. No HydraDB and no key.
report: $(VENV) $(TIMEQA)
	$(PY) -m graise.report results/$(SPLIT)

# The screening desk. The sample customers need no LLM key: their facts are in demo/samples.json. New documents do.
demo: $(VENV) db-start
	$(PY) -m graise.desk

# Graise on your own text: make try TEXT=file.txt PERSON="Full Name" DATE=2015-03-10 (needs a key in .env).
# Plain `make try` runs an example whose reply is saved, so it needs no key.
try: $(VENV) db-start
	$(PY) -m graise.own $(if $(TEXT),--text "$$TEXT") $(if $(PERSON),--person "$$PERSON") $(if $(DATE),--date "$$DATE")

# Rebuild the demo site with the published scores. Needs Node; the built site is committed, so `make demo` does not.
web:
	cp results/$(SPLIT)/site.json web/src/results.json
	cd web && npm ci && npm run build
