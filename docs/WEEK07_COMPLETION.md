# Week 7 completion and release decision

**Extractive promotion is NO-GO. Independent validation is blocked. Live generation is blocked.** Use the [stable demo](STABLE_DEMO_GUIDE.md). The Week 7 research profile remains opt-in.

[Results and timings](WEEK07_RESULTS.md) · [Failure inventory](WEEK07_BASELINE.md) · [Review handoff](WEEK07_HANDOFF.md) · [Archived predictions](week07_runs.zip)

## What shipped

- Started from Week 6 commit 29050c7. Verified all 19 archived checksums and replayed the real CPU baseline in a separate output directory.
- Added [grouped-header handling](../rag/v7/hierarchy.py) over the existing index. Supported inputs retain column and row paths, parent offsets, cleaned page coordinates and source hashes. DOCX merge positions are checked against the document. Logical TXT and DOCX use page 1.
- Added [scoped evidence bundles](../rag/v7/bundle.py) for explicit definitions, local aliases, inherited headings, conditions and up to two slots. Parent lookup is limited to 480 characters. Cross-version differences, unresolved exclusions and ambiguous subjects can trigger abstention. The CLI verified that access was permitted only when the hood was closed and separately cited cedar as the material.
- Registered 60 development cases. Commit 91a609f froze the [profile](../configs/week07_frozen.json) selected on implementation d1b5fd2. The full candidate answered 30/30 supported cases and rejected 30/30 unsupported cases. Historical and paraphrase oracle scores remained 3/20 and 7/10.
- Integrated the Week 6 follow-up scoring checks. Week 6 passed 170 tests. Week 7 passed 181 tests in 25.35 seconds after integration, including real model checks. Dependency checks passed. The archive contains 36 run files with verified checksums.

## Limits and remaining work

The new grouped-header path supports explicit two-level TXT and verified DOCX groups. Complex PDF grids use the existing native alignment only. Uncertain OCR, footnotes and continuations can cause conservative abstention. Arbitrary multi-page reconstruction and implicit chains remain unresolved. A new scope rejection reduced Week 6 fixture coverage to 39/40. Stable cosine search can return related excerpts even when the question asks for a missing fact.

The project owner confirmed no assignments. Zero of 303 exposed rows have reviewer sign-off. Assign a separate test custodian and answer reviewer, record deadlines and retain independent protected labels. Follow the [handoff](WEEK07_HANDOFF.md) before assessing release eligibility. The project awaits external evaluation. Local checks found no Ollama executable on PATH or listener on port 11434. Live responses and claim review remain unmeasured.

## Reproduction

Use the [demo setup](STABLE_DEMO_GUIDE.md) and Week 5 cached QA model. Use fresh output directories on every run. The locked dependency set is requirements-week04-lock.txt. From the project root in PowerShell run

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:WEEK05_REAL = '1'
& $python -m pytest -q
& $python -m pip check
& $python -X utf8 evaluate_v6.py regression --output artifacts/week07/replay/baseline
& $python -X utf8 evaluate_v6.py dev --output artifacts/week07/replay/baseline-dev
& $python -X utf8 evaluate_v7.py dev --output artifacts/week07/replay/dev
& $python -X utf8 evaluate_v7.py regression --output artifacts/week07/replay/regression
& $python -X utf8 benchmark_v7.py
& $python -X utf8 app_v7.py --data data/week07_dev --question "What is access for Wren-31 and what is material for Bench-6?" --trace
```
