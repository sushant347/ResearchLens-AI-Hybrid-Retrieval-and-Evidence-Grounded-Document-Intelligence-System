# Week 5 results

**NO-GO for promotion.** On the same 60 answerable questions the frozen verifier recovered 24 additional cases over Week 4 rules. It missed 16 with all required evidence available. The test used related synthetic templates and lacks independent review. Treat the proportions as descriptive.

## Controlled comparison

Each cell reports grounded supported cases / accepted unsupported cases as two counts. Development contains 30 of each, provisional test contains 60 of each. The stable gate row measures acceptance with all gold chunks present, a weaker criterion than validating cited spans. QA alone can quote a passage without answering the question. Only the full candidate enforces every slot, cross-candidate conflict checks and a separate binary proposition path.

| Run | Development counts | Provisional counts |
|---|---:|---:|
| E0 stable cosine gate | 30 / 29 | 60 / 60 |
| E1 Week 4 rules | 18 / 0 | 20 / 0 |
| E2 QA only | 24 / 12 | 56 / 36 |
| E3 QA plus rules | 12 / 12 | 20 / 12 |
| E4 contextual matching | 24 / 12 | 44 / 12 |
| E5 full | 30 / 0 | 44 / 0 |
| E6 gold chunks for supported cases | 30 of 30 | 44 of 60 |

For unsupported cases there are no oracle labels. The evaluator reuses retrieval for those rows. E7 was unnecessary because BM25 Hit@3, Recall@3 and MRR@3 all reached 1 on both synthetic sets. E8 live generation was unavailable.

All six development configurations achieved 30 grounded, zero false accepts and zero rejections. The [selection rule](WEEK05_PLAN.md) chose 256 tokens and a raw logit margin of 6. Commit `0c8fa0d` froze the selection before a single test inference. The model gives one best candidate per window, with duplicate offsets merged. A margin compares the candidate start and end logit sum to the corresponding CLS sum. Binary questions use the proposition rule since yes or no can be absent from the passage. The full verifier quotes complete sentences. A grounded result requires coverage of every gold phrase at its source and page, plus expected polarity where labelled. This proxy does not establish human correctness or standalone accuracy of the short QA span.

## Provisional test gates

| Measure | Count | Rate | Wilson 95% interval | Gate |
|---|---:|---:|---:|---|
| Week 4 grounded | 20/60 | 33.3% | 22.7–45.9% | Reference |
| Week 5 grounded | 44/60 | 73.3% | 61.0–82.9% | Missed 90% |
| Supported paraphrases | 36/48 | 75.0% | 61.2–85.1% | Missed 90% |
| Rejected answerable | 16/60 | 26.7% | 17.1–39.0% | Above 10% |
| Unsupported accepted | 0/60 | 0% | 0–6.0% | Observed below 5% |
| Insufficient accepted | 0/60 | 0% | 0–6.0% | Zero observed |

Twelve questions asking for a hue failed lexical matching. Four questions using “permit smoking” failed the binary check against “does not allow smoking.” The logged reason below_margin for those binary cases is generic and cannot establish a QA confidence failure. The templates share structure across families and repeated errors are correlated. Wilson intervals assume independent trials and can understate uncertainty here.

## Exposed regressions

| Set | E1 grounded | E5 grounded | E6 grounded | E5 unsupported accepted |
|---|---:|---:|---:|---:|
| Original development | 17/18 | 16/18 | 16/18 | 0/12 |
| Original held-out | 14/18 | 13/18 | 13/18 | 0/12 |
| Paraphrase diagnostic | 1/10 | 3/10 | 3/10 | 0/6 |
| Historical | 1/20 | 1/20 | 1/20 | 0/3 |
| Week 4 confirmation | 11/12 | 10/12 | 10/12 | 0/12 |

The loan period and skipper plus fare cases recovered. Three earlier successes regressed. The drip duration triggered an ambiguity rejection and the lathe and tray weights ended with span boundary failures. Reason codes can reflect the final rejected candidate. Inspect the raw scores before attributing a cause. Historical Hit@3, Recall@3 and MRR@3 were .850, .800 and .683. Paraphrase values were .900, .900 and .800. Gold-chunk coverage still yielded only 30% on paraphrases (95% interval 10.8–60.3%) and 5% on historical questions (0.9–23.6%).

## CPU measurements

One pass on Windows with four intra-op threads, Python 3.12.10, torch 2.11.0+cpu, transformers 4.57.6, tokenizers 0.22.2 and numpy 2.4.3. The cached QA adapter initialized in 18.84 seconds including imports. A separate experimental CLI smoke run peaked at 548 MiB working set. The model weights occupy 133,466,376 bytes.

| Stage in provisional run | p50 ms | p95 ms |
|---|---:|---:|
| Parse | .01 | .01 |
| BM25 | .09 | .13 |
| QA | 215.33 | 424.08 |
| Verification | 3.51 | 6.94 |
| Sum of candidate stages | 218.85 | 429.33 |
| BM25 plus Week 4 rules | 2.12 | 4.05 |

Stage sums exclude startup, indexing, the separate stable cosine control, oracle runs, output and optional generation. Fine-grained timings vary with load. [Raw JSON archive](week05/predictions.zip) contains all six sweeps, baseline traces, frozen selection, test and regression predictions with category metrics, per-query ranks and timings. [SHA-256 checksums](week05/sha256.json) cover the 16 archived files.
