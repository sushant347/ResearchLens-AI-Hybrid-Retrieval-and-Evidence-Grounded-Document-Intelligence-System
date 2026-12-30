# Week 2 evaluation

The shared corpus is the three original notes and three public NIST PDFs. The Week 1 and Week 2 parsers both produced 122 extractable pages. The shared run used 25 answerable and five unsupported questions. The expanded suite adds five synthetic fixture questions for a total of 30 answerable and five unsupported questions. It covers a two-column PDF with an inventory table, a DOCX with a table between paragraphs, an image-only PDF page and a mixed page with a short native heading.

The benchmark checks whether a retrieved chunk contains the labelled evidence phrase on the specified source page. Whitespace and case are normalized. Several items have explicitly annotated alternatives for patterns such as spaces in a PDF formula. A question can require multiple distinct phrases, and recall counts the fraction retrieved. Hit@k requires at least one phrase hit. MRR@k uses the first phrase hit’s original chunk rank. These phrase-based scores use stricter labels than the original Week 1 page-level report.

## Shared comparison

Measured on Windows x64 with an AMD Ryzen 7 7435HS, Python 3.12.10, PyTorch 2.11.0 CPU and four intra-op threads. All configurations used the same pinned MiniLM revision and the same exact ranking algorithm. The model budget was 254 content tokens plus two special tokens. Index time includes chunking and document encoding, after parsing and model loading. Query latency includes one question embedding and exact search, averaged over 30 queries after a warm-up.

| Strategy | Window / overlap | Hit@3 | Recall@3 | MRR@3 | Chunks | Over budget | Build | Query |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Week 1, pypdf | 180 / 30 words | 0.640 | 0.620 | 0.507 | 259 | 112 | 11.59 s | 15.42 ms |
| Week 2 word | 180 / 30 words | 0.640 | 0.620 | 0.513 | 261 | 113 | 11.54 s | 15.28 ms |
| Week 2 token | 80 / 12 tokens | 0.440 | 0.420 | 0.367 | 995 | 0 | 15.07 s | 15.05 ms |
| Week 2 token | 160 / 24 tokens | 0.520 | 0.520 | 0.460 | 522 | 0 | 15.63 s | 14.85 ms |
| Week 2 token | 220 / 32 tokens | 0.640 | 0.620 | 0.513 | 391 | 0 | 16.51 s | 14.72 ms |
| Week 2 semantic | 160-token cap, distance 0.45 | 0.320 | 0.320 | 0.300 | 1,125 | 0 | 58.81 s | 17.09 ms |

Of the token-safe strategies, 220/32 had the best recall and the fewest chunks, so it was used for the expanded suite. It matched the word strategies on recall and eliminated truncation exposure on this corpus. The smaller windows and the semantic splitter produced more fragments. The Week 2 parser took 2.98 s for the initial shared run and the Week 1 parser took 10.78 s in the same run. The final semantic row was timed in a separate run after trimming semantic chunk boundaries. These are single-run measurements.

## Expanded benchmark and abstention

With English OCR enabled at 200 DPI, the expanded index contained 127 pages and 396 chunks, with zero extraction issues and zero chunks over budget. The 220/32 run reached **0.667 Hit@3**, **0.650 Recall@3**, and **0.561 MRR@3** at **16.32 ms** per query. Both scanned-page questions, the native PDF inventory question and the two-part DOCX question had complete evidence at rank 1. The DOCX shelf-capacity question missed the top three.

At the default threshold of 0.30, the full expanded run rejected two of five unsupported questions and accepted all answerable questions. Recomputing the rejection rule from the saved top scores on the development split gave the following counts.

| Threshold | Development answerable rejected | Development unsupported rejected |
|---:|---:|---:|
| 0.20 | 0 / 10 | 0 / 2 |
| 0.30 | 0 / 10 | 1 / 2 |
| 0.35 | 1 / 10 | 2 / 2 |
| 0.40 | 2 / 10 | 2 / 2 |
| 0.50 | 2 / 10 | 2 / 2 |

The lowest tested threshold to reject both unsupported development questions was 0.35. Applied to the held-out questions, it accepted all 20 answerable questions and rejected two of three unsupported questions. The hardware benchmark question q29 still passed with a 0.473 top score. Assess answer support from the returned passages.

The expanded index built in 18.55 s and reloaded in 0.04 s and 0.01 s in two fresh CLI processes, excluding parsing and model startup. Filtered searches returned the violet seal on physical PDF page 2 and the logger instructions on logical DOCX page 1. In a separate edit test, changing a copied TXT note from temperature to humidity produced a new artifact fingerprint and new chunk ID. The original artifact’s query results matched those of its reload.

### Semantic boundary probe

A four-paragraph fixture switched from vector indexing to networking after its second paragraph. Adjacent cosine distances were 0.668, 0.971 and 0.613. With a 100-token cap and 12-token minimum, cutoffs of 0.25, 0.45 and 0.65 each returned three chunks, preserved the topic switch and also split the vector explanations. Both reference phrases appeared in the top three at each cutoff. This small probe shows how a within-topic wording change can exceed even the highest tested cutoff.

## Extraction review

| Input | Observed output |
|---|---|
| UTF-8 notes | Logical page 1. Paragraph boundaries and identifier spellings remained available. Cleaning tests also cover Devanagari and Unicode composition. |
| `layout-notebook.pdf`, physical page 1 | The visual source has separate East and West pier columns. Sorted text puts both buoy names on one line, then both dates on another, which breaks the original reading order. |
| `layout-notebook.pdf`, physical page 2 | The Aspen and Cedar readings remained next to their row labels. The extracted text flattened the visual table structure. |
| `station-handover.docx`, logical page 1 | The heading, first paragraph, shelf rows and final calibration paragraph appeared in XML body order. The Quartz row returned `42 samples`. |
| `intake-scan.pdf`, OCR disabled | Physical page 1 produced a logged no-text issue. Physical page 2 preserved the native heading only. |

## OCR check

The live test used the Tesseract engine bundled with PyMuPDF 1.26.7 and the English `tessdata_fast` 4.1.0 model. I transcribed both synthetic pages from the rendered fixture, then compared each transcription with the extracted string after collapsing whitespace. The reference contained 93 characters and 14 words on page 1 and 109 characters and 17 words on page 2.

| Render DPI | Page 1 CER / WER | Page 1 time | Page 2 CER / WER | Page 2 time |
|---:|---:|---:|---:|---:|
| 150 | 0 / 0 | 0.190 s | 0 / 0 | 0.214 s |
| 200 | 0 / 0 | 0.217 s | 0 / 0 | 0.241 s |
| 300 | 0 / 0 | 0.385 s | 0 / 0 | 0.380 s |

At each DPI, both transcripts matched the reference. The mixed-page extraction included its short native heading and the text in the raster panel. The fixture has clean English lettering at a large size, so the measurements describe only this controlled sample.

## Failure analysis

| Query | Evidence and observed ranking | Change to test |
|---|---|---|
| q07, digest truncation | In the 220-token run, the correct FIPS 180-4 passage on page 32 fell outside the top three. A contents page ranked first. | Identify navigation pages and test excluding them. |
| q14, final-round exception | The top-ranked chunk came from the correct page but ended before the omission detail. Page relevance alone would count this as a hit. | Retrieve a neighboring chunk from the same page and score the effect on phrase recall. |
| q27, block size comparison | The relevant AES passage was present. The returned SHA page chunk omitted the required 512-bit phrase. This scored 0.5 recall. | Retrieve each subquestion separately and merge the evidence. |
| q29, unsupported performance question | The top results used related AES wording but supplied no benchmark for the requested hardware and OpenSSL release. | Add in-domain unsupported examples to the threshold calibration set. |
| q31, DOCX shelf capacity | The correct row is present in the parsed page. The 220-token window combines the table with the unrelated logger paragraphs, and other documents ranked higher. | Try a row-level table chunk with its headers. |

## Reproduce

Use the [Week 2 setup and fixture commands](../../docs/RESEARCH_CLI.md#week-2-document-intelligence) first. Run from the project root in PowerShell with the OCR language data available for the expanded run.

```powershell
$env:OMP_NUM_THREADS = '4'
$python = '.\.venv\Scripts\python.exe'
& $python -X utf8 evaluate_v2.py --suite shared --include-week1 --cold --k 3 --output artifacts/week02/shared-k3.json
& $python -X utf8 evaluate_v2.py --suite shared --configuration semantic --cold --output artifacts/week02/shared-semantic-final.json
& $python -X utf8 evaluate_v2.py --data artifacts/week02/corpus --suite all --ocr --configuration token220 --output artifacts/week02/expanded-k3.json
```

The evaluator writes per-query top scores, source pages and excerpts to the selected JSON report. The report, generated index and copied corpus are ignored by Git.
