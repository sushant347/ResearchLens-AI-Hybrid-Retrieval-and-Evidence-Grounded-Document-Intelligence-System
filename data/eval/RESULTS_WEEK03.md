# Week 3 retrieval and document repair results

Week 3 compares exact NumPy and Qdrant search, BM25, and reciprocal rank fusion on the original [35 Week 2 questions](week02.json). The frozen split has 12 development questions with two unsupported examples and 23 held-out questions with three unsupported examples. A hit requires the source, page, and labelled evidence phrase. Recall measures the fraction of required evidence items returned. Complete evidence requires every item.

## Held-out results

All four modes used the same 127 extracted pages, 396 chunks, pinned MiniLM weights, OCR settings, and top three results. The 220-token windows used a 32-token overlap. Every chunk fit the model’s 254-content-token budget. Development tuning evaluated candidate depths 5, 10, 20 and 40 with RRF constants 10, 30 and 60. The selected hybrid settings were depth **10** and constant **10**, with 0.900 development Recall@3.

| Mode | Hit@3 | Recall@3 | MRR@3 | Complete evidence | Retrieval p95 | Retrieval + gate p95 | False accept | False reject |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NumPy exact | 0.650 | 0.625 | 0.550 | 12 / 20 | 19.38 ms | 39.28 ms | 1 / 3 | 1 / 20 |
| Qdrant exact | 0.650 | 0.625 | 0.550 | 12 / 20 | 20.60 ms | 38.29 ms | 1 / 3 | 1 / 20 |
| BM25 | 0.850 | 0.800 | 0.683 | 15 / 20 | 1.45 ms | 19.51 ms | 1 / 3 | 1 / 20 |
| Hybrid RRF | 0.700 | 0.650 | 0.617 | 12 / 20 | 20.88 ms | 39.64 ms | 1 / 3 | 1 / 20 |

BM25 found evidence for 17 of 20 answerable queries. NumPy and Qdrant found evidence for 13, and hybrid found evidence for 14. The answerable-query denominator is 20. Timings represent a single warm-query run and exclude model startup and collection setup. The gate adds question encoding even when the retrieval mode itself uses only lexical search.

Exact Qdrant parity passed on 38 queries, including combined source, kind and page filters, plus an empty filter result. The maximum cosine difference from NumPy was **1.58 × 10⁻⁷**, within the 10⁻⁵ tolerance. Automated tests also exercise tied results at the top-k boundary and persistence recovery.

## Abstention

Each mode independently selected 0.375 on its development scores, using the largest cached-vector cosine among returned chunks. This gave a development balanced accuracy of 0.950 in all four control modes. Every mode accepted 20 of 23 held-out questions. Among the 19 accepted answerable questions, BM25 produced a phrase hit for 16, hybrid for 13, and each dense method for 12.

The gate rejected q21 despite retrieving its cosine-similarity passage, which scored 0.369. It accepted q29, the unsupported hardware benchmark question, in every mode. The same saved threshold accepted **9 of 10** [separate near-misses](week03_near_misses.json) in each mode. These questions change quantities, dates, entities or conditions while keeping vocabulary from the documents. They were evaluated separately from calibration and the frozen split. The gate measures similarity to retrieved text. Verifying that the passage supplies the requested fact remains a separate task.

## Layout and table experiments

The `columns` profile repaired the known first page of the Harbor Field Notebook. It kept the heading, joined each buoy with the date below it, and read the East pier before the West pier. The original mixed the buoy names on one line and the dates on the next. A gutter-crossing block triggers a fallback and records an extraction issue.

The `tables` profile added two DOCX row chunks with header/value pairs, original row text, and table and row numbers. On development question q31, the original dense run missed the Quartz shelf row. Baseline BM25 found the original phrase at rank 1, and hybrid also found it at rank 1 with a best returned cosine of 0.328. With table chunks, both branches ranked the Quartz row first and the best returned cosine reached 0.833. A live filtered CLI query returned logical page 1, table 1, row 2 and the 42-sample value.

The separate columns, tables, and combined profiles each reached 0.650 held-out hybrid Recall@3. The column fixture and q31 are useful targeted checks. Their measured improvements did not increase the frozen held-out aggregate. Both OCR questions returned their evidence at rank 1 in the control hybrid run.

The saved candidate logs record the top 20 entries from each retrieval branch and classify missed phrases using the active fusion depth. Of 27 held-out evidence items, 16 passed retrieval and the gate, five were absent from the candidate pool, five entered the pool but missed the fused top three, and one was retrieved then rejected. In q13, BM25 alone retrieved the AES round-count evidence at rank 2 and fusion moved it below the top three. In q24, recovering every required phrase remained difficult.

## Semantic chunking probe

The following results use the same development questions and NumPy exact ranking. Oracle coverage counts labelled evidence items found in any chunk before ranking. The semantic rows vary distance, minimum group size and fallback overlap together, so they describe configurations.

| Configuration | Development Recall@3 | Oracle span coverage | Chunks | Median tokens |
|---|---:|---:|---:|---:|
| Token 220 / 32 | 0.700 | 1.000 | 396 | 220 |
| Token 160 / 24 | 0.500 | 1.000 | 527 | 160 |
| Semantic cap 160, distance 0.30, min 24, overlap 12 | 0.500 | 0.727 | 1,616 | 31 |
| Semantic cap 160, distance 0.45, min 40, overlap 24 | 0.400 | 0.818 | 1,130 | 48 |
| Semantic cap 160, distance 0.60, min 60, overlap 32 | 0.400 | 0.909 | 851 | 69 |

The 220-token windows stayed the control because they offered the best development recall and complete oracle coverage. The semantic profiles produced shorter fragments and each lost some strict phrase coverage before retrieval.

## Provenance and cache measurements

- Windows x64, AMD Ryzen 7 7435HS, Python 3.12.10, PyTorch 2.11.0 CPU, four intra-op threads, and Qdrant client 1.20.1. Search and development selection were deterministic.
- MiniLM revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. English OCR at 200 DPI. The reports retain the per-file SHA-256 manifest and document settings.
- Frozen question file SHA-256 `c49e608f30d177d892e34febbad1ffb8b0e0e0526994b12ffa81f80a150959ce`. Corpus manifest fingerprint `ca4ecdebd9b10c706da5f8211d54cc1c0c5c928b3e1a3213487a5912f6d572f9`.
- Development ID fingerprint `2990ff4a99d904e6d431d751469b4dd6a112a3f7b8771d98240b5cebd18e941a`. Held-out ID fingerprint `c182e0f11f568b9f8b0eff54085987d1e2dd473f0ce167b943a76ae091f19ede`.
- The control reused the Week 2 matrix of 608,256 bytes. The first persistent Qdrant migration took 2.87 s. Reopening and validating that collection took 0.27 s. Reloading the control chunk and vector artifacts took 0.01 s in the warm run. Parsing remained a separate startup step and took about 4 s.
- The original measurement started on Week 2 commit `58bdc7f` with the Week 3 changes in the working tree. A warm rerun from Week 3 commit `85ac53c` reproduced the rankings and calibration. Commit `1c58009` reproduced the control metrics with the corrected distinction between the active fusion depth and the longer diagnostic log.
- `python -m pytest -q` passed all **54 tests**. Live checks returned the table row and abstained on an unrelated question using the saved calibration.

## Reproduce

Use the [Week 3 setup instructions](../../docs/RESEARCH_CLI.md#week-3-hybrid-retrieval) and configure English OCR as in Week 2. Run these commands from the repository root in PowerShell.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:OMP_NUM_THREADS = '4'
& $python -X utf8 evaluate_v3.py --data artifacts/week02/corpus --tune --experiments --semantic-grid --db artifacts/week03/qdrant --out artifacts/week03/results.json
& $python -X utf8 evaluate_v3.py --data artifacts/week02/corpus --tune --experiments --negative-probe data/eval/week03_near_misses.json --db artifacts/week03/qdrant --out artifacts/week03/warm.json
& $python -X utf8 app_v3.py --data artifacts/week02/corpus --mode hybrid --depth 10 --constant 10 --calibration artifacts/week03/calibration.json --question "What is the capital of Nepal?"
```

The generated JSON files include per-question rankings, evidence scores, calibrated settings, and failure stages. Generated corpus files, vectors and Qdrant storage stay under ignored artifact directories.
