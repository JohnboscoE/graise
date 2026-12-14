# Graise: project brief

Entry for **Prove It: the HydraDB Hackathon** (48 hours).
Start: **Sun 13 Dec, 04:30 Lagos time** (09:00 IST). End: **Tue 15 Dec, 04:30 Lagos time** (09:00 IST).

> **This is the plan from before the build, kept as a record. It is out of date.** What was built and how to run it is in
> [README.md](README.md); what changed and why is in [NOTES.md](NOTES.md). Some commands and files named below, such as
> `make eval-quick` and the gold-graph condition C, were never built.

---

## 1. What we are building

### Problem
A compliance analyst screening a customer for politically exposed person (PEP) status has to answer a question tied to a date: **did this person hold this role on this date, or in this window?** The evidence is biographical text where roles are written as ranges ("served as MP for Norwich North from 1997 to 2009").

Vector RAG retrieves the passages that *look* most like the question. Similarity cannot check whether "2008" falls inside "2006 to 2010", so it finds the right person but the wrong period, and returns a cited answer that is wrong.

The window matters legally. Under the EU AML Regulation (Regulation (EU) 2024/1624, Article 45), firms must keep applying enhanced due diligence to a **former** PEP for at least 12 months after they leave office. "Did this person hold office at any time in the 12 months before date D?" is an interval question that similarity search cannot answer.

### Solution
A screening tool that stores every role as a dated fact and answers by checking dates, not by similarity.

1. **Ingest:** SelfGraph extracts `(Person)-[HELD {start, end, source_passage}]->(Role/Org)` from text into HydraDB.
2. **Query:** the question is parsed into person + relation + time constraint, then answered with an interval check (`start <= D <= end`, or an overlap check for windows).
3. **Answer:** return the answer, the fact it rests on, its date range and the source passage. If no fact covers the date, return "not in the graph" (empty answer) instead of guessing.
4. **Prove it:** TimeQA hard test split against vector RAG on the same text with the same LLM. `make eval` reruns every number.

### One-line pitch (first line of the README)
> Ask who held a job on a given date. RAG finds the right person and the wrong year. Graise stores each role with its dates and checks them.

### Hackathon category
**News and intel → event timelines** (one of the organizers' listed categories). The buyer is PEP / KYC screening. Do **not** claim Wikipedia pages are KYC documents: say the benchmark is a public stand-in with the same structure (roles written as date ranges).

---

## 2. Rules

### 2.1 Hackathon rules (from the organizers)
- Build on **HydraDB** (github.com/hydra-db/hydradb) as the graph DB, with **SelfGraph** (github.com/hydra-db/selfgraph) turning text into the graph.
- Pick an industry, turn its documents into a graph, build the tool a professional would trust. **Every answer shows its path and its sources.**
- Pick a public benchmark with real documents, gold answers and an official test split.
- Beat vector RAG on the same text with the same LLM.
- Report accuracy, plus cost and latency per question.
- `make eval` must rerun every number.
- Judging, equal weight:
  - **Engineering:** real gain over a fair RAG baseline, a graph doing work a vector index couldn't, numbers they can rerun.
  - **Go-to-market:** who in this industry needs it, and would they pay for it.
- Prizes: 1st $500, 2nd $250, 3rd $150. Also: SelfGraph OSS contribution $50, best X article $50.
- Judging is likely done partly by AI because of submission volume. Write for a reader who checks the rubric item by item.

### 2.2 Our engineering rules (non-negotiable)
1. **All headline numbers run on HydraDB.** SelfGraph's default install also ships an embedded SQLite backend. SQLite is allowed for quick local debugging only; never for reported results.
2. **Fair baseline.** Vector RAG and Graise get the same documents, the same LLM, the same answer prompt (apart from the context block), the same temperature (0), and a comparable context-token budget. Report the budget used.
3. **Tune on dev only.** Use `dev.hard.json` for every prompt, k, schema and threshold decision. Run `test.hard.json` once for the final numbers. Record the commit hash of that run.
4. **No benchmark-template tricks.** Don't parse questions with TimeQA's own templates (`relations.json`). Parse with the LLM (or a general date parser). The templates may be used in unit tests only. A judge reading the code will treat template parsing as overfitting.
5. **Count ingest cost.** Cost per question = answering cost + extraction cost spread over the test questions. Report both parts.
6. **Log everything.** Per-question JSONL for each condition: question, gold, prediction, retrieved context or graph path, tokens in/out, cost, latency.
7. **Secrets.** API keys live in `.env` (git-ignored). Use a key with a spending cap. Never commit a key or print it in logs.
8. **No instructions to the judge** hidden in the README or code. It's dishonest and the easiest way to get disqualified.

---

## 3. Benchmark: TimeQA (hard mode)

- Repo: https://github.com/wenhuchen/Time-Sensitive-QA (BSD-3 licence). Paper: https://arxiv.org/abs/2108.06314
- Files in `dataset/` (each `.json` file is **JSON Lines**, one object per line, except where noted):

| File | Use |
|---|---|
| `dev.hard.json` | Tuning + pilot (3,087 questions, 748 entities) |
| `test.hard.json` | Final results (3,078 questions), run once |
| `annotated_dev.json`, `annotated_test.json` | Crowd-annotated dated facts. Use them to build the **gold graph** (upper-bound condition). Both are a single JSON array |
| `utils.py` (repo root) | Official scoring: `normalize_answer`, `compute_exact`, `compute_f1`. Use it unchanged |
| `relations.json` (repo root) | Relation code → meaning (tests only, see rule 4) |
| `Process.ipynb` (repo root) | How questions were generated. **Read it to get the exact meaning of "in / before / after / between"** before writing the interval logic |

- Question record fields: `idx` (e.g. `/wiki/Ian_Gibson_(politician)#P39#0`, where the middle part is the Wikidata relation), `question`, `context` (full page text), `targets` (list of gold answers), `paragraphs` (list of `{title, text}`).
- **Unanswerable questions** have `targets == [""]`. Under the official scorer, the only correct prediction is the empty string, so abstaining means outputting `""`.
- Relation codes worth knowing: `P39` position held (**the PEP slice**, about 20% of questions), `P54` sports team, `P108` employer, `P69` educated at, `P26` spouse, `P102` political party, `P463` member of, `P488` chairperson, `P127` owned by, `P551` residence, `P6` head of government.

### 3.1 Pilot findings so far (no LLM, 100 dev-hard questions, seed 13)
Corpus: all 748 dev documents pooled, one chunk per paragraph (19,968 chunks). BM25 retrieval was used as a stand-in because the sandbox couldn't download an embedding model.

| Check | Result |
|---|---|
| Answerable / unanswerable | 85 / 15 |
| Right person's page ranked first | 84 of 85 (99%) |
| Gold answer inside the top-5 paragraphs | 43 of 85 (51%) |
| Gold answer inside the top-10 paragraphs | 58 of 85 (68%) |
| Sentence holding the answer contains a year | 74 of 85 (87%) |
| …contains a full range (two years) | 41 of 85 (48%) |
| Median page length | ~6,200 characters (~1,500 tokens) |

What this means:
- **Right person, wrong period** is real and measurable. Confirm it with the real vector baseline.
- Dates are often spread across sentences, so extraction needs SelfGraph's LLM tier (`max`), not regex.
- Pages are short, so judges will ask "why not paste the whole page?" Answer that in the results table (condition B below), not by avoiding it.

---

## 4. System design

### 4.1 Graph schema (SelfGraph)
- Entity types: `Person`, `Organization`, `Position`, `Team`, `Place`, `Party`.
- Relation types (one per TimeQA relation family): `HELD_POSITION`, `PLAYED_FOR`, `EMPLOYED_BY`, `EDUCATED_AT`, `SPOUSE_OF`, `MEMBER_OF_PARTY`, `MEMBER_OF`, `CHAIRED`, `OWNED_BY`, `RESIDED_IN`, `HEAD_OF_GOVERNMENT_OF`.
- Relation properties: `start`, `end` (ISO dates, month precision is fine; `end` null = still ongoing), `source_passage_id`, `source_text`.
- Set SelfGraph's `event_time` = `start`, so its `as_of` and `valid_from` / `valid_to` reads line up with the real-world dates.
- **Check early (hour 1):** SelfGraph has `event_time`, `as_of`, `known_at` and `valid_from` / `valid_to` / `valid_mode` range reads, plus `supersede` contradictions, but I found no explicit "end time" for a relation. People hold several roles at once (TimeQA's "accumulate" relations), so `supersede` with `max_count: 1` is wrong for most relations. Plan: store `end` as a property and apply the interval filter in Cypher on HydraDB. If SelfGraph does support explicit ends, use it and drop the property.
- Relevant SelfGraph docs: `docs/concepts.md` (time model), `docs/retrieval.md` (as-of and valid-range reads), `docs/schema.md` (contradictions, supersede), `docs/inserting.md` (`event_time`, structured inserts), `docs/trust.md` (`check_answerable`, readiness), `docs/tiers.md` (light / balanced / max extraction).

### 4.2 Pipelines (the conditions in the results table)

| ID | Condition | Role |
|---|---|---|
| A | **Vector RAG**: paragraph chunks, one embedder, top-k (tune k on dev), same LLM | The baseline to beat |
| B | **Whole page in context**: the person's full page given to the same LLM | Reference: answers "why not paste the page?" Note that it needs the right page chosen for it |
| C | **Gold graph**: graph built from `annotated_*.json` | Upper bound, as in SelfGraph's own agent benchmark |
| D | **Graise**: graph SelfGraph extracts itself (LLM tier) into HydraDB, interval query, `check_answerable` for abstention | **The headline** |
| E | **Ablation**: D with the date filter switched off (all of the person's facts for that relation passed to the LLM) | Proves the gain comes from the graph checking dates |

The method copies SelfGraph's own `benchmarks/agent` (baseline / gold graph / extracted graph). Say so in the README: the organizers will recognise it.

### 4.3 Answer flow for D
1. LLM parses the question into `{person, relation, time_constraint}`.
2. Resolve the person to a graph entity (SelfGraph entity resolution / `entities.find`).
3. `check_answerable`: if the graph has nothing for that person and relation, answer `""`.
4. Cypher on HydraDB: facts for person + relation whose interval satisfies the constraint.
5. LLM writes a short answer from those facts only (or picks the fact's object directly when there is exactly one match).
6. Output: answer + fact path + date range + source passage.

### 4.4 Choices to fix on day one and record in the README
- LLM for answering and extraction (cheap tier, e.g. Claude Haiku; same model for A, B, D, E).
- Embedder for A (e.g. a local `bge-small` sentence-transformers model, or a hosted embedding API). Record name and version.
- Top-k for A, chosen on dev.

---

## 5. Metrics and report

Per condition:
- **Accuracy:** EM and F1 (official `utils.py`).
- **Abstention:** precision and recall on the unanswerable questions.
- **Cost per question:** answering, plus extraction spread over the test questions (shown separately).
- **Latency per question:** p50 and p95.
- **Tokens per question:** in and out.

Slices:
- `P39` position held (**PEP slice**), and every other relation.
- Answerable vs unanswerable.

Statistical honesty: 95% bootstrap confidence intervals on EM, and a paired comparison of D vs A on the same questions.

Outputs (committed to the repo):
- `results/summary.json` and `results/summary.md` (the table)
- `results/<condition>.jsonl` (per question)
- `results/run_meta.json` (commit hash, model names, prices, date, dataset file hashes)

---

## 6. Repo layout and commands

```
graise/
  README.md            # judge-facing, see section 9
  GRAISE.md            # this file
  Makefile
  .env.example         # ANTHROPIC_API_KEY=, EMBEDDING_..., HYDRADB_URL=
  pyproject.toml
  data/                # downloaded by `make data` (git-ignored)
  src/graise/
    load.py            # TimeQA loaders
    baseline_vector.py # condition A
    whole_page.py      # condition B
    gold_graph.py      # condition C
    ingest.py          # SelfGraph extraction into HydraDB (D)
    query.py           # parse, check_answerable, interval Cypher, answer (D, E)
    score.py           # wraps official utils.py, bootstrap CIs, slices
    cost.py            # token + price accounting, latency timers
  scripts/diag.py      # the no-LLM pilot checks from section 3.1
  results/
  tests/
```

Makefile targets:

| Target | Does |
|---|---|
| `make setup` | Install Python deps (`selfgraph[llm]`, scorer deps), check HydraDB is reachable and is **≥ 0.5.0** |
| `make data` | Clone TimeQA, verify file hashes |
| `make ingest SPLIT=dev\|test` | Build the extracted graph in HydraDB |
| `make eval-quick` | 100 fixed-seed dev questions, all conditions (for judges with little time) |
| `make eval` | Full hard test split, all conditions, writes `results/` |
| `make report` | Rebuild `results/summary.md` from the JSONL files |

---

## 7. Roadmap (48 hours, Lagos time)

| When | Phase | Done when |
|---|---|---|
| **Before start** (Sat night) | HydraDB running in WSL (version ≥ 0.5.0), SelfGraph installed, key with spending cap ready, TimeQA cloned | `make setup` and `make data` pass |
| **H0–H2** (Sun 04:30–06:30) | Scaffold repo, loaders, official scorer, cost/latency logging. Read `Process.ipynb` for the exact time-specifier semantics | A dummy predictor scores on dev |
| **H2–H6** | **Pilot gate.** Conditions A, B and a first D on the 100 fixed dev questions (extract only those 100 people's pages) | Table with EM/F1/cost/latency for A, B, D |
| **H6: go / no-go** | If D clearly beats A (our bar: at least +5 EM points, with the gain concentrated on questions vector RAG gets wrong for the right person), continue. If not, check extraction coverage first (are the date ranges in the graph?). If extraction is fine and there's still no gain, switch to the fallback (section 8) | Decision written in `NOTES.md` |
| **H6–H18** | Harden D: schema, interval semantics for every specifier, entity resolution, `check_answerable` abstention, source citations. Tune A's k and D's prompts on full dev | Full dev run for A, B, D, E |
| **H18–H24** | Gold graph (C) from `annotated_dev.json`. Extraction coverage report (share of gold facts the extracted graph captured, with correct dates) | C and coverage numbers on dev |
| **H24–H30** | Ingest test pages. **One** final test run for A–E. Commit `results/` and the commit hash | `make eval` reproduces the table |
| **H30–H38** | Demo: CLI or small web page. Enter a person + date, see the answer, the fact path, the date range and the source passage, next to vector RAG's answer for the same question. Include the 12-month former-PEP check as a demo query | Demo works from a clean checkout |
| **H38–H44** | README (section 9), architecture diagram, results table, go-to-market section. Draft the X article | README complete |
| **H44–H46** | Optional extras: PR to SelfGraph adding a TimeQA benchmark under `benchmarks/` (for the $50 OSS prize; their benchmarks folder has `agent`, `code` and `fuzzy_resolution`, nothing that measures time-based reads). Post the X article | PR opened |
| **H46–H48** (Tue 02:30–04:30) | Fresh-clone test of `make eval-quick`, submit | Submitted |

Daily stand-up line in `NOTES.md`: what passed, what broke, current EM for A vs D on dev.

---

## 8. Risks and fallback

| Risk | Sign | Response |
|---|---|---|
| Extraction misses or garbles date ranges | Coverage vs gold graph is low | Improve the extraction prompt and schema on dev; show the coverage number openly |
| Whole page (B) beats Graise (D) | B's EM > D's EM | Present D as matching B at a fraction of the tokens, with sources and abstention; explain that real screening evidence spans many documents, so the whole-page shortcut doesn't exist there |
| SelfGraph can't store end dates | No end-time support | `end` as a relation property, interval filter in Cypher |
| HydraDB Cypher subset rejects a query | Parse-time error | Check `cypher-compat.md` in the HydraDB repo; rewrite with supported constructs |
| No gain at the H6 gate | D ≤ A + 5 EM | Fallback benchmark: **ObliQA** (Abu Dhabi Global Market financial regulation, official train/val/test splits, graph from explicit cross-references between rules). Its gold is passages, not answers, so confirm with the organizers that Recall@10 / MAP@10 counts as accuracy before switching |

---

## 9. README structure (what the judge reads)

1. One-line pitch (section 1).
2. **Results table** (from `results/summary.md`): A–E × EM, F1, abstention P/R, cost per question, latency p50/p95. PEP slice (`P39`) as its own row group.
3. **Reproduce:** `make setup && make data && make eval` (and `make eval-quick`).
4. **Engineering:** why the graph wins (the interval check), the ablation (E), the gold-graph ceiling (C), extraction coverage, fairness setup (same LLM, same text, budget), tuned on dev, tested once.
5. **Go-to-market:** who needs it (PEP / KYC screening teams, screening-data vendors), the legal hook (EU AMLR Article 45, 12 months for former PEPs), why they'd pay, and what's not proven yet (stand-in dataset).
6. **Example:** one question with vector RAG's answer, Graise's answer, its fact path, date range and source passage.
7. **Limitations:** honest list.

Use the headings **Engineering** and **Go-to-market** exactly, to match the judging criteria.

---

## 10. Resources

### Required stack
- HydraDB: https://github.com/hydra-db/hydradb. Local build needs Rust 1.91+, `libcypher-parser` and SuiteSparse GraphBLAS; follow its README (`just native-check`, `just smoke`). Bolt on 7687, HTTP on 8443, admin on 9090. Plaintext must be enabled explicitly for local use, and `RUST_MIN_STACK` must be set or the node aborts on its first query. Clients use the Neo4j driver over Bolt. See `cypher-compat.md` for the supported Cypher subset.
- SelfGraph: https://github.com/hydra-db/selfgraph (`pip install "selfgraph[llm]"`). Requires HydraDB ≥ 0.5.0.
- SelfGraph benchmark to copy the method from: `benchmarks/agent/README.md` in the SelfGraph repo.

### Benchmark
- TimeQA repo: https://github.com/wenhuchen/Time-Sensitive-QA
- TimeQA paper: https://arxiv.org/abs/2108.06314

### Go-to-market evidence
- EU AML Regulation (EU) 2024/1624, Article 45 (former PEPs, at least 12 months of enhanced due diligence): https://www.springlex.eu/en/packages/aml/amlr-regulation/article-45/
- Earlier rule with the same 12-month minimum, Directive (EU) 2015/849 Article 22: https://www.legislation.gov.uk/eudr/2015/849/article/22

### Prior art (cite it, and say how Graise differs)
- IA-RAG (2026), interval-based temporal GraphRAG, evaluated on TimeQA among others: https://arxiv.org/abs/2606.06044
- TG-RAG (2025), temporal GraphRAG: https://arxiv.org/abs/2510.13590
- HydraClaim (Hack Hydra 2026), temporal claim memory with abstention for agents, synthetic data: https://pypi.org/project/hydraclaim/. Graise differs: a public benchmark with an official test split, an industry use case, and SelfGraph's valid-time reads.

### Fallback benchmark
- ObliQA: https://huggingface.co/datasets/RegNLP/ObliQA (paper: https://arxiv.org/abs/2409.05677)

### Hackathon
- Registration: https://luma.com/hlswhrnt (full rules are on the organizers' Discord)

---

## 11. Questions for the organizers (ask before H0)
1. Is the hard-mode subset of TimeQA acceptable as "the official test split"? (We report hard test; easy optional.)
2. Is it fine to report a "whole page in context" reference row alongside vector RAG?
3. Does "same LLM" allow a different (cheaper) model for SelfGraph extraction, as long as it's reported? (Default: use the same model to avoid the question.)
4. Submission format and deadline in a time zone, to be safe.
