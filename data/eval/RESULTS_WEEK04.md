# Week 4 results

This file preserves the incoming Week 4 results. The later [stabilization report](../../docs/WEEK04_STABILIZATION_REPORT.md) records the new implementation, before/after experiments and outstanding requirements.

Status: **partial**. Real models ran on Windows 11, Python 3.12.10. The evidence verifier is not ready to promote.

## Week 3 reproduction
The Week 3 held-out metrics reproduced: dense Recall@3 0.625, BM25 0.800, hybrid 0.650, cosine gate
false accept 1/3 and false reject 1/20.

## New synthetic benchmark (30 dev / 30 test, threshold 0.8)
Every method reached Hit@3 and Recall@3 of 1.000 (dense dev MRR 0.926, all other MRR 1.000).
Retrieval is at ceiling, so it cannot rank methods. All fusion-grid trials tied; the saved depth 5 and c 5
are tie-breaks, not improvements.

| Gate (hybrid ranking) | Dev false accept / reject | Test | Paraphrase (16) |
|---|---|---|---|
| E6 cosine | 2/12, 9/18 | 2/12, 11/18 | 1/6, 8/10 |
| E7 verifier | 1/12, 4/18 | 2/12, 2/18 | 0/6, 10/10 |

## Paraphrase set retrieval
| Method | Hit@3 | MRR@3 |
|---|---:|---:|
| BM25 | 0.900 | 0.800 |
| Dense / equal RRF / routed | 1.000 | 0.933 |
| BM25 + rerank / RRF + rerank | 1.000 | 1.000 |

Ten answerable questions only, so differences are one or two questions.

## Test p50 latency (warm, median of 5)
BM25 0.24 ms, dense and RRF about 11 ms, reranked about 36-37 ms. Tiny corpus.

## Limitations
One author wrote the new documents, questions and verifier. The verifier refused every reworded
answerable question and, offline, accepted only 1/11 answerable Week 2 questions. Not done:
live Ollama check, model revision pinning, cold-load timing,
120-question stretch, table fixtures, paired bootstrap, independent review.

## Week 2 frozen split (23 questions, 20 answerable; regression comparison)
Corrected evaluator: source, page, phrase and alternative labels are checked.

| Method | Hit@3 | Recall@3 | MRR@3 | p50 ms |
|---|---:|---:|---:|---:|
| BM25 | 0.850 | 0.800 | 0.683 | 1 |
| Dense | 0.650 | 0.625 | 0.550 | 10 |
| Equal RRF | 0.700 | 0.650 | 0.617 | 10 |
| RRF weight 0.7 | 0.700 | 0.675 | 0.592 | 11 |
| RRF weight 0.8 | 0.800 | 0.775 | 0.667 | 11 |
| BM25 + rerank | 0.750 | 0.725 | 0.675 | 193 |
| RRF + rerank | 0.750 | 0.725 | 0.667 | 322 |
| Routed | 0.700 | 0.675 | 0.625 | 18 |

Gates on equal RRF: cosine (cutoff from synthetic dev) false accept 0/3, false reject 4/20.
Verifier: 0/3 and 19/20.

## Decision
Keep BM25 as the default ranker. Do not enable reranking or the new verifier by default. Keep the
Week 3 calibrated cosine gate (`app_v3.py`) as the baseline gate. Targets for Hit@3, Recall@3 and
MRR@3 were not met. Next: an answerability model with a no-answer option, evaluated on new questions.
