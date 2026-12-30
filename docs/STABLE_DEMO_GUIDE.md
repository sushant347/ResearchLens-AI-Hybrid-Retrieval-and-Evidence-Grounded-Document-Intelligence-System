# Local document search demo

**Read the output as ranked excerpts.** The stable BM25 search uses a 0.375 cosine threshold. It returned excerpts for 138 of 163 unsupported questions in the [Week 8 comparison](WEEK08_RESULTS.md). Check the action, subject, scope and units in the original document before relying on a passage. An abstention means the search did not return evidence above the threshold. It cannot establish that a fact is absent.

The separate Week 8 research command prints either an experimental cited answer with source offsets or insufficient evidence with a reason. It abstained on all 353 regression questions and should stay out of the stable workflow.

Run from the repository root in PowerShell with Python 3.12. On a fresh machine, complete the [Week 2 corpus and model setup](../README.md) first. The examples use the existing local corpus, English OCR language files and trusted model cache.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = "$PWD/.cache/huggingface"
$env:TESSDATA_PREFIX = "$PWD/.cache/week02/ocr-data"
$env:OMP_NUM_THREADS = '4'
& $python -m pip install -r requirements-week04-lock.txt
& $python -m pip check
& $python data/eval/fetch_corpus.py
& $python data/eval/prepare_week02.py
& $python -X utf8 app_v4.py --profile stable --data artifacts/week02/corpus
```

Use TXT, DOCX or PDF files. For scans use Tesseract with English data on PATH or set TESSDATA_PREFIX to the directory containing eng.traineddata for PyMuPDF. MiniLM loads from the configured Hugging Face cache. Use HF_HUB_OFFLINE=1 only once the pinned files are cached. The first run builds a persistent local index. Later runs reuse compatible vectors when documents and settings match. Keep caches and generated indexes local.

## Questions verified in the stable interactive session

| Question | Observed behavior |
|---|---|
| What backup battery does the Rainbird logger use? | S1 includes the nickel backup battery in station-handover.docx, logical page 1, cleaned characters 0–201. |
| Where do pink unicorns hibernate? | The program reported insufficient evidence. |
| What price is the Rainbird logger? | The cosine gate allowed relevant excerpts. They contain no price. Treat the price as unknown. |

The stable profile uses BM25 with a cosine cutoff of 0.375. Inspect each bracketed citation and confirm the actual claim. PDF page numbers are physical. DOCX and TXT use logical page 1. Character positions refer to cleaned text. Submit a blank question to exit.

## Experimental comparison

With the pinned Week 5 QA files available locally, run the following from the same shell.

```powershell
& $python -X utf8 app_v6.py --data data/week06_dev --question "Compare the maximum temperature of BX-6 with the maximum temperature of KX-8"
```

The verified result was 12 C. The first operand was 9 C from relay.docx and the second was −3 C from kiln.txt. Inspect both cited rows and headers. The experimental convention subtracts the second operand from the first.
