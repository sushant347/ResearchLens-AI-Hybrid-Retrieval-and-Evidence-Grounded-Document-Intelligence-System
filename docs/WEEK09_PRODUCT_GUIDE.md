# ResearchLens · Local document search and evidence explorer

Use this single-user workspace on your own computer with documents you are authorized to read. It ranks related text and provides locators. Inspect the passage and source before relying on any claim.

## First launch on Windows

Use Python 3.12, PowerShell 7 and Node 24 with npm. Run from the repository root. On a fresh checkout, set up the existing Python lock and download the pinned public sentence embedding model once.

```powershell
py -3.12 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements-week04-lock.txt
& $python -m pip check
$env:HF_HOME = "$PWD/.cache/huggingface"
$env:HF_HUB_OFFLINE = '0'
& $python -c "from rag.embeddings import Embedder; Embedder()"
./scripts/start_product.ps1 -Build
```

If the project environment and cache already exist, run only the launcher. Open [the local workspace](http://127.0.0.1:8765). Stop with Ctrl+C. For later starts run `./scripts/start_product.ps1`. The first build needs npm registry access. After setup the server loads local files offline. Use `-Build` again after frontend changes. The server serves compiled files and the API on one origin. Keep one process per data directory. Use the exact IP address printed at startup.

The CPU encoder is sentence-transformers/all-MiniLM-L6-v2 at 1110a243fdf4706b3f48f1d95db1a4f5529b4d41. No QA weights or generator are needed. For scanned PDFs install English Tesseract or provide eng.traineddata under .cache/week02/ocr-data. Missing OCR can leave a partial index. The UI reports unreadable pages.

## Three-minute example

1. Create **Field research**. Add lumen.txt, northwind.docx and echo.pdf from data/week08_dev. Multiple selection and drag-and-drop both work. Wait for indexing to finish.
2. Ask “Who owns the Lumen relay?” Open the first card. Compare the highlighted passage against the original. Copy the excerpt with its locator, then save it.
3. Filter to PDF and ask “Who owns the Echo pump?” Expand the page preview. Use DOCX and “Who installed the Northwind relay?” to compare logical and physical pages.
4. Reload and open Saved. Select one excerpt and export JSON. Check the filename, source SHA-256, exact quote, cleaned offsets, ranking score, query and index revision.
5. Clear filters. Try “Who painted the Lumen relay?” The ownership statement may be related without resolving that question. Try an absent term such as “zygomorphicnebulaxxx” for the no-match state.

[Recorded walkthrough](week09/walkthrough.webm) · [PDF preview](week09/pdf.png) · [Results](WEEK09_RESULTS.md)

## Storage and limits

- Files, cleaned pages, vectors, collection names and saved queries are stored locally in the ignored .researchlens directory. These files are unencrypted. Use a private local folder with normal Windows account protections. Do not point the service at an untrusted folder or expose the port publicly.
- Up to 20 collections, 30 documents per collection, 12 MiB per file and 100 saved excerpts per collection. UTF-8 TXT, non-macro DOCX and unencrypted PDFs only. DOCX packages allow 800 entries and 32 MiB expanded. PDFs allow 100 pages, up to 10 low-text pages for OCR and 2 million square points per page. Parsing has a 90-second per-file timeout. Limits are 500,000 cleaned characters per file and 1.5 million per collection.
- Query length is 1–500 characters and the API allows 1–20 results. BM25 scores rank individual passages. The highest cosine similarity in the result set determines whether the set appears at the fixed 0.375 threshold. Neither value measures answer confidence.
- PDF numbers identify physical pages. DOCX/TXT use logical page 1. Offsets count Unicode characters in cleaned text with an exclusive end. An excerpt may cover a whole short document. The viewer includes up to 900 adjacent characters on each side.
- Identical content is skipped. Remove an existing document before adding a changed copy with the same name. Deletion removes its bookmarks and invalidates the collection index. A changed index revision makes remaining old bookmarks stale. Remove them and save fresh results. Deleting a collection removes its managed files. Separate downloaded exports remain on disk.
- Reindex retries extraction. A partial index searches readable text only. For offline errors, restart the service. For failed model loading, check the cache and rerun the setup. Originals open as downloads. PDF previews are rendered page images. The application does not run document macros. Only open trusted originals with other software.
