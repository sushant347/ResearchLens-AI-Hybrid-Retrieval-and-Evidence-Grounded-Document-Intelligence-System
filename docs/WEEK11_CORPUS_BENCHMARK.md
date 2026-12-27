# Long-document results on one Windows laptop

The largest collection reached 1,895 passages. Indexing took about 2 minutes 26 seconds. Once searchable, its first 30 timed queries had a p95 of 41 ms. The main cost was embedding documents. These observations apply to one local CPU, five repeated queries and a prepared model cache.

## Collections

| Files | Source bytes | Pages | Words | OCR pages | Chunks | Vector bytes | Collection bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 1619123 | 84 | 84006 | 0 | 740 | 1136640 | 4158647 |
| 15 | 2144963 | 94 | 151943 | 0 | 1439 | 2210304 | 6965636 |
| 30 | 2574293 | 110 | 202852 | 2 | 1895 | 2910720 | 8980224 |

The nested samples use [RFC Editor](https://www.rfc-editor.org/rfc/) publications. Start with RFC 9111 and 9112 PDFs plus three UTF-8 standards, then add ten more texts. The final collection has 27 texts, two standards PDFs and the repository's two-page scan. Respect each publication's notices. No RFC content or backup is committed. Manifests below list names, hashes, bytes, page counts and warnings. Each TXT contributes one logical page. Words use whitespace splitting. No source was rejected or partial in these collections. Disk totals include originals and parsed caches before bookmarking. Vector bytes are the in-memory matrix size.

## Timing in seconds

| Files | Model | Parse incl. OCR | Encode | Other index work | Total index | Chunks/s | Ready | Restart ready | Backup | Restore | Archive bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 13.88 | 7.84 | 43.31 | 1.60 | 52.75 | 14.03 | 67.25 | 17.33 | 0.02 | 50.47 | 1623394 |
| 15 | 12.93 | 16.85 | 82.90 | 3.68 | 103.43 | 13.91 | 117.04 | 13.07 | 0.04 | 103.78 | 2154064 |
| 30 | 12.76 | 30.36 | 111.19 | 3.99 | 145.55 | 13.02 | 159.12 | 14.03 | 0.05 | 142.65 | 2590638 |

Ready starts just before model construction, excluding interpreter imports and first-time installation. It includes workspace setup and initial file loading. Other index work is a residual covering chunking, storage, validation and publication. The [separate OCR probe](week11/limits.json) took 1.53 s including subprocess startup for both pages. All restores rebuilt locally with an already loaded encoder and preserved the saved bookmark. Restart used a fresh Python process and reused validated vectors.

## Local HTTP timing in milliseconds

| Files | Initial p50 / p95 / max | Restart p50 / p95 / max | Initial PDF preview | Parent / largest observed child MiB | Raw records |
|---:|---|---|---:|---|---|
| 5 | 22.97 / 41.85 / 44.06 | 22.98 / 44.15 / 44.82 | 586.05 | 593.62 / 4.21 | [Initial](week11/5-initial.json) · [Restart](week11/5-restart.json) |
| 15 | 24.86 / 46.16 / 51.20 | 22.82 / 40.35 / 42.08 | 609.91 | 602.46 / 62.51 | [Initial](week11/15-initial.json) · [Restart](week11/15-restart.json) |
| 30 | 24.48 / 41.26 / 46.27 | 23.07 / 38.02 / 45.46 | 494.00 | 617.88 / 113.50 | [Initial](week11/30-initial.json) · [Restart](week11/30-restart.json) |

Each process sent five warm-ups, then six rotations of the same five queries including file and format filters. Wall time includes loopback HTTP and JSON decoding. All 180 timed searches completed without an error status. Preview measures one PNG response per run. A search during each initial build returned index_not_ready. [Week 10](WEEK10_RESULTS.md) recorded p95 of 23.9 ms for three chunks and 28.0 ms for 30 short files. Query sets and warm-up differed.

The Ryzen 7 7435HS laptop had about 15.8 GiB RAM, four OpenMP threads, pinned CPU MiniLM and 220-token windows with 32-token overlap. Other development checks overlapped parts of these runs. RSS samples every 150 ms can miss brief peaks. The initial five-file run sampled direct children only and may show just the Windows launcher. Later runs included descendants. Columns show separate maxima before backup. Browser and whole-system memory were not measured. These are single runs, with no concurrency or hardware generalization.

## Repeat

The updated runner checks the selected files before loading MiniLM and indexes the same bytes it checked. To check all 30 inputs without starting the model, run `& $py -m scripts.benchmark_inputs` after downloading the RFCs. A failure identifies a missing or changed input. The published timings above include the original file reads. New runs exclude the input check and file reads from time to ready. Use a fresh directory for each comparison and keep its initial and restart records together.

Use the environment from [the validation plan](WEEK11_PLAN.md). The source downloader verifies the size and SHA-256 of each of the 29 RFC files against the published 30-file trial. Rerun it to fetch missing files after interruption. For a network-free check, run `& $py -m scripts.week11_sources --offline`. A mismatch leaves the cached file intact. Investigate it and move it aside before retrying. The scan comes from the repository. The extra monitoring dependency stays outside the project environment.

```powershell
& $py -m pip install --target artifacts/week11/tools psutil==7.2.2
& $py -m scripts.week11_sources
if ($LASTEXITCODE) { throw 'Source verification failed' }
$env:PYTHONPATH = "$PWD/artifacts/week11/tools"
foreach ($n in 5,15,30) {
    & $py -X utf8 -m scripts.benchmark_longform artifacts/week11/new-trial $n
    if ($LASTEXITCODE) { throw 'Initial trial failed' }
    & $py -X utf8 -m scripts.benchmark_longform artifacts/week11/new-trial $n --restart
    if ($LASTEXITCODE) { throw 'Restart failed' }
}
& $py -X utf8 -m scripts.week11_recovery artifacts/week11/new-trial
& $py -X utf8 -m scripts.week11_limits
& $py -X utf8 -m scripts.check_week11_metrics
```

The final check recomputes published percentiles from the committed samples. [Limit and recovery findings](WEEK11_ISSUES_AND_FIXES.md) · [Supported limits](WEEK09_PRODUCT_GUIDE.md#storage-and-limits)
