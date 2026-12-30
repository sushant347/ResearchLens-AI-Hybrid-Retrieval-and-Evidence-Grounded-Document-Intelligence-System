# Validation scope and reproducibility

Start from v0.2.0-local-beta (c8fb392). Keep the frozen retrieval profile, existing capacity limits and research data. Compare the seven exposed suites and run the real browser flow before and after any demonstrated fix. Keep the patched branch separate from the original release.

| Work | Evidence required |
|---|---|
| Local stability | Preserve 233 tests, add a regression for a reproduced issue, check dependencies, type checking, build and Chrome |
| Search | 353 matching comparison records, including ordering, scores and citation locations |
| Capacity | Nested collections of 5, 15 and 30 files aiming for 200, 500 and 1,000 passages. Log startup, parsing, indexing, search, preview, resources and restore. Aim for warm p95 under one second at 5 and 15 files |
| Portability | Separate Windows computer with owner consent, fresh install, offline restart, actual transferred backup and verified saved evidence |
| Usability | [Eight tasks](WEEK11_PILOT_PROTOCOL.md) with 3–5 independent participants. Report each denominator and critical failures |
| Release | Restrict claims to the evidence collected. Keep QA disabled and independent evaluation separate |

## Run the developer checks

Use the [existing setup](WEEK09_PRODUCT_GUIDE.md), pinned model, English OCR and PowerShell. Choose unused storage and screenshot directories each time. Stop the local server before offline restore tests.

```powershell
$env:WEEK05_REAL = '1'
$env:HF_HOME = "$PWD/.cache/huggingface"
$env:TESSDATA_PREFIX = "$PWD/.cache/week02/ocr-data"
$env:HF_HUB_OFFLINE = '1'
$env:OMP_NUM_THREADS = '4'
$py = '.venv/Scripts/python.exe'
& $py -X utf8 -m pytest -q --tb=short
& $py -m pip check
& $py -X utf8 -m product.parity
./scripts/start_product.ps1 -Build -Port 8766 -DataRoot artifacts/week11/new-browser
```

The parity runner writes artifacts/week09/parity.json. Preserve that file before rerunning. In another terminal with Chrome installed, run the browser test.

```powershell
$env:RESEARCHLENS_SCREENSHOTS = '../../artifacts/week11/new-shots'
npm --prefix product/frontend test
```

For the separate machine follow the [external checklist](WEEK11_EXTERNAL_SETUP.md). Reserve participant outcomes for real sessions.
