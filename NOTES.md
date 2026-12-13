# Notes

## Sat 12 Dec 2026: environment ready, before the start

Passed: `make setup` (HydraDB 0.5.0, SelfGraph 0.3.0, one dated relation written
and read back) and `make data` (TimeQA pinned to one commit, hashes checked).
HydraDB runs in WSL from the official image's binary; no Docker or Rust build.

No model has been called yet, so there are no accuracy numbers.

### Findings that change the plan in GRAISE.md

1. **Dates on a relation can't be filtered in Cypher as planned (4.1).** SelfGraph
   stores relation properties as one JSON string, so `r.start` reads as null and the
   filter returns no rows, with no error. Tested fix: after the insert, copy the
   dates onto the relation with `SET r.g_start = ..., r.g_end = ...` as integers
   (199705). The interval query then handled overlapping roles, a repeat stint in
   the same role, and a gap correctly.
2. **SelfGraph 0.3.0 (PyPI) is behind its docs.** `relations.list` has no
   `valid_from` / `valid_to`, and `event_time` must be a full date. There is no
   explicit end date for a relation in either version.
3. **Each stint needs its own relation id** (`relation:...`). Otherwise two stints
   by one person in one role are stored as a single relation.
4. **"Temperature 0" (2.2 rule 2) is not possible on Claude Haiku 5.5.** The API
   rejects non-default sampling settings. Use the same model, effort and thinking
   setting in every condition, and say so in the README.
5. **The 11 relation types in 4.1 cover 78% of test questions** (2,410 of 3,078).
   The test split has 50 types. The rest need a general relation type, or the
   graph can never answer them.
6. **SelfGraph does not report token usage**, which rule 5 needs. It accepts our own
   LLM client object, so extraction can go through a client that logs tokens.
7. **8 pages appear in both dev and test.** Mention it in the limitations.

### TimeQA time phrases (from Process.ipynb)

Each fact has a range; the question's time is drawn from inside it.
- `in X`: X is inside the range. `between X and Y`: both are inside it.
- `before X`: only for the earliest fact, and X is inside its range.
- `after X`: only for the latest fact, and X is inside its range.
- `in early 1990s` / `in late 1980s`: only when the range crosses a decade.

### Pre-start tests (throwaway scripts outside the repo, no model calls)

Timings are from this laptop (4 cores, 8 GB) with other work running, so treat
them as rough.

| Test | Result |
|---|---|
| Embedding one split on CPU (about 20,000 paragraphs) | bge-small: 48 min at best (batch 8, sorted by length), 70+ min with defaults. MiniLM-L6: 29 min |
| SelfGraph extraction calls | 11 per page with the preferences and decisions passes off, so about 8,300 calls and 6.7M input tokens per split |
| HydraDB write time during extraction | 0.36 s per page |
| Inserting dated facts | 562 relations in 18 s |
| Interval query, person found by SelfGraph id (`sid`) | p50 2,191 ms on 3,200 relations; 350 ms on 562 |
| Same query, person found by HydraDB's internal `id` | p50 about 100 ms on 3,200 relations |

What to do about them:
- Start embedding dev as soon as the clock starts, in the background, and cache it to disk.
- **Match the person on the internal `id`, never on `sid`.** Matching on `sid` slows down as the graph grows.
- Extraction time will depend on the API key's requests-per-minute limit: 8,300
  calls take about 2.8 hours at 50 per minute and 8 minutes at 1,000.
- The disk is the weak point. Don't run installs or other heavy jobs during a latency run.

## Sun 13 Dec: official rules checked against the brief

Start confirmed at 09:00 IST / 04:30 Lagos; work began at 05:15. End: Tue 15 Dec, 04:30 Lagos.

| Official rule | Where we stand |
|---|---|
| HydraDB as the graph DB | Yes, all reported numbers run on it |
| SelfGraph turns text into the graph | Condition D must extract with SelfGraph's own `insert.text`, not our own extractor. Our code supplies the schema and the LLM client, and afterwards copies dates to columns |
| Every answer shows its path and sources | Required in D's output and in the demo |
| Public benchmark, real documents, gold answers, official test split | TimeQA `test.hard.json`. Say plainly that we report the hard test file, not easy |
| Beat vector RAG, same text, same LLM | One model for every condition and for extraction |
| Accuracy, cost and latency per question | Planned |
| `make eval` reruns every number | Planned. Judges need an API key, Linux or WSL |

Not stated in the rules: how to submit, and whether earlier work is allowed. Ask on
Discord. Before the start we only made the setup and download scripts and these
notes; say so in the README.

Model: Qwen through an OpenAI-compatible API, at temperature 0. This replaces
Claude Haiku, so finding 4 above no longer applies.

### Model choice (open)

- Available to us: `https://hackathon.bitgetops.com/v1`, an endpoint from another hackathon,
  model `qwen3.8-max`. The page states no limit on what it may be used for.
- Rough cost for both splits, extraction included, at public OpenRouter prices
  (13 Dec): qwen3.8-max-0902 $137, qwen3.8-flash $10, qwen4-35b-a3b $2. Output tokens are a guess.
- So our budget covers a pilot on qwen3.8-max but not the full runs. First check whether
  the endpoint also serves a cheaper Qwen.
- Judges can't use that endpoint. The final model must also be available publicly.

### Pilot v1 (13 Dec, 20 fixed dev pages, 80 questions, qwen3.8-max)

| | EM | F1 | abstained | cost per question | p50 time |
|---|---|---|---|---|---|
| A vector RAG | 37.5% | 46.5% | 31 | $0.0011 | 1.4 s |
| D Graise | 37.5% | 53.2% | 18 | $0.0020 | 3.4 s |

Gate (D at least 5 EM points above A) not met. Causes found by reading D's errors: the model refuses
facts whose dates HydraDB has already checked; bracketed abbreviations are copied into answers;
fellowships are filed under MEMBER_OF. v2 fixes all three. The answer prompt is shared, so its change applies to A too.

Budget: the owner capped the whole project at $4, so B is left out and the test run uses a page sample.
