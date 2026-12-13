# Graise

Ask who held a job on a given date. Vector RAG can find the right person and still give the wrong year. Graise stores
each role with its dates and checks them.

Built for *Prove It: the HydraDB Hackathon*, on [HydraDB](https://github.com/hydra-db/hydradb) and
[SelfGraph](https://github.com/hydra-db/selfgraph).

> **Status:** the scores below are from practice (dev) questions. The final test run has not been done yet.

## Try it

You need Linux or WSL on x86-64, Python 3.11 or newer with `venv`, `make` and `curl`. No Docker and no model key.

```bash
git clone https://github.com/JohnboscoE/graise && cd graise
make demo      # installs the packages, downloads and starts HydraDB, then serves http://localhost:8000
make eval      # runs the benchmark again, no model key needed; downloads TimeQA (144 MB) the first time
make test
make db-stop   # stops HydraDB when you are done
```

If HydraDB reports missing libraries, run `sudo apt-get install -y libgraphblas-dev libcypher-parser-dev`.

`HYDRADB_URL` and `HYDRADB_TOKEN` can stay empty: `make` starts a local node and creates its token. To use a HydraDB
you already run (0.5.0 or newer), copy `.env.example` to `.env` and fill in both.

The demo covers eight people. Pick one and a date, and it answers yes, no, possibly or nothing on record, with the
dates and, for nearly every role, the sentence it came from. An online copy runs the same date check on facts saved from HydraDB, because its
host cannot keep a HydraDB node running.

## Engineering

```text
text ──SelfGraph + LLM──▶ (person)-[role, start, end, source]->(office) in HydraDB
question ──LLM──▶ person, kind of fact, dates ──HydraDB interval query──▶ facts that overlap ──LLM──▶ answer + sources
```

**What the graph does that similarity cannot.** "2008" is inside "2006 to 2010", but the two texts do not look alike.
Graise asks HydraDB for one person's roles whose dates overlap the period:

```cypher
MATCH (a {id: $subject})-[r:RELATES]->(b)
WHERE r.ns = $ns AND r.is_current = true AND (r.etype = $t0) AND r.g_low <= $high AND r.g_high >= $low
RETURN r.g_value, r.g_start, r.g_end, r.g_source
```

- Every spell in an office is its own relation, so someone can hold two roles at once or return to an old one.
- Vague dates stay vague. "Until 1971" covers the whole of 1971, so a day in that year gets "possibly", not "yes".
- If no fact of the right kind covers the date, Graise gives no answer.

**Measured against vector RAG** on [TimeQA](https://github.com/wenhuchen/Time-Sensitive-QA) (hard), a public benchmark of
dated questions over Wikipedia pages. Both sides get the same pages, the same model (`qwen3.8-max`, temperature 0) and
the same answer prompt. The baseline retrieves the 5 nearest paragraphs with `bge-small-en-v1.5`. Scoring uses TimeQA's
own functions.

Practice run: 124 questions on 30 dev pages, 20 drawn at random plus 10 more drawn from pages about political offices.
Ranges are 95%, resampled by page. Full tables, with examples: [results/dev/summary.md](results/dev/summary.md).

| | Vector RAG | Graise | Difference |
|---|---|---|---|
| Exact match, all | 37.1% | 41.1% | +4.0 (-4.1 to +11.7) |
| F1, all | 43.7% | 53.5% | **+9.8 (+1.9 to +18.0)** |
| F1, questions with an answer | 43.6% | 57.8% | **+14.3 (+5.3 to +23.3)** |
| Exact match, political offices | **38.7%** | 35.5% | -3.2 (-14.5 to +9.2) |
| Exact match, questions with no answer | **44.4%** | 27.8% | -16.7 (-33.3 to -4.8) |
| Cost per question, answering only | **$0.0011** | $0.0020 | |
| Cost per question, with building the graph | **$0.0011** | $0.0054 | |
| Time per question, typical | **1.5 s** | 3.4 s | |

What this shows:

- Graise is better at finding the answer when there is one.
- It is worse at staying silent when the benchmark says there is no answer, and it costs more and takes longer.
- A lead in exact match is not shown, and neither is any lead on political offices, the case we care about most.
- **The date check alone is not shown to raise the score.** When HydraDB returns every fact of the right kind and the model
  compares the dates itself, exact match is 39.5%, a difference of 1.6 points (-2.3 to +5.6). On these pages the gain over
  vector RAG comes mostly from storing dated facts per person. The check does make each question's context a quarter smaller, and
  the demo relies on it to answer without a model.

### Run it again

`make eval` recomputes the retrieval, the HydraDB queries and every score, then says how many answers match the
published ones. The model's replies, with their cost and time, are read from the files in `results/`, so it needs no key.

```bash
make report                  # only the tables, from the recorded answers
make eval FRESH=try1         # ask the model everything again: needs LLM_ settings in .env, about $0.90 at the public price
```

## Go-to-market

**Who needs it.** Compliance teams at banks and payment companies, and the vendors who sell them screening data. They
must know whether a customer is or was a politically exposed person (PEP), and that depends on dates.

**Why now.** Under the EU's anti-money-laundering regulation
([2024/1624, Article 45](https://www.springlex.eu/en/packages/aml/amlr-regulation/article-45/)), extra checks on a former
PEP continue for at least 12 months after they leave office. "Did this person hold office in the 12 months before this
date?" is the question Graise asks HydraDB.

**Why they would pay.** An analyst has to show why a match was cleared or kept. Graise gives the role, its dates and the
sentence behind it, and says when the source is too vague to decide.

**Not proven yet.** We have not tested it on real screening files or with paying customers. Wikipedia biographies stand
in for them here because roles are written the same way, as periods in running text.

## Limits

- The practice pages were used for tuning, so expect the final scores to differ.
- Some TimeQA questions marked as having no answer do have one on the page. We keep the official scores.
- Eight pages appear in both TimeQA's dev and test files.
- The budget allows a fixed page sample, not the full test file.
- Temperature 0 does not make a model fully repeatable, so `FRESH` runs can differ a little.
- The scored runs used a model endpoint from another hackathon that is not open to everyone. Any OpenAI-compatible
  endpoint works: set the `LLM_` values in `.env`.
- The demo people were picked because their pages have clear dates. Do not use it to screen anyone.

## How it was built

The setup and download scripts, the project brief and the first notes were written before the start. Everything else was written
during the event, with help from an AI coding assistant. [NOTES.md](NOTES.md) records every practice run and decision.

## Credits

Code: [MIT](LICENSE). TimeQA: BSD-3-Clause, Wenhu Chen and others, downloaded by `make data` and not stored here.
`demo/` holds text from Wikipedia, [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/). HydraDB and SelfGraph by the HydraDB team. Embeddings:
[fastembed](https://github.com/qdrant/fastembed) and `bge-small-en-v1.5`. Site: React, Vite, Tailwind CSS, Framer Motion
and the Archivo typeface.
