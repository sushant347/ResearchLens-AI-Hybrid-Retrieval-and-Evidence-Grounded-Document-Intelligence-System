# Week 10 measurements

The baseline at 455cabb passed 230 tests. The final code at 64ca1d2 passed 233 in 39.34 seconds, including the original research archive checks. Both dependency checks and both 353-case comparisons passed. [Final parity output](week10/parity.json) records 184/190 complete top-three retrievals, 166/190 retained after gating and 138/163 unsupported questions with related results. Score, order and locator equivalence were checked against the stable CLI. These exposed cases give no independent answer accuracy estimate.

## Capacity

[Initial records](week10/initial.json) and [restart records](week10/restart.json) include file sizes, hashes, query lengths, raw timings and six-request bursts. Times below are milliseconds for 30 sequential local HTTP searches per collection after one warm-up, including JSON decoding. The three queries were 25, 23 and 34 characters long. One shared CPU encoder loaded on the first collection. Measurements used the Windows Ryzen 7 7435HS laptop with about 15.8 GiB RAM and four OpenMP threads.

| Corpus | TXT / DOCX / PDF | Pages / chunks | Index s | Warm median / p95 / max | Restart median / p95 / max | Preview ms | Parent MiB |
|---|---|---|---:|---|---|---:|---:|
| Small | 1 / 1 / 1 | 3 / 3 | 14.42 | 19.7 / 23.9 / 43.3 | 25.0 / 36.7 / 42.2 | 482 | 480 |
| Medium | 4 / 3 / 3 | 10 / 10 | 8.34 | 20.2 / 22.3 / 36.0 | 19.4 / 28.4 / 40.4 | 415 | 513 |
| Larger | 14 / 11 / 5 | 30 / 30 | 26.48 | 23.3 / 28.0 / 47.6 | 20.2 / 31.9 / 42.4 | 494 | 560 |
| Mixed | 1 / 1 / 2 | 5 / 5 | 3.87 | 21.1 / 29.3 / 41.4 | 20.9 / 22.6 / 29.0 | 411 | 579 |

Only the mixed corpus included OCR, on two pages. All four indexed as ready. The largest set contained only 416,238 original bytes and occupied 512,143 bytes on disk. These short documents exercise the file-count limit. Long textbooks, peak memory and OCR accuracy remain unmeasured. Working sets are cumulative snapshots of the server and measurement client in one process, excluding parser children and browser. Preview timings include an isolated PNG render and transfer of the Echo PDF page.

The initial workspace was empty. A separate process restored all four from cache in 11.39 seconds after imports. A concurrent small-collection query during larger indexing took 22.8 ms. Searching the indexing collection returned index_not_ready. Bursts used three client threads and peaked near 90 ms. This is a single-user load check. Model preparation and document extraction dominated startup. The first measurement missed the working set, so the archived run repeats both phases with the corrected Windows counter.

## Setup and browser evidence

A new Python 3.12 virtual environment installed the original lock, with pip's package cache available. A fresh Hugging Face directory downloaded the pinned encoder and produced one 384-dimensional vector. A clean npm install, TypeScript compilation and Vite build passed. The isolated environment served a new data root offline, completed the browser run, restarted with cached vectors and returned lumen.txt first. The Windows account, Python and Node runtimes, Chrome and OCR data were existing resources. No blank-machine or disconnected-network test was performed.

Chrome covered desktop and [390 px mobile](week10/mobile.png), a 720 px narrow viewport, Enter and Escape, filtering, copy, saved JSON, duplicate detection, stale removal, related results and [cancelled reindex recovery](week10/recovery.png). Initial upload through ready took 13.72 seconds. No off-origin HTTP requests appeared in the page monitor. No formal accessibility audit, assistive technology test or physical user pilot was performed.

## Repeat

Use [the local guide](LOCAL_BETA_GUIDE.md) and [the regression environment](WEEK09_RESULTS.md). The benchmark creates a new directory and uses shipped Week 2, 5, 6 and 8 fixtures. Run the following from the repository root with the prepared model and OCR environment.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:WEEK05_REAL = '1'
& $python -m pytest -q
& $python -m pip check
& $python -X utf8 -m product.parity
& $python -X utf8 -m product.capacity artifacts/week10/new-run
& $python -X utf8 -m product.capacity artifacts/week10/new-run --restart
./scripts/start_product.ps1 -Build -Port 8766 -DataRoot artifacts/week10/new-browser
```

In another terminal run `npm --prefix product/frontend test` with Chrome installed. Use an empty browser data directory. The updated test saves screenshots under artifacts/week10/screenshots.
