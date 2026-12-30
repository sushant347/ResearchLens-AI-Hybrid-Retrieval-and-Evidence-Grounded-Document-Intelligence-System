# Week 9 verification

**Local single-user passage search passed the tested workflow.** These are engineering checks on known documents. No independent user study or private evaluation took place.

## Retrieval comparison

The adapter uses the same BM25 implementation, default top three and maximum returned cosine cutoff of 0.375. The replay compared complete chunk records in order, including text, IDs and offsets, plus exact cosine scores and gate decisions against the stable CLI pipeline on a shared prepared corpus. CLI answer verification was disabled because it does not control the stable excerpt gate. No research reader ran. The [raw results](week09/parity.json) contain per-suite timings and counts in the order total, retrieved, retained and unsupported returned.

| Set | Rows | Complete evidence in top 3 | Complete after gate | Unsupported returning passages |
|---|---:|---:|---:|---:|
| Week 4 test | 30 | 18/18 | 11/18 | 7/12 |
| Paraphrase | 16 | 9/10 | 5/10 | 5/6 |
| Confirmation | 24 | 12/12 | 12/12 | 10/12 |
| Historical | 23 | 15/20 | 14/20 | 1/3 |
| Week 5 | 120 | 60/60 | 60/60 | 60/60 |
| Week 6 | 80 | 40/40 | 40/40 | 34/40 |
| Week 7 | 60 | 30/30 | 24/30 | 21/30 |
| Total | 353 | 184/190 | 166/190 | 138/163 |

All 353 comparisons matched. The 96.8% raw and 87.4% gated evidence figures measure labelled source, page and phrase retrieval on exposed cases. Related results appeared for 84.7% of unsupported requests. Treat the scores as ranking signals only.

## Observed performance

Windows, AMD Ryzen 7 7435HS, 16 logical processors, approximately 15.8 GiB installed RAM, four OpenMP threads and CPU MiniLM. The standalone comparison initialized its encoder in 16.26 s. The local browser run used lumen.txt, northwind.docx and echo.pdf. Time from selecting the files through the ready indicator was 14.74 s including 13.70 s of indexing and first model load. Restart reused the validated index, taking 9.99 s for model and collection preparation. These are separate runs. A Windows sample of the server process showed a 457 MiB working set and 457 MiB peak, excluding browser and parser children.

| Local HTTP measurement | Median | p95 |
|---|---:|---:|
| [First session](week09/local-False.json) | 21.33 ms | 37.09 ms |
| [After offline restart](week09/local-True.json) | 19.65 ms | 34.76 ms |

Each measurement used one warm-up then 30 sequential requests rotating three questions with a local HTTP client, including JSON decoding. No indexing or browser rendering was timed in these rows. Larger collections and simultaneous clients were not benchmarked.

## Checks and boundaries

- Starting suite passed 214 tests. Final suite passed 230 in 34.44 seconds. Dependency check passed. The Week 8 archive and frozen source checks remain active.
- Clean npm install, TypeScript check and Vite production build passed. Chrome exercised the real service at desktop size and 390 px width. It verified text copying, PDF raster decoding, DOCX context, save/reload, JSON download, a related-only query, no result, duplicate handling and stale removal. The expected duplicate returned HTTP 409.
- Tests exercised bad filenames, executable signatures, malformed archives, expansion and page budgets, timeout reporting, collection isolation, origin/host checks, deletion, source edits, partial extraction, persisted restart, damaged vectors and invalid requests. A long Windows path initially prevented index cleanup. Extended tree paths fixed the failure and the recovery test passed.
- The app checks links in storage paths and uses generated IDs. Local processes with disk access remain trusted. Parser subprocesses have time limits and size checks but no OS sandbox or hard RAM quota. No public-hosting or independent security assessment was performed.
- The existing Python environment and prepared model cache were reused. The Python installation instructions were not tested on a blank machine. No new scanned-document accuracy claim is made.

## Reproduce

Use the [setup guide](WEEK09_PRODUCT_GUIDE.md). The exposed comparison additionally needs the original Week 2 corpus, OCR data and historical evaluation files from earlier weeks. In PowerShell from the repository root run

```powershell
$env:HF_HOME = "$PWD/.cache/huggingface"
$env:HF_HUB_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$env:WEEK05_REAL = '1'
$env:TESSDATA_PREFIX = "$PWD/.cache/week02/ocr-data"
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m pip check
.venv/Scripts/python.exe -X utf8 -m product.parity
./scripts/start_product.ps1 -Build -Port 8766 -DataRoot "artifacts/week09/browser-$([guid]::NewGuid())"
```

In another terminal run `npm --prefix product/frontend test` with Chrome installed. Use an empty test root each time. To record the slower walkthrough, prepare Playwright FFmpeg with browser garbage collection disabled and set RECORD_DEMO to 1 before the test. The recorded path stops before the extra duplicate and stale-removal checks. Screenshots and recording are written under artifacts/week09/demo.
