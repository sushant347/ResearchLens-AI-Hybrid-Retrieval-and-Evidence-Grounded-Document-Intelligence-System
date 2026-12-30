# Checking the research and release history

From the repository root, use the existing [Python environment](WEEK09_PRODUCT_GUIDE.md). The first two commands read committed evidence offline. They do not download models or change reports.

```powershell
$py = '.venv/Scripts/python.exe'
& $py -m scripts.check_release_history
& $py -m scripts.check_week11_metrics
```

## What the checks establish

| Weeks | Evidence | Failure examples |
|---|---|---|
| 1–3 | Shared question IDs and wording, source names, positive page numbers and empty near-miss labels | A duplicate replaces another row, or a referenced source disappears |
| 4–5 | Evidence and answerability agree. The frozen Week 5 development and confirmatory source lists match disk | A positive case has no evidence or a listed file changes |
| 6–8 | Three development manifests and 87 entries in four research archives | A member is missing, repeated or has a different digest |
| 8–11 | Seven suite counts reconstructed from Week 8 rows and compared with four product reports | Two suites drift in opposite directions while the totals stay the same |
| 9–11 | Week 9 summaries, Week 10 restart pairs and 420 sequential timings from Weeks 10–11 | A cache flag is wrong, a sample is nonfinite or a percentile disagrees with the raw data |

There are 585 fixture rows in 12 suites. Repeated questions across weeks count in each suite. The separate 353-case comparison counts labelled retrieval, gated retrieval and related results on unsupported queries. The historical suite illustrates why a passing gate alone cannot establish complete evidence.

The checks verify consistency with committed records. They cannot establish independent authorship, human review, actual page contents or machine portability. The Week 9 summaries lack individual timing samples. The [Week 11 checker](../scripts/check_week11_metrics.py) adds nested source, restart and backup checks. Run it with normal Python settings because it uses assertions.

## Compare a fresh local run

Prepare the pinned model and English OCR using the [validation guide](WEEK11_PLAN.md). Run in the same terminal with offline model settings. The optional output argument creates parent directories and rejects an existing file. Without it, the original command still writes artifacts/week09/parity.json.

```powershell
$report = "artifacts/cross-week/parity-$(Get-Date -Format yyyyMMdd-HHmmss).json"
& $py -X utf8 -m product.parity --output $report
if ($LASTEXITCODE) { throw 'Parity run failed' }
& $py -m scripts.check_release_history --compare $report
```

If a check fails, inspect the identified fixture, suite or run before replacing any evidence. Compare exact source bytes and checkout line endings against the frozen manifests. Keep the original files for investigation.
