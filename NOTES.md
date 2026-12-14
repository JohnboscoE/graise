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

### Pilot v2 to v5 (same 20 dev pages, 80 questions; A scored 40.0% EM, 48.2% F1 after the shared prompt change)

| | change | EM | F1 |
|---|---|---|---|
| v2 | checked-dates header, bracket rule, names-only extraction | 43.8% | 55.7% |
| v3 | v2, plus facts kept when extraction names the subject instead of SUBJECT | 43.8% | 57.9% |
| v4 | back to the v1 extraction prompt, brackets stripped in code | 41.2% | 54.5% |
| v5 | v4, facts ranked by fit to the asked time | 42.5% | 54.6% |

v5 against A, paired, 95% range over pages:

| slice | n | EM difference | range |
|---|---|---|---|
| all | 80 | +2.5 | -10.6 to +13.1 |
| answerable | 68 | +10.3 | 0.0 to +19.7 |
| unanswerable | 12 | -41.7 | -71.4 to 0.0 |
| PEP (P39) | 18, 5 pages | -27.8 | -47.6 to -5.9 |

- Gate (+5 EM) still not met. The differences between v2 and v5 are 1 or 2 questions, so they are noise.
- D finds more answers but abstains too rarely. A often abstains because retrieval missed, which the unanswerable questions reward.
- The PEP slice is the product's use case and D is behind on it. It needs more dev pages before any claim.
- These 20 pages have now been tuned on four times. Any further choice needs fresh dev pages.
- At about 260 test questions the range is roughly 6 points either way, so a small lead could not be shown.

### Dev result before the test (30 pages, 124 questions, 10 of the pages were new political-office pages)

| slice | n | A EM | D EM | EM difference | A F1 | D F1 | F1 difference |
|---|---|---|---|---|---|---|---|
| all | 124 | 38.7% | 41.1% | +2.4 [-6.6, +10.8] | 45.3% | 53.5% | +8.2 [-0.6, +17.2] |
| answerable | 106 | 35.8% | 43.4% | +7.5 [-1.8, +15.7] | 43.6% | 57.8% | +14.3 [+5.3, +23.5] |
| unanswerable | 18 | 55.6% | 27.8% | -27.8 [-50.0, -6.2] | | | |
| PEP (P39) | 62 | 41.9% | 35.5% | -6.5 [-19.4, +6.6] | 46.1% | 49.6% | +3.6 [-10.4, +16.8] |

- The +5 EM gate is not met. D is not shown to beat A on EM, and is behind on EM for political offices.
- Removed: the fallback to facts of any type. It was used 8 times and never produced a right answer.
- Tried and dropped: a shared prompt rule to name offices without number or constituency (A +1, D -1 of 44).
- Leading ordinals are stripped in code; the rule was chosen on the 10 new pages, so they are no longer unseen.
- Some questions marked unanswerable are answered by the page. Example: the page says North American Aviation
  owned Rocketdyne from 1955 to 1967, the question asks about early 1966 and the gold answer is empty.
  Scores are left as the official scorer gives them.
- Spent so far: $1.87 of $4.

### Demo site (`make demo`, http://localhost:8000)

- Needs HydraDB and no LLM key. Facts for eight people are in `demo/people.json`, taken from the pilot extraction.
- Each check is one HydraDB query for posts that overlap the 12 months up to the date (20 to 71 ms in a first try).
- Verdicts follow the source's precision: "left in 2008" gives "possibly" for a day in 2008, never "yes".
- The comparison shows recorded pilot answers, including the ones Graise gets wrong.
- The people were picked for clear dates, and the site says so. The scores on it are typed into `web/src/results.json`
  from the dev run; replace them after the test run.
- The date is written out (12 April 2007) because a browser date box shows 04/12/2007, which depends on the country.

## Sun 13 Dec: how judges will run this, and what earlier events asked for

Sources: hackhydra.hydradb.com (August event, official), one November entry's published form answers
(github.com/toufiqfarhan0/hydradb-hack-nov, docs/SUBMISSION.md). No official list of winners was found; two projects
call themselves winners of smaller HydraDB events (ClawForge, HydraSwarm) and neither gives the judges' reasons.
The December page on Luma has no submission or judging details, so all of this is a guide, not this event's rules.

- August required a form, a public repo with README, run steps, attribution and an open-source license, and a video of
  3 minutes or less. No license or no video meant disqualification. Criteria: technical execution, use of HydraDB and
  the graph, completeness and usability, quality of results, originality.
- November's form asked two things: "What you measured, your baseline, and the improvement over it. Also where HydraDB
  and the graph are doing the real work", and "Who wants it, and link to your social post tagging the HydraDB account".

Tried as a judge, from a fresh clone with its own GRAISE_HOME: `make demo` failed (nothing installed the venv) and
`make test` failed (no TimeQA data). Both now fetch what they need. Install took 108 s.
HYDRADB_URL and HYDRADB_TOKEN stay empty unless the judge uses a HydraDB they already run; then both are needed.
Then `make demo` ran from the fresh clone: ready in 31 s with packages installed and HydraDB still to download, and four known
answers came back right. Two earlier tries failed and led to fixes: another HydraDB on the same port (now a clear
message) and a dropped network (the download now retries).

Online copy: Vercel cannot keep a HydraDB node running, so `api/` answers from `demo/hosted.json`, the facts as HydraDB
returned them, through the same verdict code. The site says so.

## Sun 13 Dec: make eval, and two corrections

- The 30 dev pages are 20 random ones plus 10 drawn from the remaining pages about political offices. The first README
  called them "30 dev pages". `--offices 10` now reproduces the same 124 questions, and the report states the rule.
- In the earlier dev table, vector RAG searched 20 pages for 80 of the questions and 30 for the other 44. Now it searches
  all 30 for every question: A went from 38.7% to 37.1% EM. D did not change (41.1%).
- Condition E (no date filter) ran for the first time: 39.5% EM, 52.6% F1. D minus E is +1.6 EM points [-2.3, +5.6].
  The ablation does not show that the interval query raises accuracy. Do not claim it does.
- `make eval` with no key: 482 of 482 replies came from the saved ones, 58 s with embeddings cached. Spent so far: $2.12 of $4.

## Sun 13 Dec: plan for the final test, written before running it

- `make eval SPLIT=test PAGES=55 OFFICES=0`: 55 pages drawn at random (seed 13) from `test.hard.json`, all 227 of their
  questions (41 about political offices, 31 with no answer). No office pages are added, so the scores stand for the file.
- 55 pages is what the rest of the $4 budget covers. None of them is in the dev file.
- Conditions A, D and E, with the prompts, settings and code of this commit. Main comparison: D minus A, exact match and F1.
- It is run once and published whatever it shows. Nothing is tuned afterwards. The model is asked 4 questions at a time,
  then the run is replayed one at a time from the saved replies, so that search time is measured cleanly.

## Sun 13 Dec: final test result

Run once at commit `1f7e653` with the plan above: 883 replies asked for, no failed chunks, 839 s. The replay from the saved
replies gave the same 681 answers. Total spent: $3.73 of $4. No more model calls are planned.

| | A | D | E |
|---|---|---|---|
| EM, all (227) | 41.4% | 51.1% | 52.4% |
| F1, all | 50.7% | 62.5% | 62.2% |

- D minus A: +9.7 EM points [+1.8, +17.7], +11.8 F1 [+4.5, +19.5]. The +5 gate is met by the estimate, not by the whole range.
- D minus E: -1.3 EM [-5.4, +2.9]. The date filter does not raise accuracy overall. On political offices it is +9.8
  [+2.3, +20.0], but that is 41 questions on 11 pages, one of several groups looked at, and dev did not show it.
- D is worse on questions with no answer: 54.8% against 83.9%.

## Mon 14 Dec: from demo to product

A host wrote that everyone focuses on benchmarks and that they want a product, with an engine strong enough to beat RAG on
them. The engine stays as tested: its prompts, settings and code paths for the benchmark did not change after the final test.

- Built the screening desk (`desk.py`, `casework.py`): customer list, documents, marks, decision, case file. It replaces the
  eight-person demo. The sample customers are invented; reading their eight documents cost $0.02. Spent so far: $3.76 of $4.
- Alternatives: keep the one-person checker and add an upload (does not match how analysts work), or a question box over
  documents (is the benchmark again). An always-on public server would let visitors add documents; left out for cost.
- A post without a mark counts. Leaving it out would let someone drop out of the check without anyone having looked.
- If two documents disagree and it matters on the day, the standing is "unclear". Extra checks are dated from the later one.
- Council seats were read as memberships and a state company as an employer, so the desk lists those kinds of fact too.
- `a.id IN $who` made HydraDB scan the whole graph, so the list is now a node with a link to each customer.
- SelfGraph 0.3.0 has no call that deletes a source, only one that marks it as replaced. The desk deletes the text, evidence and
  source nodes itself; `tests/test_hydradb.py` checks on a real node that none are left.

### After two reviews of the desk, same day

- The list showed "Left .." when one document gave no end and another did. It now shows the post with dates of its own.
- A decision in the list names the day it was made for: the standing beside it moves with the day line, the decision does not.
- A first start that was cut short blocked every later one. Seeding can now be repeated.
- The list read every past decision of each customer to show the newest. It now reads one.
- Not done: `make eval-quick`, which the plan in GRAISE.md names. `make eval` already runs without a key.
- Kept: four of the seven samples are "unclear". Showing that a document does not settle the date is what the desk is for.
