# ResearchLens 0.2.0 local engineering beta

Use the [first-time setup](WEEK09_PRODUCT_GUIDE.md) for Python 3.12, the locked dependencies, Node 24 and the pinned MiniLM download. Run from the repository root in PowerShell 7. Once prepared, start with `./scripts/start_product.ps1` and open [the local workspace](http://127.0.0.1:8765). Use -Build after a frontend change. Stop with Ctrl+C and allow the current worker to finish. Keep one process per data root.

## First session

1. [Create a collection](week10/onboarding.png). Add PDF, DOCX or UTF-8 TXT documents. The limits are 30 files per collection and 12 MiB each. [Full format and page limits](WEEK09_PRODUCT_GUIDE.md#storage-and-limits).
2. Wait for indexing. A partial index covers readable pages only. Review warnings. Stop indexing requests cancellation at the next safe boundary and may wait for a parser or model call. A stopped refresh can reuse the previous index if original files still match. Otherwise choose Index sources to retry.
3. Enter a query, restrict it by source, page or format, then [inspect a passage](week10/context.png). Press Enter on a result and Escape to leave context. PDF numbers refer to physical pages. TXT and DOCX use logical page 1. Character offsets use cleaned text and exclude the end. Check the [PDF preview](week10/pdf.png) for the original layout.
4. [Save and export](week10/saved.png) selected excerpts as JSON. BM25 ranks individual matches. The set cosine cutoff is 0.375. Neither score measures truth. A [related passage](week10/related.png) may answer a different question. An [empty result](week10/no-match.png) cannot prove absence.

## Full offline backup

Stop the server first. Finish indexing, resolve warnings and remove stale bookmarks beforehand. Use a new backup filename outside the library and a new collection name. The following commands use the default data root. For a custom root put --root and its path before the action.

```powershell
$python = '.\.venv\Scripts\python.exe'
$env:HF_HOME = "$PWD/.cache/huggingface"
$env:HF_HUB_OFFLINE = '1'
$env:TESSDATA_PREFIX = "$PWD/.cache/week02/ocr-data"
& $python -m product.backup list
$collection = Read-Host 'Collection ID from the list'
$archive = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'researchlens-copy.zip'
& $python -m product.backup save $collection $archive
& $python -m product.backup restore 'Recovered research' $archive
```

The archive contains originals, saved passages and versioned metadata. Keep it private. Restore rebuilds the index and replays saved searches in a staging folder. The restored collection receives a fresh ID and retains document and bookmark IDs. A changed chunk, missing quote or unreadable file prevents publication. Keep the original until you have reopened the copy and checked the saved passages. A citation JSON download contains only selected excerpts and cannot restore a library.

## Troubleshooting

If a collection disappears after an interrupted edit, stop the server before inspecting it. A repeated JSON field can give a collection two different names or saved locations. ResearchLens now skips the entire affected manifest and leaves it on disk. Other valid collections remain available. Preserve a copy of the affected directory before attempting recovery.

If restore reports ambiguous metadata or an unsupported archive, keep the original ZIP. The current backup format requires a single integer version field equal to 1. Avoid editing the ZIP or guessing which repeated field is correct. If you still have the working source collection, create another backup under a fresh filename. Otherwise use a verified earlier backup. Restore into a new collection and compare saved excerpts and pages before retiring any copies.

- If the launcher cannot find Python or weights, rerun the matching setup step. Override paths with -PythonPath and -ModelCache. npm is required for a new build. For missing OCR supply English Tesseract or .cache/week02/ocr-data/eng.traineddata.
- For a busy port use -Port 8767 and the printed address. The default .researchlens directory is local and unencrypted. Choose a writable, unlinked directory with -DataRoot. Keep room for originals, indexes and a temporary restore copy.
- For missing collections, stop the app and inspect the printed folder. A broken manifest stays on disk. Preserve it before restoring from a known good backup. Reindex retries failed extraction. Removed documents lose their saved excerpts and old revisions can become stale.

[Privacy and trust boundaries](LOCAL_PRIVACY_BOUNDARIES.md) · [Measurements](WEEK10_RESULTS.md)
