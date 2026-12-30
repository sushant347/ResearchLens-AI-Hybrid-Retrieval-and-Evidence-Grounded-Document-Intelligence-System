# ResearchLens AI · Week 4 completion audit

**Status — merged, partially complete.** The Week 4 implementation is experimental. It extends the project with weighted reciprocal rank fusion, optional cross-encoder reranking, a routing heuristic, evidence verification, a new benchmark and a separate CLI. Several acceptance criteria still need work, particularly evidence sufficiency and reproducibility.

## Merge and verification

- Source snapshot [`e709c32`](https://github.com/sushant347/ResearchLens-AI-Hybrid-Retrieval-and-Evidence-Grounded-Document-Intelligence-System/tree/e709c328cd0a78ba712fbee15d1c6176a26c10b0) (the source commit labels itself partial).
- Integration merge `af33161` based on the published GitHub main.
- The merge introduced 30 changed paths and completed without conflicts. The Week 1–3 entry points, modules, existing tests, dependency locks and frozen benchmark files checked against the published Week 3 branch are identical.
- Independently ran `python -m pytest -q` in the project virtual environment. **76 tests passed** (54 earlier tests and 22 additional cases). `pip check` reported no broken requirements.
- Re-ran Week 3 against the original 23 held-out questions. BM25 Recall@3 was 0.800, hybrid 0.650 and both dense modes 0.625. Qdrant and NumPy parity passed on 38 queries with a maximum score difference of 1.58 × 10⁻⁷. Every original cosine gate accepted 9 of 10 unsupported near-misses. These values reproduce the published baseline.
- Loaded the real cross-encoder on CPU during this audit. The cached model revision resolved to `233902d25c440f23af6f7d6e94d2946bac0bee0a`. In a controlled two-passage ranking, the answer-bearing ticket-price passage ranked first (9.226 score), before an unrelated ferry schedule (−11.272). The repository still leaves the cross-encoder revision unpinned.

## Requirements review

| Requirement | Assessment | Evidence and remaining work |
|---|---|---|
| Historical baseline and contracts | Partial | The original benchmark code and data are preserved. The v4 trace has branch IDs, fusion order, rerank order, gate reason and timing. The evaluator drops most of that trace and lacks the required extraction, chunk, candidate, fusion and verifier failure classification. |
| Weighted rank fusion | Implemented | Weighted RRF, duplicate handling, zero-weight behavior, deterministic ties and pre-ranking filters are covered by code and tests. The author reports a development-only grid. Candidate-union recall is missing from the evaluator output. |
| Cross-encoder reranking | Partial | CPU cross-encoder wrapper, stable IDs, scores, tie handling and retrieval-order fallback are implemented. The saved revision is null. The truncation detector is defined but the pipeline does not call or log it. |
| Query routing | Partial | Deterministic identifier and quotation routing is implemented. The requested numeric/unit, question-type and lexical-overlap features and ten-query routing analysis are absent. |
| Evidence sufficiency and abstention | Partial | Rule-based support, missing-attribute, missing-part, conflict and empty-candidate decisions are implemented. The gate still rejects all ten supported paraphrase questions in the audit. The citation validator accepts some unsupported generated claims. |
| Expanded benchmark | Partial | Meets the core 60-question size. The development and test document families are disjoint, and every labelled evidence phrase resolves to its source page. Category labels, unsupported explanations, stable evidence IDs and independent annotation review are missing. The extra paraphrase set shares document families with development and test, so it is a diagnostic set. |
| Fair evaluation and calibration | Partial | An E0–E8 evaluator, development-only tuning/freeze checks, config digest and benchmark hash exist. It does not record candidate recall, acceptance of insufficient evidence on answerable questions, full per-query traces, corpus hash, resolved model revision or separate cold-load and stage latency in the saved report. |
| CLI and regression tests | Partial | A separate CLI supports interactive sessions, filters, reranking, traces and extractive or optional Ollama output. The new tests pass. The threshold constructor accepts out-of-range values, and the shipped config defaults to hybrid plus the experimental evidence gate despite the branch report's recommendation to retain BM25 and the Week 3 gate. |
| Documentation and release | Partial | README, combined progress and the branch's results report describe the work and limitations. Model pinning, live Ollama and a reproducible final release profile remain outstanding. |

## Independently reproduced Week 4 benchmark

I used the existing committed configuration with threshold 0.8 and ran the offline BM25 evaluator without recalibrating or changing the test data. The offline mode uses word-sized chunks and model-free BM25. These results verify the code path available in this checkout and are distinct from the author-reported real-model experiment.

| Dataset | Answerable / unsupported | Hit@3 | Recall@3 | MRR@3 | False accept | False reject |
|---|---:|---:|---:|---:|---:|---:|
| Development | 18 / 12 | 1.000 | 1.000 | 1.000 | 1 / 12 | 4 / 18 |
| Held-out | 18 / 12 | 1.000 | 1.000 | 1.000 | 2 / 12 | 2 / 18 |
| Paraphrase diagnostic | 10 / 6 | 0.900 | 0.900 | 0.800 | 0 / 6 | 10 / 10 |

The held-out offline gate had a 16.7% unsupported acceptance rate and an 11.1% answerable rejection rate. The paraphrase gate rejected 100% of answerable queries. Perfect retrieval on the small synthetic split therefore offers limited evidence for the broader answerability requirement.

Dataset audit. The 60 primary question IDs are unique. Source documents are `clinic.txt`, `greenhouse.txt`, `library.txt` in development and `ferry.txt`, `observatory.txt`, `workshop.txt` in held-out. The 16 paraphrase questions also have unique IDs. Both files' evidence labels were checked against the six ingested documents, with no extraction issues.

The primary dataset SHA-256 is `df5ec0cb0c16c2ab1d4060f7cc697b2b464cbbdc2c9766e298accb2ad3970546`. The paraphrase dataset SHA-256 is `d84803658f6851d80008c7da883e403d806bea5c24ac9373c07f66970eb03adf`.

## Real-model Week 4 replay

The Week 4 evaluator also ran with the actual MiniLM encoder, local Qdrant and the downloaded cross-encoder, using the saved configuration and one timing repeat. The synthetic held-out set reached 1.000 Hit@3, Recall@3 and MRR@3 for every ranking mode. The real verification gate accepted 2 of 12 unsupported queries and rejected 2 of 18 answerable queries. The original cosine gate accepted 2 of 12 and rejected 11 of 18 on the same ranking. The synthetic development counts reproduced as well.

| Ranking | Held-out Recall@3 | Held-out stage p50 | Paraphrase Recall@3 | Paraphrase MRR@3 |
|---|---:|---:|---:|---:|
| BM25 | 1.000 | 0.87 ms | 0.900 | 0.800 |
| Dense | 1.000 | 17.39 ms | 1.000 | 0.933 |
| Equal RRF | 1.000 | 17.19 ms | 1.000 | 0.933 |
| RRF weight 0.7 | 1.000 | 17.45 ms | 1.000 | 0.833 |
| RRF weight 0.8 | 1.000 | 17.61 ms | 0.900 | 0.800 |
| BM25 + cross-encoder | 1.000 | 112.16 ms | 1.000 | 1.000 |
| RRF + cross-encoder | 1.000 | 130.13 ms | 1.000 | 1.000 |
| Routed | 1.000 | 18.42 ms | 1.000 | 0.933 |

The timing sums the evaluated pipeline stages and excludes model initialization. Cross-encoder reranking improved the pre-gate ordering on the paraphrase diagnostic, but **every real-model ranking still rejected all ten supported paraphrase queries** after evidence verification. The real-model replay confirms that relevance and support remain separate concerns.

## Independent evidence and citation probes

Using the passage `The Quartz shelf holds 42 samples.` and the committed threshold, direct capacity was correctly accepted, and price and weight-related missing evidence were handled by the gate. A paraphrased capacity question using “accommodate” was rejected at score 0.75. The yes/no question about holding 100 samples returned the capacity evidence.

Two generated-answer checks demonstrate an important limitation of the current citation validator.

- `The shelf is waterproof [S1].` passed even though the passage contains no waterproofing evidence.
- `The shelf costs 42 dollars [S1].` passed because the number appears in the passage, even though its attribute and units differ.

The `Config` constructor also accepted `threshold=-1`. The v4 CLI and verifier require further validation before their default behavior can be considered ready for supported-answer generation.

## Historical ranking regression with real models

The [Week 4 results](../data/eval/RESULTS_WEEK04.md) reported the following frozen Week 2/3 outcomes. The independent real-model replay reproduced every retrieval metric exactly.

| Retrieval profile | Hit@3 | Recall@3 | MRR@3 |
|---|---:|---:|---:|
| BM25 | 0.850 | 0.800 | 0.683 |
| Dense | 0.650 | 0.625 | 0.550 |
| Equal RRF | 0.700 | 0.650 | 0.617 |
| Weighted RRF at 0.8 | 0.800 | 0.775 | 0.667 |
| BM25 + cross-encoder | 0.750 | 0.725 | 0.675 |
| RRF + cross-encoder | 0.750 | 0.725 | 0.667 |

BM25 remains the best ranker on the historical set. Cross-encoder reranking reduced historical Recall@3 in the replay, and the new verifier rejected 19 of 20 answerable cases in every mode. The old cosine gate, using the v4 saved cutoff, rejected four of 20 and accepted zero of three unsupported questions. These historical queries are regression examples with previously exposed results.

## Completion decision

Week 4 has a functioning experimental retrieval and verification pipeline, a benchmark, and passing regression tests. The full acceptance specification is still open. Before promoting the gate or declaring the Week 4 release complete, address the unsupported claim and unit checks, paraphrase coverage, invalid config and default mismatch, diagnostic logging, model revision pinning, and independent benchmark review. Keep the previous verified Week 3 baseline available for comparison. Live Ollama generation remains unverified. The 120-question expansion and approximately 80-test target are stretch goals.

## Reproduce the independent checks

Run from the repository root using the project virtual environment.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m pytest -q
& $python -m pip check
& $python -X utf8 evaluate_v4.py --offline --split dev --output artifacts/week04/audit-offline-dev.json --repeats 1
& $python -X utf8 evaluate_v4.py --offline --split test --output artifacts/week04/audit-offline-test.json --repeats 1
& $python -X utf8 evaluate_v4.py --offline --split test --benchmark data/eval/week04_paraphrase.json --output artifacts/week04/audit-offline-paraphrase.json --repeats 1
```

For real-model replay, configure the existing model cache and English OCR language files as described in README. The audit used four CPU threads and left the committed calibration unchanged.

```powershell
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
$env:OMP_NUM_THREADS = '4'
& $python -X utf8 evaluate_v3.py --data artifacts/week02/corpus --depth 10 --constant 10 --negative-probe data/eval/week03_near_misses.json --out artifacts/week04/audit-week3-regression.json --calibration-out artifacts/week04/audit-week3-calibration.json
& $python -X utf8 evaluate_v4.py --split dev --repeats 1 --output artifacts/week04/audit-real-dev.json
& $python -X utf8 evaluate_v4.py --split test --repeats 1 --output artifacts/week04/audit-real-test.json
& $python -X utf8 evaluate_v4.py --split test --benchmark data/eval/week04_paraphrase.json --repeats 1 --output artifacts/week04/audit-real-paraphrase.json
& $python data/eval/make_week04_frozen.py
& $python -X utf8 evaluate_v4.py --split test --data artifacts/week02/corpus --benchmark artifacts/week04/frozen.json --config artifacts/week04/frozen-config.json --repeats 1 --output artifacts/week04/audit-real-frozen.json
```

The [README](../README.md) describes the experimental commands and the [source Week 4 report](../data/eval/RESULTS_WEEK04.md) provides the author's real-model measurements.
