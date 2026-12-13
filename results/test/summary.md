# Results

227 questions on 55 pages of TimeQA's hard test file: 55 drawn at random. This is the final test.

Written by `make report` from the recorded answers. Do not edit it by hand.

## Accuracy

Scored with TimeQA's own functions. Exact match needs the same words as the benchmark's answer; F1 gives part of the score for part of the words.

**All questions** (227)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 41.4% (33.6% to 49.3%) | 50.7% |
| Graise | 51.1% (43.3% to 59.3%) | 62.5% |
| Graise without the date check | 52.4% (44.1% to 60.9%) | 62.2% |

**Questions with an answer** (196)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 34.7% (26.6% to 43.4%) | 45.4% |
| Graise | 50.5% (41.6% to 59.8%) | 63.7% |
| Graise without the date check | 50.0% (40.7% to 59.3%) | 61.4% |

**Questions with no answer** (31)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 83.9% (73.3% to 94.1%) | 83.9% |
| Graise | 54.8% (35.3% to 75.0%) | 54.8% |
| Graise without the date check | 67.7% (48.3% to 86.7%) | 67.7% |

**Political offices** (41)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 22.0% (12.0% to 34.2%) | 39.2% |
| Graise | 43.9% (26.7% to 65.9%) | 67.1% |
| Graise without the date check | 34.1% (20.0% to 51.4%) | 53.7% |

**Everything else** (186)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 45.7% (37.0% to 54.2%) | 53.2% |
| Graise | 52.7% (43.9% to 60.9%) | 61.4% |
| Graise without the date check | 56.5% (46.8% to 65.6%) | 64.1% |

## Graise minus vector RAG

|  | Questions | Exact match, points | F1, points | Won / lost |
| --- | --- | --- | --- | --- |
| All questions | 227 | +9.7 (+1.8 to +17.7) | +11.8 (+4.5 to +19.5) | 42 / 20 |
| Political offices | 41 | +22.0 (+5.3 to +41.5) | +27.9 (+17.4 to +42.2) | 10 / 1 |
| Everything else | 186 | +7.0 (-1.2 to +15.5) | +8.3 (+0.3 to +16.1) | 32 / 19 |
| Questions with an answer | 196 | +15.8 (+7.7 to +24.5) | +18.3 (+10.7 to +26.1) | 41 / 10 |
| Questions with no answer | 31 | -29.0 (-51.6 to -6.9) | -29.0 (-51.6 to -6.9) | 1 / 10 |

## Graise minus the same without the date check

|  | Questions | Exact match, points | F1, points | Won / lost |
| --- | --- | --- | --- | --- |
| All questions | 227 | -1.3 (-5.4 to +2.9) | +0.2 (-3.9 to +4.6) | 9 / 12 |
| Political offices | 41 | +9.8 (+2.3 to +20.0) | +13.5 (+6.2 to +23.2) | 4 / 0 |
| Everything else | 186 | -3.8 (-8.1 to +0.5) | -2.7 (-7.0 to +1.4) | 5 / 12 |
| Questions with an answer | 196 | +0.5 (-3.2 to +4.5) | +2.3 (-1.5 to +6.4) | 8 / 7 |
| Questions with no answer | 31 | -12.9 (-31.0 to +2.9) | -12.9 (-31.0 to +2.9) | 1 / 5 |

Without the date check, HydraDB returns all of the person's facts of that kind and the model compares the dates itself.

Ranges are 95%, from resampling whole pages 2,000 times, because questions on one page are not independent. A range that includes 0 does not show a difference. Won and lost count exact matches that only one side got.

## Giving no answer

|  | Right when it gave none | Unanswerable questions left unanswered |
| --- | --- | --- |
| Vector RAG | 28.0% | 83.9% |
| Graise | 41.5% | 54.8% |
| Graise without the date check | 39.6% | 67.7% |

## Cost and time per question

|  | Answering | Graph, shared out | Total | Typical time | Slowest 5% from | Of which search | Tokens in / out |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Vector RAG | $0.0011 | $0.0000 | $0.0011 | 1.4 s | 2.1 s | 73 ms | 526 / 3 |
| Graise | $0.0020 | $0.0029 | $0.0049 | 3.4 s | 4.5 s | 24 ms | 887 / 39 |
| Graise without the date check | $0.0025 | $0.0029 | $0.0054 | 3.4 s | 4.8 s | 27 ms | 1124 / 39 |

Building the graph took 76 model calls and $0.65 for 1157 dated facts. It is paid once, so its share falls as more questions are asked. Vector RAG's embeddings were made on a laptop and are counted as free.

The model's time and cost are those of the original call. Search time is measured in each run.

## Examples

The first question in the file that only one side got right, each way round.

**Only Graise was right.** Who was the spouse of Nora Ephron between Jun 1979 and Jul 1979?

- TimeQA's answer: Carl Bernstein
- Vector RAG: no answer
- Graise: Carl Bernstein

Graise's path, as `kind: value | start to end | source`, best fit first:

```text
Nora Ephron
- spouse of: Carl Bernstein | 1976 to 1979 | In 1976 , she married journalist Carl Bernstein .
```

**Only vector RAG was right.** Which team did Koki Mizuno play for between Jan 2013 and Jun 2013?

- TimeQA's answer: none
- Vector RAG: no answer
- Graise: Kashiwa Reysol

Graise's path, as `kind: value | start to end | source`, best fit first:

```text
Koki Mizuno
- played for: Kashiwa Reysol | 2010 to not recorded | In the summer of 2010 , Mizuno signed for J2 League side Kashiwa Reysol .
- played for: Japan national team | 2007-03-24 to not recorded | Mizuno has 4 caps for the Japan national team , including two appearances as a substitute at the 2007 Asian Cup .
```

## How it was run

|  |  |
| --- | --- |
| Date | 2026-12-13 |
| Code | `1f7e653b2d` |
| Model | `qwen3.8-max`, temperature 0, for reading pages, reading questions and answering |
| Prices | $2 in and $6 out per million tokens |
| Replies from the model | 883 saved earlier, 0 asked for in this run |
| Embeddings | `BAAI/bge-small-en-v1.5`, 5 nearest passages |
| Questions at a time | 1 |
| `test.hard.json` | sha256 `e4df93f2c988ede5e3c24fd509653212d196f4d2d439139581ec2e2eebd0107f` |
