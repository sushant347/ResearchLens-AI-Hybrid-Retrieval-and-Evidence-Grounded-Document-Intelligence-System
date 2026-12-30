# Checking the research and release history

From the repository root, use the existing [Python environment](WEEK09_PRODUCT_GUIDE.md). A fresh clone omits three public benchmark PDFs in `data/raw`. They are needed for the research audit and full tests. The browser app works without them.

On first setup, run `& .venv/Scripts/python.exe data/eval/fetch_corpus.py` with network access. The [corpus script](../data/eval/fetch_corpus.py) verifies file hashes and leaves unexpected existing files untouched. See the [source list](RESEARCH_CLI.md#corpus) for details.

Once the PDFs are in place, run the combined audit offline. It reads committed results and local fixtures without downloading models or changing reports.

```powershell
$py = '.venv/Scripts/python.exe'
& $py -m scripts.check_research_history
```

## What the checks establish

| Weeks | Evidence | Failure examples |
|---|---|---|
| 1–3 | Shared question IDs and wording, page bounds for physical PDFs and logical text, empty near-miss labels | A label points past the final page |
| 4–5 | Evidence, answerability and frozen inventories. Week 5 development and recovery cases are checked against the exposed confirmatory split | A family, identifier or normalized question crosses splits |
| 6–8 | Three development manifests, 137 structural evidence phrases, 87 archive entries and reader decisions | A header is on the wrong page, a digest key repeats or a recorded abstention is actually an acceptance |
| 8–11 | Seven suite counts reconstructed from Week 8 rows and compared with four product reports | Two suites drift in opposite directions while the totals stay the same |
| 9–11 | Week 9 summaries, Week 10 restart pairs and 420 sequential timings from Weeks 10–11 | A cache flag is wrong, a sample is nonfinite or a percentile disagrees with the raw data |

There are 585 fixture rows in 12 suites. Repeated questions across weeks count in each suite. The separate 353-case comparison counts labelled retrieval, gated retrieval and related results on unsupported queries. The historical suite illustrates why a passing gate alone cannot establish complete evidence.

The checks verify consistency with committed records. They cannot establish independent authorship, human review or machine portability. Structural phrase checks use native text from the Week 6 and 7 fixtures. The Week 9 summaries lack individual timing samples. The [Week 11 checker](../scripts/check_week11_metrics.py) adds nested source, restart and backup checks, including when Python runs with optimizations enabled.

## Compare a fresh local run

Prepare the pinned model and English OCR using the [validation guide](WEEK11_PLAN.md). Run in the same terminal with offline model settings. The optional output argument creates parent directories and rejects an existing file. Without it, the original command still writes artifacts/week09/parity.json.

```powershell
$report = "artifacts/cross-week/parity-$(Get-Date -Format yyyyMMdd-HHmmss).json"
& $py -X utf8 -m product.parity --output $report
if ($LASTEXITCODE) { throw 'Parity run failed' }
& $py -m scripts.check_research_history --compare $report
```

If a check fails, inspect the identified fixture, suite or run before replacing any evidence. Compare exact source bytes and checkout line endings against the frozen manifests. Keep the original files for investigation.
