# ResearchLens AI · Completed work

This record covers Weeks 1–3. Follow the later experiments through [Week 4 stabilization](WEEK04_STABILIZATION_REPORT.md), [Week 5 recovery](WEEK05_COMPLETION.md) and [Week 6 structural validation](WEEK06_COMPLETION.md).

ResearchLens AI is a local document search and question-answering project. Across three weeks it progressed from exact dense retrieval with page citations to structured document ingestion, then to a comparison of lexical, dense, and hybrid search. The current branch is `week-03-hybrid-retrieval`. The final verification passed **54 tests**.

## Week 1 · Cited document search

- Built an interactive CLI and a one-question mode for UTF-8 text and text-based PDFs. The parser keeps the source filename and physical PDF page.
- Implemented overlapping word chunks, CPU MiniLM embeddings, and exact NumPy cosine ranking. The baseline uses 180-word windows with 30 words of overlap.
- Added cited evidence excerpts, a similarity threshold for abstention, and optional local Ollama synthesis. The extractive path was verified live. Ollama response handling and fallback were tested with mocks.
- Created a 30-question benchmark over three synthetic notes and three public technical PDFs. Compared five configurations, calibrated a threshold on development questions, and reviewed returned excerpts against the reference answers.

The original page-level baseline achieved **0.824 Hit@3**, **0.765 Recall@3**, and **0.627 MRR@3** on 20 held-out questions. The 0.40 threshold rejected two of three unsupported questions and one answerable question. **17 tests** passed. [Week 1 results and failure analysis](../data/eval/RESULTS.md)

## Week 2 · Document parsing and persistent indexing

- Added PyMuPDF PDF extraction and DOCX paragraphs and tables in document order. PDF citations use physical pages. TXT and DOCX citations use logical page 1.
- Added source hashes, extraction method, and character offsets in cleaned text. OCR falls back on PDF pages with little selectable text and logs extraction issues. Live tests recovered both the image-only and mixed-page fixtures using PyMuPDF’s bundled Tesseract engine.
- Implemented word, tokenizer-aware, and semantic chunking. Token windows use the model’s actual content budget. Semantic chunking groups adjacent sentences by embedding distance and applies a token cap.
- Built a persistent, checksummed JSON and NumPy index with source, file-type, and page filters before ranking. A document edit produced a new index fingerprint and chunk ID. A reload returned equivalent search results.
- Preserved the original corpus and added synthetic native PDF, scanned PDF, and DOCX fixtures for the expanded 35-question benchmark.

On the shared source/page/phrase comparison, Week 1 and Week 2’s **220-token windows with 32-token overlap** both achieved **0.620 Recall@3**. The 220-token configuration had zero oversized chunks, compared with 112 in the Week 1 word baseline. The expanded benchmark measured **0.667 Hit@3**, **0.650 Recall@3**, and **0.561 MRR@3**. **31 cumulative tests** passed. [Week 2 results, OCR measurements, and failure analysis](../data/eval/RESULTS_WEEK02.md)

## Week 3 · BM25, Qdrant, and hybrid retrieval

- Implemented BM25 with an inverted index that preserves technical identifiers, numeric terms, and Unicode text. Sparse, dense, and hybrid modes share metadata filters.
- Imported cached Week 2 embeddings into embedded Qdrant with stable IDs. Added validation and recovery for incomplete collections. Exact Qdrant and NumPy search matched within tolerance across 38 queries, including filtered searches.
- Implemented reciprocal rank fusion and selected candidate depth 10 and an RRF constant of 10 using development questions. Added a separately calibrated cosine gate for each retrieval mode and diagnostics that distinguish candidate misses, fusion misses, and gate rejections.
- Added opt-in repairs for a verified two-column PDF and header-labelled DOCX rows. The PDF repair restored reading order. The Quartz shelf question returned the DOCX table row at rank 1, with its logical page, table number, row number, and 42-sample capacity.
- Evaluated the frozen Week 2 split, compared layout and table variants, ran a semantic-chunking study on development questions, and measured a separate set of unsupported near-misses.

| Mode | Hit@3 | Recall@3 | MRR@3 |
|---|---:|---:|---:|
| NumPy exact | 0.650 | 0.625 | 0.550 |
| Qdrant exact | 0.650 | 0.625 | 0.550 |
| BM25 | 0.850 | 0.800 | 0.683 |
| Hybrid RRF | 0.700 | 0.650 | 0.617 |

The 23 held-out questions included 20 answerable and three unsupported questions. BM25 led on this corpus. The calibrated gate accepted one of the three unsupported questions and **nine of ten** separate near-misses in every mode. The layout fixes improved the targeted examples while the aggregate hybrid recall stayed at 0.650. [Week 3 benchmark, cache measurements, and failure analysis](../data/eval/RESULTS_WEEK03.md)

## Where to find the work

| Week | CLI | Evaluator | Implementation | Reproducible dependencies |
|---|---|---|---|---|
| 1 | [app.py](../app.py) | [evaluate.py](../evaluate.py) | [rag/](../rag/) | [Week 1 lockfile](../requirements-lock.txt) |
| 2 | [app_v2.py](../app_v2.py) | [evaluate_v2.py](../evaluate_v2.py) | [rag/v2/](../rag/v2/) | [Week 2 lockfile](../requirements-week02-lock.txt) |
| 3 | [app_v3.py](../app_v3.py) | [evaluate_v3.py](../evaluate_v3.py) | [rag/v3/](../rag/v3/) | [Week 3 lockfile](../requirements-week03-lock.txt) |

The runnable benchmarks are [Week 1’s question file](../data/eval/questions.json), [the frozen Week 2 file](../data/eval/week02.json) reused in Week 3, and [the additional unsupported Week 3 examples](../data/eval/week03_near_misses.json). The setup guide describes dependency installation, model caching, corpus preparation, and English OCR configuration. [Project setup and commands](../README.md)

With the virtual environment and corpus prepared, run the following from the project root in PowerShell.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
& $python -X utf8 app.py --question "What is cosine similarity?"
& $python -X utf8 app_v2.py --data artifacts/week02/corpus --kind docx --question "What backup battery does the Rainbird logger use?"
& $python -X utf8 app_v3.py --data artifacts/week02/corpus --mode sparse --profile tables --kind docx --question "How many samples can the Quartz shelf hold?"
& $python -m pytest -q
```

## Git handoff

The development history is preserved on `main` (Week 1, `ce21c2c`), `week-02-document-intelligence` (Week 2, `58bdc7f`), and `week-03-hybrid-retrieval` (Week 3, `30b8e27`). The separate `researchlens-retrospective` branch (`dcf22db`) has the same final files as the Week 3 development branch. Its 20 commit messages identify the dates as retrospective.

| Milestone | Retrospective dates | Commits |
|---|---|---:|
| Week 1 | October 19–24, 2026 | 6 |
| Week 2 | October 26–November 1, 2026 | 7 |
| Week 3 | November 2–8, 2026 | 7 |

[Week 1 branch](https://github.com/sushant347/ResearchLens-AI-Hybrid-Retrieval-and-Evidence-Grounded-Document-Intelligence-System/tree/week-01-baseline) · [Week 2 branch](https://github.com/sushant347/ResearchLens-AI-Hybrid-Retrieval-and-Evidence-Grounded-Document-Intelligence-System/tree/week-02-document-intelligence) · [Week 3 branch](https://github.com/sushant347/ResearchLens-AI-Hybrid-Retrieval-and-Evidence-Grounded-Document-Intelligence-System/tree/week-03-hybrid-retrieval)

Generated indexes, databases, and benchmark output remain local under the ignored `artifacts/` directory.
