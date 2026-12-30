# ResearchLens AI · Weeks 1–11

The current browser workspace uses BM25 and the Week 3 cosine gate at 0.375. [Windows startup](docs/LOCAL_BETA_GUIDE.md) · [Stable CLI guide](docs/STABLE_DEMO_GUIDE.md) · [Current completion report](docs/WEEK11_COMPLETION.md)

ResearchLens searches local documents for passages relevant to a question and shows their citations. Week 1 established the search and evaluation baseline. Week 2 added richer document parsing, tokenizer-aware chunking, and a persistent index.

## Week 1 · Local retrieval and cited answers

The original CLI reads UTF-8 text and text-based PDFs. It splits each page into overlapping word windows, embeds the windows and the question with the same MiniLM model, and uses NumPy to rank the chunks by exact cosine similarity. The default window is 180 words with 30 words of overlap.

The CLI displays excerpts with a source, page, similarity score, and chunk ID. It abstains when every result scores below the evidence threshold. Optional Ollama support can synthesize a cited answer. Tests used mocked Ollama responses, and the live verification exercised the extractive mode.

- [app.py](app.py) runs the original CLI.
- [rag/](rag/) contains the original ingestion, chunking, embedding, retrieval, and answer modules.
- [evaluate.py](evaluate.py) measures page-level retrieval against [30 labelled questions](data/eval/questions.json).

**Verified progress.** All 17 Week 1 tests passed. On 20 held-out questions, the baseline achieved **0.824 Hit@3**, **0.765 Recall@3**, and **0.627 MRR@3**. At the development-selected threshold of 0.40, it rejected two of three unsupported questions and one of 17 answerable questions. [Full Week 1 evaluation](data/eval/RESULTS.md)

## Week 2 · Parsing, chunking, and persistent search

- **Document parsing.** PyMuPDF extracts PDF text, and python-docx reads paragraphs and tables in body order. PDF citations keep physical page numbers. DOCX and TXT use logical page 1. Source hashes identify document versions, and chunk offsets refer to the cleaned page text. [Parser implementation](rag/v2/documents.py)
- **OCR.** With OCR enabled, a PDF page with fewer than 40 characters of native text is rendered for recognition. The longer cleaned result is kept, and extraction failures are reported with the source and page. Live tests used PyMuPDF’s bundled Tesseract engine on image-only and mixed pages. [OCR measurements](data/eval/RESULTS_WEEK02.md#ocr-check)
- **Chunking.** The word strategy preserves the baseline comparison. The token strategy uses MiniLM’s actual token budget and preserves source offsets. The semantic strategy groups sentences using the distance between adjacent embeddings, then applies a token cap. [Chunking implementation](rag/v2/chunks.py)
- **Persistence and filters.** Week 2 stores chunk metadata in JSON and vectors in a NumPy file. Checksums validate both. An artifact fingerprint includes document hashes, extracted text, model revision, and pipeline settings. A matching artifact reuses embeddings. Changes to the source or relevant settings trigger a new build. Source, file type, and page filters apply before ranking. [Index implementation](rag/v2/store.py) · [Week 2 CLI](app_v2.py)

**Verified progress.** All 31 tests across both weeks passed. Live checks recovered both scanned-page answers, returned a filtered DOCX citation, and confirmed that editing a copied TXT file produced a new index fingerprint. The expanded 35-question benchmark reached **0.667 Hit@3**, **0.650 Recall@3**, and **0.561 MRR@3** with 200 DPI English OCR. [Full Week 2 evaluation](data/eval/RESULTS_WEEK02.md)

## What the comparison showed

Week 1’s original benchmark awards credit when retrieval finds a labelled page. The Week 2 shared comparison reruns both pipelines and requires a labelled phrase in the retrieved chunk on that page. On this shared comparison, Week 1 and Week 2’s **220-token window with 32-token overlap** both achieved **0.620 Recall@3**. Week 1 had 112 chunks over MiniLM’s token budget. The 220-token configuration had zero. The tested semantic configuration scored **0.320 Recall@3**.

The review also surfaced concrete limits. Text extraction interleaved two columns in a fixture PDF. The DOCX shelf-capacity row survived parsing but missed the top three results. On the expanded held-out set, a threshold of 0.35 rejected two of three unsupported questions. The remaining question shared vocabulary with the indexed material.

## Run either version

With the project virtual environment installed, run these commands from the repository root in PowerShell.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
& $python -X utf8 app.py --question "What is cosine similarity?"
& $python data/eval/prepare_week02.py
& $python -X utf8 app_v2.py --data artifacts/week02/corpus --kind docx --question "What backup battery does the Rainbird logger use, and how often is it calibrated?"
& $python -m pytest -q
```

The Week 2 preparation command expects the Week 1 benchmark PDFs to be available locally. The setup guide includes the corpus download, dependency installation, and OCR configuration. [Setup and usage](README.md)

Week 1 is recorded on `main`. Week 2 is recorded on `week-02-document-intelligence`, which also contains the Week 1 entry points.

## Week 3 · Hybrid retrieval

Week 3 introduced BM25, Qdrant and rank fusion. Historical BM25 Recall@3 reached 0.800. That result measures retrieved evidence coverage. Answer quality requires a separate verification step. [Weeks 1–3 implementation record](docs/COMPLETED_WORK.md)

## Week 4 (partial)

Added weighted RRF, cross-encoder reranking, query routing (off by default), a rule-based evidence verifier, citation checks, CLI, evaluator and a 60-question synthetic benchmark.

- Real models ran. Week 3 split: BM25 Recall@3 0.800 and MRR@3 0.683, reranked 0.725, equal hybrid 0.650.
- The verifier rejected 19 of 20 answerable questions on that split, so it remains experimental.
- BM25 is the recommended ranker. Accuracy targets were not met.
- Config depth and c were reset to 10 after the runs, because tuning only produced ties.
- Week 4 left independent questions, live Ollama and a QA model for subsequent evaluation.

[Original results](data/eval/RESULTS_WEEK04.md) · [Stabilization report](docs/WEEK04_STABILIZATION_REPORT.md)

## Week 5 · Answerability and recovery

Pinned CPU MiniLM QA, complete-slot checking and contextual verification recovered 60/60 supported cases on the exposed synthetic set. Historical oracle performance stayed at 1/20. [Week 5 recovery](docs/WEEK05_COMPLETION.md)

## Week 6 · Structured evidence

The experimental branch adds table coordinates, source offsets, section scope and two-operand comparisons. Independent test custody and human review are still pending. [Evaluation protocol](docs/WEEK06_PROTOCOL.md) · [Results](docs/WEEK06_RESULTS.md)

## Week 7 · Evidence completeness

The [two-reader follow-up](docs/WEEK07_COMPLETION.md) raised paraphrase coverage to 7/10 and its oracle to 8/10. Historical coverage remained 3/20. With 22/163 unsupported acceptances the new experiment stays opt-in. The stable demo is unchanged.

The experimental verifier handles grouped headers, explicit definitions, nearby aliases and two cited sections. It answered 30/30 supported development cases with 0/30 unsupported acceptances. Historical oracle coverage remained 3/20 and paraphrase oracle coverage remained 7/10. Independent evaluation is blocked pending human assignments. [Results](docs/WEEK07_RESULTS.md) · [Review handoff](docs/WEEK07_HANDOFF.md)

## Week 8 · Evidence verification

The new clause and table verifier answered all 30 supported development cases but rejected all 190 supported and 163 unsupported regression questions. Preserve ranked passage search and pause QA promotion. [Completion report](docs/WEEK08_COMPLETION.md) · [Results](docs/WEEK08_RESULTS.md)

## Week 9 · Local evidence explorer

The browser workspace adds persistent collections, multi-file indexing, filters, source previews, bookmark management and JSON export. The service matched the stable CLI on all 353 exposed rows. Ranked passages appeared for 138/163 unsupported questions, so the interface keeps excerpts separate from verified answers. [Results](docs/WEEK09_RESULTS.md)

## Week 10 · Local engineering beta

The local beta adds validated backups, cancellation and restart recovery. It passed 233 tests and all 353 retrieval comparisons. Human usability sessions are still pending. [Results](docs/WEEK10_RESULTS.md)

## Week 11 · Citation integrity and long-document testing

Export now checks saved page numbers and character ranges against the active passage. The [largest local trial](docs/WEEK11_CORPUS_BENCHMARK.md) indexed 1,895 passages across 30 documents. All three collections restored on the same laptop. [Second-machine testing](docs/WEEK11_EXTERNAL_SETUP.md) and [participant sessions](docs/WEEK11_PILOT_RESULTS.md) are still pending.

The [cross-week checks](docs/CROSS_WEEK_CHECKS.md) compare release reports with archived research records and recalculate search percentiles. The integrated suite passed 248 tests, including 14 new checks for report integrity and output handling.
