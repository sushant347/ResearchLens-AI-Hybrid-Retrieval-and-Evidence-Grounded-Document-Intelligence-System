# Week 8 results

**Reject E5 for promotion.** It abstained on every comparison question. Keep the original ranked passage search. [Decision audit](WEEK08_FAILURE_ANALYSIS.md) · [Frozen inputs](../configs/week08_frozen.json) · [Archive](week08_runs.zip)

## Matched comparison

Each supported column counts complete labelled phrase coverage. E0 counts search results passing the cosine threshold with all evidence retrieved. E1 and E2 are the original and rejected Week 7 readers. E5 is the frozen Week 8 candidate. E7 supplies reference chunks to E5. Only the final column counts unsupported acceptances, in E1 / E2 / E5 order.

| Suite | BM25 top 3 | E0 | E1 | E2 | E5 | E7 | Unsupported |
|---|---:|---:|---:|---:|---:|---:|---|
| Week 4 test | 18/18 | 11 | 16 | 16 | 0 | 0 | 0 / 0 / 0 of 12 |
| Paraphrases | 9/10 | 5 | 6 | 7 | 0 | 0 | 0 / 1 / 0 of 6 |
| Confirmation | 12/12 | 12 | 11 | 12 | 0 | 0 | 0 / 1 / 0 of 12 |
| Historical | 15/20 | 14 | 3 | 3 | 0 | 0 | 0 / 0 / 0 of 3 |
| Week 5 | 60/60 | 60 | 60 | 60 | 0 | 0 | 0 / 20 / 0 of 60 |
| Week 6 | 40/40 | 40 | 39 | 39 | 0 | 0 | 0 / 0 / 0 of 40 |
| Week 7 | 30/30 | 24 | 30 | 30 | 0 | 0 | 0 / 0 / 0 of 30 |
| Total | 184/190 | 166 | 165 | 167 | 0 | 0 | 0 / 22 / 0 of 163 |

E0 returned related passages for 138/163 unsupported requests. E5 rejected 190/190 supported questions and had 0/130 literal and typed matches on labelled supported questions. No insufficient answers were accepted because no answers were given.

Descriptive 95% Wilson intervals for cited coverage are 81.3–90.9% for E1, 82.5–91.8% for E2 and 0–2.0% for E5. Unsupported acceptance intervals are 0–2.3%, 9.1–19.6% and 0–2.3%. E5 historical oracle coverage was 0/20 (0–16.1%) and paraphrase oracle coverage was 0/10 (0–27.8%). Related templates, exposed labels and repeated families limit these intervals. They cannot estimate independent performance.

## Development selection

Each family supplied three positive and three negative questions. E0 returned all 30 positive evidence sets and also passed 27/30 unsupported cases. For readers the positive column requires cited coverage and short-answer agreement. The insufficient column counts accepted positives failing this stricter check.

| Profile | Complete | Unsupported accepted | Insufficient | Median / p95 ms |
|---|---:|---:|---:|---:|
| E1 control | 22/30 | 0/30 | 3 | See traces |
| E2 rejected | 25/30 | 4/30 | 3 | See traces |
| E3 single clause, margin 0 | 26/30 | 0/30 | 0 | 83.76 / 163.34 |
| E3 margin 3 | 26/30 | 0/30 | 0 | 83.13 / 162.47 |
| E4 context, margin 0 | 29/30 | 0/30 | 0 | 83.11 / 162.40 |
| E4 margin 3 | 29/30 | 0/30 | 0 | 83.12 / 162.37 |
| E5 two readers, margin 0 | 30/30 | 0/30 | 0 | 386.80 / 796.23 |
| E5 margin 3 | 30/30 | 0/30 | 0 | 386.74 / 796.09 |

Scope accounted for three E3 losses. One multipart loss remained under E4. E5 scored 3/3 positives and rejected 3/3 negatives in each family. Its positive interval is 88.6–100% and unsupported interval is 0–11.4%. The first and second raw pools matched exact answers on 28/30 and 29/30. Their union matched 30/30. Injecting the labelled spans directly into E4 gave 30/30 on positives. This is an isolation check. The E5 timing tie was within ordinary measurement noise. No separate entailment model was evaluated.

## CPU measurements

Four threads. Regression reader initialization took 16.06 seconds after imports and file checks. Historical corpus preparation took 28.95 seconds, others 0.02–0.22 seconds. Development timings sum shared retrieval, included reader wall times and verification. First reader median/p95 was 82.85/162.10 ms, second 302.30/625.22 ms and E5 verification 0.18/0.43 ms. Normal regression directly timed retrieval through verification, excluding scoring, oracle and indexing. Median/p95 was 0.15/302.19 ms across 353 and 0.92/1.23 ms on historical, where every request skipped model inference. This is early rejection, not a speed gain for answering. No isolated peak memory measurement was captured.
