# ResearchLens AI · Week 1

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
