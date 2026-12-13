# Graise

Ask who held a job on a given date. Vector RAG can find the right person and still give the wrong year. Graise stores
each role with its dates and checks them.

Built for *Prove It: the HydraDB Hackathon*, on [HydraDB](https://github.com/hydra-db/hydradb) and
[SelfGraph](https://github.com/hydra-db/selfgraph).

**Try it in your browser: [graise.vercel.app](https://graise.vercel.app)**

> **Result:** on 227 questions from TimeQA's hard test file, Graise gets 51.1% exactly right and vector RAG 41.4%, with the
> same pages, model and answer prompt. The lead is 9.7 points (95% range 1.8 to 17.7). It costs over four times as much
> per question, and it answers too often when the benchmark says there is no answer.

## Try it

You need Linux or WSL on x86-64, Python 3.11 or newer with `venv`, `make` and `curl`. No Docker and no model key.

```bash
git clone https://github.com/JohnboscoE/graise && cd graise
make demo      # installs the packages, downloads and starts HydraDB, then serves http://localhost:8000
make eval      # runs the benchmark again, no model key needed; downloads TimeQA (144 MB) the first time
make try       # reads a short text and checks a date in it; works on your own text too, see below
make test
make db-stop   # stops HydraDB when you are done
```

If HydraDB reports missing libraries, run `sudo apt-get install -y libgraphblas-dev libcypher-parser-dev`.

`HYDRADB_URL` and `HYDRADB_TOKEN` can stay empty: `make` starts a local node and creates its token. To use a HydraDB
you already run (0.5.0 or newer), copy `.env.example` to `.env` and fill in both.

The demo covers eight people. Pick one and a date, and it answers yes, no, possibly or nothing on record, with the
dates and, for nearly every role, the sentence it came from. The [online copy](https://graise.vercel.app) runs the same date check
on facts saved from HydraDB, because its host cannot keep a HydraDB node running. `make demo` asks HydraDB itself.

### Try it on your own text

`make try` runs the whole path on an invented example: the model's dated facts go into HydraDB, and HydraDB checks the day. The
example's reply is saved, so it needs no key. For your own text, the model has to read it, so you need a key:

```bash
cp .env.example .env         # fill in LLM_API_KEY, LLM_BASE_URL and LLM_MODEL (any OpenAI-compatible endpoint)
make try TEXT=bio.txt PERSON="Full Name" DATE=2015-03-10
```

`bio.txt` is plain text about one person. You see every post it found, the answer for that day and the sentence behind
it. A page costs about one cent at $2 and $6 per million tokens in and out, and asking about another day costs nothing. If your endpoint does not report
costs, set `LLM_PRICES` too. Set `LLM_BUDGET` to cap the spending. We tested with `qwen3.8-max`; another model may find other facts.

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

**Final test:** 227 questions on 55 pages drawn at random from the test file. The plan was
[committed before the run](NOTES.md), the model was asked once, and nothing was changed afterwards. Ranges are 95%,
resampled by page. Full tables, with examples: [results/test/summary.md](results/test/summary.md).

| | Vector RAG | Graise | Difference |
|---|---|---|---|
| **Exact match, all** | 41.4% | **51.1%** | **+9.7 (+1.8 to +17.7)** |
| **F1, all** | 50.7% | **62.5%** | **+11.8 (+4.5 to +19.5)** |
| Exact match, questions with an answer (196) | 34.7% | **50.5%** | +15.8 (+7.7 to +24.5) |
| Exact match, political offices (41, on 11 pages) | 22.0% | **43.9%** | +22.0 (+5.3 to +41.5) |
| Exact match, questions with no answer (31) | **83.9%** | 54.8% | -29.0 (-51.6 to -6.9) |
| Cost per question, answering only | **$0.0011** | $0.0020 | |
| Cost per question, with building the graph | **$0.0011** | $0.0049 | |
| Time per question, typical (slowest 5% from) | **1.4 s** (2.1 s) | 3.4 s (4.5 s) | |

**Does the date check itself help?** We ran Graise again without it: HydraDB returned all of the person's facts of the right kind and
the model compared the dates itself.

| Exact match | With the check | Without | Difference |
|---|---|---|---|
| All questions | 51.1% | 52.4% | -1.3 (-5.4 to +2.9) |
| Political offices (41) | 43.9% | 34.1% | +9.8 (+2.3 to +20.0) |

- Over all questions the check does not raise the score. Most of the gain over vector RAG comes from storing dated facts
  per person.
- On political offices it did help, where people hold many overlapping posts. That is 4 questions on a small group, and the
  practice run did not show it, so treat it as a lead to follow, not as proven.
- The check makes each question's context about a fifth smaller, and the demo relies on it to answer without a model.

**Where Graise loses.** It gave an answer to 14 of the 31 questions that have none. In 8 of those 14, it had found a fact with no
recorded end: "signed in 2010" still counts as possible in 2013.

The practice results are in [results/dev/summary.md](results/dev/summary.md). They pointed the same way, but did not show
a lead in exact match (+4.0, -4.1 to +11.7) or on political offices.

### Run it again

`make eval` repeats the final test: the retrieval, the HydraDB queries and every score are computed again, and it says how many answers
match the published ones. The model's replies, with their cost and time, are read from the files in `results/`, so it
needs no key.

```bash
make report                 # only the tables, from the recorded answers
make eval SPLIT=dev         # the practice run
make eval FRESH=try1        # ask the model everything again: needs LLM_ settings in .env, about $1.60 at the public price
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

- Some TimeQA questions marked as having no answer do have one on the page. We keep the official scores.
- Eight pages appear in both TimeQA's dev and test files. None of them is in our test sample.
- The budget allowed a random sample of 55 test pages, not the whole file (3,078 questions).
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
