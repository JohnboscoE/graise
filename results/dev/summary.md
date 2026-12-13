# Results

124 questions on 30 pages of TimeQA's hard dev file: 20 drawn at random, plus 10 drawn at random from the other pages about political offices. **These are practice questions, also used for tuning. The final test has not been run.**

Written by `make report` from the recorded answers. Do not edit it by hand.

## Accuracy

Scored with TimeQA's own functions. Exact match needs the same words as the benchmark's answer; F1 gives part of the score for part of the words.

**All questions** (124)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 37.1% (26.9% to 48.2%) | 43.7% |
| Graise | 41.1% (32.5% to 50.4%) | 53.5% |
| Graise without the date check | 39.5% (30.8% to 48.6%) | 52.6% |

**Questions with an answer** (106)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 35.8% (24.3% to 49.0%) | 43.6% |
| Graise | 43.4% (34.2% to 53.4%) | 57.8% |
| Graise without the date check | 40.6% (30.8% to 50.9%) | 55.8% |

**Questions with no answer** (18)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 44.4% (18.8% to 68.4%) | 44.4% |
| Graise | 27.8% (6.2% to 50.0%) | 27.8% |
| Graise without the date check | 33.3% (11.8% to 56.2%) | 33.3% |

**Political offices** (62)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 38.7% (24.2% to 54.2%) | 42.8% |
| Graise | 35.5% (23.6% to 47.5%) | 49.6% |
| Graise without the date check | 33.9% (21.3% to 46.0%) | 49.9% |

**Everything else** (62)

|  | Exact match (95% range) | F1 |
| --- | --- | --- |
| Vector RAG | 35.5% (21.4% to 52.8%) | 44.5% |
| Graise | 46.8% (34.7% to 61.1%) | 57.3% |
| Graise without the date check | 45.2% (33.3% to 59.6%) | 55.2% |

## Graise minus vector RAG

|  | Questions | Exact match, points | F1, points | Won / lost |
| --- | --- | --- | --- | --- |
| All questions | 124 | +4.0 (-4.1 to +11.7) | +9.8 (+1.9 to +18.0) | 14 / 9 |
| Political offices | 62 | -3.2 (-14.5 to +9.2) | +6.8 (-5.4 to +18.6) | 5 / 7 |
| Everything else | 62 | +11.3 (+1.8 to +20.3) | +12.8 (+2.6 to +23.5) | 9 / 2 |
| Questions with an answer | 106 | +7.5 (-1.1 to +15.7) | +14.3 (+5.3 to +23.3) | 14 / 6 |
| Questions with no answer | 18 | -16.7 (-33.3 to -4.8) | -16.7 (-33.3 to -4.8) | 0 / 3 |

## Graise minus the same without the date check

|  | Questions | Exact match, points | F1, points | Won / lost |
| --- | --- | --- | --- | --- |
| All questions | 124 | +1.6 (-2.3 to +5.6) | +0.9 (-2.8 to +4.7) | 4 / 2 |
| Political offices | 62 | +1.6 (-3.4 to +7.7) | -0.3 (-4.9 to +4.9) | 2 / 1 |
| Everything else | 62 | +1.6 (-3.9 to +7.1) | +2.1 (-3.6 to +7.8) | 2 / 1 |
| Questions with an answer | 106 | +2.8 (-1.0 to +7.5) | +2.0 (-1.7 to +6.2) | 4 / 1 |
| Questions with no answer | 18 | -5.6 (-18.8 to +0.0) | -5.6 (-18.8 to +0.0) | 0 / 1 |

Without the date check, HydraDB returns all of the person's facts of that kind and the model compares the dates itself.

Ranges are 95%, from resampling whole pages 2,000 times, because questions on one page are not independent. A range that includes 0 does not show a difference. Won and lost count exact matches that only one side got.

## Giving no answer

|  | Right when it gave none | Unanswerable questions left unanswered |
| --- | --- | --- |
| Vector RAG | 16.3% | 44.4% |
| Graise | 35.7% | 27.8% |
| Graise without the date check | 27.3% | 33.3% |

## Cost and time per question

|  | Answering | Graph, shared out | Total | Typical time | Slowest 5% from | Of which search | Tokens in / out |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Vector RAG | $0.0011 | $0.0000 | $0.0011 | 1.5 s | 2.5 s | 30 ms | 558 / 3 |
| Graise | $0.0020 | $0.0034 | $0.0054 | 3.4 s | 5.4 s | 41 ms | 904 / 39 |
| Graise without the date check | $0.0026 | $0.0034 | $0.0060 | 3.4 s | 5.6 s | 45 ms | 1200 / 39 |

Building the graph took 46 model calls and $0.42 for 701 dated facts. It is paid once, so its share falls as more questions are asked. Vector RAG's embeddings were made on a laptop and are counted as free.

The model's time and cost are those of the original call. Search time is measured in each run.

## Examples

The first question in the file that only one side got right, each way round.

**Only Graise was right.** Henry Dundas, 1st Viscount Melville took which position in late 1770s?

- TimeQA's answer: Lord Advocate
- Vector RAG: no answer
- Graise: Lord Advocate

Graise's path, as `kind: value | start to end | source`, best fit first:

```text
Henry Dundas, 1st Viscount Melville
- held position: Dean of the Faculty of Advocates | not recorded to 1785 | Until 1785 he served also as Dean of the Faculty of Advocates .
- held position: Home Secretary | not recorded to 1794-07 | Although Dundas was replaced as Home Secretary by the Duke of Portland in July 1794 , Pitt nonetheless wished to maintain direction of the war effort in Dundas trusted hands , and so created for him the new office of Secretary of State for War .
- held position: Lord Advocate | 1775 to not recorded | He became Solicitor General for Scotland in 1766 ; but after his appointment as Lord Advocate in 1775 , he gradually relinquished his legal practice to devote his attention more exclusively to public affairs .
```

**Only vector RAG was right.** What was the position of Saiyid Nurul Hasan after Mar 1993?

- TimeQA's answer: Governor of West Bengal
- Vector RAG: Governor of West Bengal
- Graise: no answer

Graise's path, as `kind: value | start to end | source`, best fit first:

```text
Saiyid Nurul Hasan
- held position: Governor of West Bengal | 1989 to 1993 | He was the Governor of West Bengal from 1986 to 1989 and then again from 1989 to 1993 .
```

## How it was run

|  |  |
| --- | --- |
| Date | 2026-12-13 |
| Code | `68196a0383` |
| Model | `qwen3.8-max`, temperature 0, for reading pages, reading questions and answering |
| Prices | $2 in and $6 out per million tokens |
| Replies from the model | 482 saved earlier, 0 asked for in this run |
| Embeddings | `BAAI/bge-small-en-v1.5`, 5 nearest passages |
| Questions at a time | 1 |
| `dev.hard.json` | sha256 `de3d9f714ed4656f967847470e07180cb08b9339bc4ac365f8a7f9b621b789f0` |
