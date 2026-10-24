# Week 1 retrieval results

The benchmark uses three synthetic notes and three NIST PDFs, for 122 extractable source pages. Measured on Windows x64 with an AMD Ryzen 7 7435HS, Python 3.12.10, PyTorch 2.11.0+cpu and two intra-op threads. The embedding model is [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41), pinned at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. The dataset has 10 development and 20 held-out queries. These are exploratory results on a single small corpus.

## Threshold calibration

The development sweep held chunk size, overlap and k fixed at 180, 30 and 3. Across the four thresholds, raw Hit@3 and Recall@3 were 0.750, and MRR@3 was 0.604. The threshold controls whether any evidence is shown.

| Threshold | Answerable rejected | Unanswerable rejected |
|---:|---:|---:|
| 0.20 | 0 / 8 | 0 / 2 |
| 0.30 | 0 / 8 | 1 / 2 |
| 0.40 | 1 / 8 | 2 / 2 |
| 0.50 | 1 / 8 | 2 / 2 |

The held-out runs use 0.40, the lowest tested threshold that rejected both unsupported development queries. The CLI retains the brief’s 0.30 default. The development set is too small to establish a broadly reliable threshold.

## Held-out comparisons

The held-out split has 17 answerable and three unsupported queries. The baseline rejected 1 of 17 answerable questions and 2 of 3 unsupported questions. The rejected answerable query (q21) had its reference passage at rank 1 with cosine similarity 0.369. The accepted unsupported query (q29) scored 0.453.

| Run | Words / overlap | k | Hit@k | Recall@k | MRR@k | Mean retrieval | Chunks over 256 tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · Baseline | 180 / 30 | 3 | 0.824 | 0.765 | 0.627 | 20.61 ms | 112 / 259 |
| B · Smaller chunks | 120 / 20 | 3 | 0.706 | 0.676 | 0.637 | 22.01 ms | 36 / 362 |
| C · Larger chunks | 240 / 40 | 3 | 0.824 | 0.765 | 0.627 | 23.63 ms | 123 / 203 |
| D · Top one | 180 / 30 | 1 | 0.471 | 0.441 | 0.471 | 22.07 ms | 112 / 259 |
| E · Top five | 180 / 30 | 5 | 0.824 | 0.765 | 0.627 | 24.64 ms | 112 / 259 |

The 120-word window reduced tokenizer truncation and retrieved fewer labelled pages in the top three. The 240-word window had the same ranking metrics as the baseline and increased the share of chunks past the tokenizer limit. The longest baseline chunk was 3,116 tokens. Punctuation-heavy PDF text can yield many model tokens per whitespace-delimited word.

With 180-word chunks, raw recall rose by 0.324 from k=1 to k=3 and plateaued at k=5. All five configurations had the same rejection counts because rejection checks only the best score, and the best-score decisions agreed at 0.40. Latency is the mean over 20 queries from one warmed run per configuration.

## Reproduce the runs

Install from the lockfile and run the corpus fetch script first. Use the same MiniLM cache directory as in the [setup instructions](../../README.md). In PowerShell, run the following from the project root.

```powershell
$env:OMP_NUM_THREADS = '2'
$python = '.\.venv\Scripts\python.exe'
foreach ($threshold in 0.20, 0.30, 0.40, 0.50) {
    & $python -X utf8 evaluate.py --split dev --threshold $threshold
}
& $python -X utf8 evaluate.py --split test --threshold 0.40 --verbose
& $python -X utf8 evaluate.py --split test --threshold 0.40 --size 120 --overlap 20
& $python -X utf8 evaluate.py --split test --threshold 0.40 --size 240 --overlap 40
& $python -X utf8 evaluate.py --split test --threshold 0.40 --k 1
& $python -X utf8 evaluate.py --split test --threshold 0.40 --k 5
```

## Failure analysis

| Case | Observed behavior | Change to test |
|---|---|---|
| q04, SHA preprocessing | The amendment, a contents page and the SHA-3 cover outranked the labelled FIPS 180-4 procedure on page 18. The top score was 0.625. | Compare heading-aware chunks and add a section-match feature. |
| q07, shorter digest | A contents page ranked first at 0.579. The passage that specifies which end of the digest to keep was outside the top three. | Flag navigation pages during ingestion and measure the effect of excluding them. |
| q01, what RAG retrieves | The correct note ranked first at 0.387, below the 0.40 threshold. | Calibrate with more answerable and unsupported examples in the same topic. |
| q13 and q14, AES rounds | The labelled page was in the top three for both queries. Each returned chunk from the labelled page ended before the requested detail. | Try sentence-aware boundaries or retrieve a neighboring chunk from the same page. |
| q24, round count and digest size | The top three were all from the AES standard, yielding a hit and 0.5 recall. | Compare retrieving for each subquestion. |
| q29, CPU performance | Byte and key descriptions passed the similarity gate for a question asking for a hardware measurement. The snippets contained no such measurement. | Evaluate a separate evidence-sufficiency check on in-domain unsupported questions. |
| FIPS 197, physical page 19 | The PDF shows Table 3 as rows and columns. Text extraction flattens them into a stream, which can obscure which number belongs to which variant. | Compare table-aware extraction and check exact numeric questions independently. |

## Manual evidence review

Reviewed the baseline excerpts at threshold 0.40 for ten answerable questions (q11–q20) and all five unsupported questions across both splits. The reference answers and target page numbers are in [the labelled dataset](questions.json). The review evaluates whether the displayed excerpts contain evidence for the reference answer. Generated claim-level faithfulness remains unmeasured because a live Ollama service was unavailable.

| Query | Supporting excerpt or observed output | Review |
|---|---|---|
| q11 | `[S1]` security notes, p. 1. Retrieved text should be handled as data. | Full |
| q12 | `[S2]` FIPS 197, p. 9. The introduction identifies Rijndael. | Full |
| q13 | `[S2]` FIPS 197, p. 19. The excerpt ends before Table 3 and its round counts. | Missing |
| q14 | `[S1]` FIPS 197, p. 20. The excerpt lists the four round operations and ends before the final-round exception. | Missing |
| q15 | `[S2]` FIPS 197, p. 24. The AddRoundKey passage specifies XOR. | Full |
| q16 | `[S1]` FIPS 202, p. 30. The ordered labels and corresponding values give 136 bytes. | Full |
| q17 | `[S2]` FIPS 202, p. 25. The permutation takes a fixed input width and a round count. | Full |
| q18 | `[S2]` FIPS 180-4, p. 31. The excerpt names the 256-bit variant and gives both lengths, but starts after the heading that identifies the 224-bit variant. | Partial |
| q19 | `[S2]` FIPS 180-4, p. 19. The passage specifies both padded block sizes. | Full |
| q20 | `[S1]` FIPS 180-4, p. 29. The schedule uses eighty 64-bit words. | Full |
| q09 | Abstained at top score 0.253. | Correct abstention |
| q10 | Abstained at top score 0.337. | Correct abstention |
| q28 | Abstained at top score 0.194. | Correct abstention |
| q29 | Displayed FIPS 197 pp. 13, 12 and 34. The excerpts cover AES parameters and implementation considerations. | Unsupported question passed |
| q30 | Abstained at top score 0.343. | Correct abstention |

Seven of the ten reviewed answerable queries had complete evidence in the displayed excerpts, one had partial evidence and two lacked the requested detail. Four of the five unsupported examples were rejected, including the two examples used in calibration.

The locked environment passed all 17 tests. A real-model CLI run returned the cosine-similarity passage with its page citation and abstained on the football question. A fresh run of the corpus downloader verified all three PDF hashes.
