# ResearchLens AI

[Check the evidence across Weeks 1–11](docs/CROSS_WEEK_CHECKS.md) to verify the published datasets, archived runs and release measurements or compare a fresh local run.

**Week 11 validation** covers long-document performance and saved citation integrity. Second-machine and participant checks remain pending. [Completion report](docs/WEEK11_COMPLETION.md) · [Benchmark](docs/WEEK11_CORPUS_BENCHMARK.md) · [Research summary](docs/RESEARCHLENS_RESEARCH_SUMMARY.md)

**Week 10 local engineering beta** adds indexing cancellation, recovery and portable backups. [Start the beta](docs/LOCAL_BETA_GUIDE.md) · [Completion report](docs/WEEK10_COMPLETION.md) · [Capacity measurements](docs/WEEK10_RESULTS.md) · [Local privacy](docs/LOCAL_PRIVACY_BOUNDARIES.md)

## Local document search and evidence explorer

Create collections, search PDF, DOCX and TXT sources, inspect highlighted passages and export saved citations. The browser interface runs locally. Results may be relevant without answering the question.

[First-time setup](docs/WEEK09_PRODUCT_GUIDE.md) · [3-minute walkthrough](docs/week09/walkthrough.webm) · [Week 9 completion](docs/WEEK09_COMPLETION.md) · [Test results](docs/WEEK09_RESULTS.md)

With the existing Python environment and local model cache, run `./scripts/start_product.ps1` in PowerShell and open [ResearchLens](http://127.0.0.1:8765).

![Local evidence explorer with highlighted text](docs/week09/context.png)

## Earlier research

[Stable demo guide](docs/STABLE_DEMO_GUIDE.md) · [Week 8 completion](docs/WEEK08_COMPLETION.md) · [Week 7 completion](docs/WEEK07_COMPLETION.md) · [Project progress](ResearchLens_AI_Progress.md)

Use the stable profile for ranked passage search. The experimental Week 8 verifier abstained on every exposed regression question and remains disabled by default.

[Week 6 structured evidence](docs/WEEK06_COMPLETION.md) · [Week 6 validation](docs/WEEK06_RESULTS.md)

[Week 5 verification report](docs/WEEK05_COMPLETION.md) · [Benchmarks and release decision](docs/WEEK05_RESULTS.md)

An AI-powered document intelligence system featuring hybrid retrieval, BM25, semantic embeddings, Qdrant, OCR, persistent indexing, evidence-grounded citations, and systematic retrieval evaluation.

[Week 1 branch](https://github.com/sushant347/ResearchLens-AI-Hybrid-Retrieval-and-Evidence-Grounded-Document-Intelligence-System/tree/week-01-baseline) · [Week 2 branch](https://github.com/sushant347/ResearchLens-AI-Hybrid-Retrieval-and-Evidence-Grounded-Document-Intelligence-System/tree/week-02-document-intelligence) · [Week 3 branch](https://github.com/sushant347/ResearchLens-AI-Hybrid-Retrieval-and-Evidence-Grounded-Document-Intelligence-System/tree/week-03-hybrid-retrieval) · [Week 4 branch](https://github.com/sushant347/ResearchLens-AI-Hybrid-Retrieval-and-Evidence-Grounded-Document-Intelligence-System/tree/week-04-retrieval-optimization)

[Completed work across all three weeks](docs/COMPLETED_WORK.md)

[Week 4 completion audit](docs/WEEK04_COMPLETION.md)

The weekly branches contain labeled retrospective milestone commits.

## Week 1 · Cited document search

Continue with [Week 2 document intelligence](#week-2-document-intelligence) for DOCX, OCR, token-aware chunking and persistent indexing.

See [Week 3 hybrid retrieval](#week-3-hybrid-retrieval) for BM25, Qdrant, rank fusion and the calibrated evidence gate.

ResearchLens searches local UTF-8 text and text-based PDFs. It returns evidence excerpts with source names, physical page numbers, similarity scores and chunk IDs. The default runs locally on CPU. An optional Ollama model can synthesize an answer with citations.

```mermaid
flowchart LR
    A[PDFs and text] --> B[Pages with source metadata]
    B --> C[Overlapping word chunks]
    C --> D[Normalized MiniLM vectors]
    Q[Question] --> E[Normalized MiniLM vector]
    D --> F[Exact cosine search]
    E --> F
    F --> G{Evidence meets score threshold?}
    G -->|Yes| H[Cited excerpts or local Ollama answer]
    G -->|No| I[Abstain]
```

The index is rebuilt at startup. Unit-normalized vectors make cosine similarity a dot product. NumPy scores every chunk and sorts the results, breaking ties in corpus order. For example, `[1, 2]` and `[2, 1]` have dot product 4 and norms of √5, giving cosine similarity 0.8. Implementing retrieval directly in NumPy makes each step visible and testable.

## Run locally

For the measured setup, use Python 3.12 and run these commands from the project root in PowerShell.

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
& .\.venv\Scripts\python.exe -X utf8 app.py --question "What is cosine similarity?"
& .\.venv\Scripts\python.exe -m pytest -q
```

The lock captures the Windows x64 CPU environment. On other platforms, install from `requirements.txt` with the PyTorch build that suits your system. The first startup downloads the pinned MiniLM weights. Use `app.py` without `--question` for interactive mode and type `exit` to quit. Use `--data` to point the CLI at another folder. Text files get logical page 1. PDF pages are numbered from 1 in file order, including front matter.

In the measured run, the example returned `[S1] rag_notes.txt, page 1, similarity=0.415, chunk=rag_notes.txt:1:0`.

For optional local synthesis, start Ollama and pull a model such as `qwen2.5:1.5b`. Pass `--model qwen2.5:1.5b` to the CLI. Without evidence, the CLI abstains before attempting a generation request. An invalid citation ID causes abstention. A connection or response-format failure falls back to cited excerpts. Automated tests exercise these paths with mocked responses. Live synthesis is deferred because Ollama was unavailable on the benchmark machine.

## Corpus

The three tracked starter notes cover RAG, retrieval evaluation and instructions embedded in retrieved text. Add the benchmark PDFs by running `python data/eval/fetch_corpus.py` in the same environment. The script downloads or verifies exact SHA-256 hashes for the following public U.S. government publications. Other contents of `data/raw` are ignored by Git.

| Local file | Publication |
|---|---|
| `fips-180-4.pdf` | [Secure Hash Standard, August 2015](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) |
| `fips-197.pdf` | [Advanced Encryption Standard, May 2023 update](https://csrc.nist.gov/pubs/fips/197/final) |
| `fips-202.pdf` | [SHA-3 Standard, August 2015](https://csrc.nist.gov/pubs/fips/202/final) |

NIST-authored federal publications are public domain in the United States. Third-party material can carry separate rights. [NIST’s publication rights and licensing policy](https://www.nist.gov/open/license)

## Evaluation

`data/eval/questions.json` contains 30 manually labelled questions with reference answers and physical source-page labels. There are 15 single-source, 5 paraphrase, 5 multi-source and 5 unanswerable queries. The development split contains 10 queries. The held-out split contains 20. Labels point to selected evidence pages, so equivalent evidence elsewhere can count as a ranking miss. Use the same corpus for each comparison.

- Hit@k is the fraction of answerable questions with at least one labelled page among the top k chunks.
- Recall@k is the mean fraction of labelled pages retrieved. Duplicates from a page count once.
- MRR@k averages the reciprocal of the first relevant chunk rank. A miss contributes zero.
- Threshold rejection uses the highest chunk score. Answerable and unanswerable rejection rates are reported separately. Ranking metrics use the original results before filtering.
- Mean retrieval latency includes query encoding and exact search after one warm-up query. It excludes loading, index construction and generation.

On the 20 held-out questions, the 180-word baseline achieved **0.824 Hit@3**, **0.765 Recall@3** and **0.627 MRR@3**. At the development-selected threshold of 0.40, it rejected one of 17 answerable questions and two of three unsupported questions. [Measured results, reproduction commands and evidence review](data/eval/RESULTS.md)

## Limitations and Week 2

Similarity scores rank passages. A question that shares vocabulary with the corpus can get a high score even when the answer is absent. Citation IDs locate retrieved chunks. Verifying claim support still requires reading the passages. PDFs can lose table structure or distort mathematical glyphs during extraction. Word-based chunks can exceed MiniLM’s 256-token limit, and page-by-page chunking can split evidence across page boundaries.

Week 2 can add richer parsing, token-aware chunking, metadata filtering and persistent storage. Keep this benchmark as a common comparison when changing retrieval.

## Week 2 document intelligence

`app_v2.py` adds PDF, UTF-8 text and DOCX ingestion, optional OCR on PDF pages with little selectable text, and exact cosine search with source, file-type and page filters. A source version is the SHA-256 of the original file bytes. PDF citations use physical page numbers. DOCX and TXT citations use logical page 1. Chunk offsets refer to the cleaned page text.

```mermaid
flowchart LR
    A[PDF TXT DOCX] --> B[Extract pages and record file hashes]
    B --> C[Word token or semantic chunks]
    C --> D[MiniLM embeddings]
    D --> E[Local JSON and NumPy index]
    E --> F[Metadata-filtered cosine search]
    Q[Question] --> F
    F --> G[Cited excerpts or abstention]
```

In PowerShell, use the existing project virtual environment from the repository root.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements-week02-lock.txt
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
& $python data/eval/fetch_corpus.py
& $python data/eval/prepare_week02.py
& $python -X utf8 app_v2.py --data artifacts/week02/corpus --kind docx --question "What backup battery does the Rainbird logger use, and how often is it calibrated?"
& $python -m pytest -q
```

The three Week 2 examples are synthetic files under `data/week02`. The preparation command copies the benchmark documents into the ignored `artifacts/week02/corpus` directory so `data/raw` stays available for the original benchmark. Use `app_v2.py --data <folder>` for another corpus.

To enable OCR, install Tesseract, make its executable available on PATH, and check the language with `tesseract --list-langs`. If the executable is unavailable, set `TESSDATA_PREFIX` to the folder containing the language files for PyMuPDF’s bundled OCR engine. Then add `--ocr` to `app_v2.py` or `evaluate_v2.py`. English is the default, and `--lang` selects other installed language data. [Tesseract installation](https://tesseract-ocr.github.io/tessdoc/Installation.html) · [PyMuPDF OCR guide](https://pymupdf.readthedocs.io/en/latest/recipes-ocr.html)

- `--strategy word` defaults to 180 words and 30 words of overlap. It can truncate at the embedding step and serves as a comparison baseline.
- `--strategy token` defaults to 160 tokens and 24 tokens of overlap. It checks the actual model budget and retains character offsets.
- `--strategy semantic` uses adjacent sentence similarity and the same token cap. Tune the boundary cutoff with `--semantic-threshold`. Long single sentences use overlapping token windows.

The app applies `--source`, `--kind` and `--page` before ranking. Use `--threshold` to control evidence display. The default 0.30 is intended for initial exploration. The index is keyed by source bytes, extracted page text, the pinned model revision and the parsing and chunk settings. Startup still parses the source files. A matching index skips document embedding. Index directories use JSON and NumPy with checksums and atomic publication. Treat them as local artifacts from a trusted workspace.

The Week 2 shared comparison uses the original six files and the same 30 questions, scored by source, page and phrase. On those questions, 220-token windows matched the Week 1 Recall@3 of **0.620** and kept all chunks within the model budget. With English OCR enabled, the 35-question expanded suite reached **0.650 Recall@3**. [Week 2 results, reproduction commands and failure analysis](data/eval/RESULTS_WEEK02.md)

PDF text sorting can read across two columns and flatten tables. DOCX logical pages exclude layout-dependent structure such as rendered pagination. OCR uses a short-native-text heuristic and can overlook raster text on pages with longer native passages. Semantic boundaries rely on a simple sentence splitter, and a long sentence can be truncated during boundary scoring. Scores can be high for passages that share vocabulary with an unsupported question.

## Week 3 hybrid retrieval

`app_v3.py` reuses Week 2’s cached MiniLM vectors. It supports NumPy exact search, embedded Qdrant exact search, BM25 keyword search and reciprocal rank fusion of Qdrant and BM25 rankings. Qdrant uses the same source, kind and page filters as the other modes. The local Qdrant path should be open in one process at a time. [Qdrant local client](https://github.com/qdrant/qdrant-client#local-mode)

Run in PowerShell from the project root using the same OCR setup as Week 2.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = Join-Path (Get-Location) '.cache/huggingface'
& $python -m pip install -r requirements-week03-lock.txt
& $python data/eval/fetch_corpus.py
& $python data/eval/prepare_week02.py
& $python -X utf8 app_v3.py --data artifacts/week02/corpus --mode sparse --profile tables --kind docx --question "How many samples can the Quartz shelf hold?"
& $python -m pytest -q
```

The default profile reproduces the Week 2 token configuration. Use `--profile columns` for the verified two-column PDF profile, `--profile tables` for the DOCX row representation, or `--profile repaired` for both. These repairs target the benchmark fixtures. Untuned searches display unverified excerpts. Pass the matching `--calibration artifacts/week03/calibration.json` from the evaluator to apply the cosine gate to unfiltered queries. Use the same search mode, profile, top-k, and RRF settings as the saved calibration.

On the frozen set of 23 held-out questions, **BM25 led with 0.800 Recall@3**. Hybrid RRF reached **0.650** and the two dense implementations reached **0.625**. The cosine gate still accepted an unsupported hardware benchmark question. [Week 3 benchmark, setup commands and failure analysis](data/eval/RESULTS_WEEK03.md)

## Week 4: stabilized retrieval and experimental evidence verification

BM25 remains the default retrieval mode with the Week 3 cosine gate. The experimental profile adds weighted RRF, a pinned CPU cross-encoder, query routing and a conservative sentence-level evidence verifier. Optional generated answers must pass the claim-specific citation check.

```powershell
& $python -X utf8 app_v4.py --data artifacts/week02/corpus --profile stable --question "What backup battery does the Rainbird logger use?"
& $python -X utf8 app_v4.py --offline --profile experimental --data data/week04 --question "What does a child ticket cost?"
& $python -X utf8 app_v4.py --profile experimental --data artifacts/week02/corpus --rerank --question "What is the price of the Quartz shelf?"
& $python -X utf8 evaluate_v4.py --offline --split dev --config configs/week04_stabilized_selection.json --output artifacts/week04/dev.json
& $python -X utf8 evaluate_v4.py --split test --config configs/week04_stabilized_selection.json --output artifacts/week04/test.json
```

Stable settings are in `configs/week04.json`. Experimental defaults are in `configs/week04_experimental.json`, and the development-selected settings are in `configs/week04_stabilized_selection.json`. The cross-encoder model is pinned at revision `233902d25c440f23af6f7d6e94d2946bac0bee0a`. Use `--no-gate` for unverified search excerpts, or `--trace` for candidate and gate diagnostics. Offline mode uses word-based chunks and BM25. For controlled real-model comparisons, configure the original embedding cache and English OCR data.

See the [stabilization report](docs/WEEK04_STABILIZATION_REPORT.md) for verified results and remaining limitations. The [incoming branch results](data/eval/RESULTS_WEEK04.md) and [original audit](docs/WEEK04_COMPLETION.md) preserve the earlier measurements.
