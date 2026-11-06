"""Search local documents with NumPy, Qdrant, BM25 or hybrid fusion."""

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from time import perf_counter

from rag.embeddings import Embedder
from rag.v2.documents import load_corpus
from rag.v3.dense import QdrantDense
from rag.v3.gate import EvidenceGate, checked_cutoff, gate_settings
from rag.v3.hybrid import MODES, Retriever
from rag.v3.pipeline import ARTIFACTS, PROFILES, prepare


def run(args):
    corpus = load_corpus(args.data, args.ocr, args.lang, args.ocr_dpi)
    for issue in corpus[2]:
        print(f"Extraction issue in {issue['source']} (page {issue['page']}): {issue['error']}")
    if not corpus[0]:
        raise ValueError('No extractable pages in the corpus')
    prepared = prepare(args.data, corpus, Embedder(), profile=args.profile,
                       artifacts=args.artifacts, ocr=args.ocr, lang=args.lang, dpi=args.ocr_dpi)
    index = prepared.index
    for issue in index.config['issues'][len(corpus[2]):]:
        print(f"Layout fallback in {issue['source']} (page {issue['page']}): {issue['error']}")
    print(f"{'Loaded' if prepared.cached else 'Prepared'} {len(index.chunks)} cached-index "
          f"chunks ({args.profile}) in {prepared.seconds:.2f} s.")
    filters = dict(source=args.source.replace('\\', '/') if args.source else None,
                   kind=args.kind, page=args.page)
    cutoff = args.threshold
    with ExitStack() as stack:
        dense = stack.enter_context(QdrantDense(index, args.db)) if args.mode in {'dense', 'hybrid'} else None
        retriever = Retriever(index, dense, args.mode, args.depth, args.constant)
        if args.calibration is not None:
            if any(value is not None for value in filters.values()):
                raise ValueError('The saved calibration applies to unfiltered queries')
            manifest = json.loads(args.calibration.read_text(encoding='utf-8'))
            try:
                calibration = manifest['profiles'][args.profile][args.mode]
            except (KeyError, TypeError) as exc:
                raise ValueError('The file has no calibration for this profile and mode') from exc
            cutoff = checked_cutoff(calibration, gate_settings(index, retriever, args.k))
        start = perf_counter()
        hits = retriever.search(args.question, args.k, **filters)
        score = EvidenceGate(index).score(args.question, hits) if cutoff is not None else None
        elapsed = (perf_counter() - start) * 1000
        if not hits or (cutoff is not None and (score is None or score < cutoff)):
            print('Insufficient retrieved evidence.')
        else:
            print('Unverified search excerpts' if cutoff is None else 'Excerpts passing the cosine gate')
            for i, hit in enumerate(hits, 1):
                c = hit.chunk
                print(f'[{i}] {c.source}, {c.page_kind} page {c.page}, {c.method}, {hit.score:.5f}')
                locations = index.config.get('table_rows', {})
                if c.id in locations:
                    location = locations[c.id]
                    print(f"Table {location['table']}, row {location['row']}")
                print(f'Dense={hit.dense_score}  BM25={hit.sparse_score}\n{c.text}\n')
        if score is not None:
            print(f'Best returned cosine {score:.3f} (cutoff {cutoff:.3f}).')
        print(f'Retrieval and gate: {elapsed:.1f} ms')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--question', required=True)
    parser.add_argument('--mode', choices=MODES, default='hybrid')
    parser.add_argument('--profile', choices=PROFILES, default='control')
    parser.add_argument('--k', type=int, default=3)
    parser.add_argument('--depth', type=int, default=20)
    parser.add_argument('--constant', type=float, default=60)
    parser.add_argument('--source')
    parser.add_argument('--kind', choices=('txt', 'pdf', 'docx'))
    parser.add_argument('--page', type=int)
    parser.add_argument('--ocr', action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument('--lang', default='eng')
    parser.add_argument('--ocr-dpi', type=int, default=200)
    gate = parser.add_mutually_exclusive_group()
    gate.add_argument('--threshold', type=float)
    gate.add_argument('--calibration', type=Path)
    parser.add_argument('--db', default=str(ARTIFACTS / 'qdrant'))
    parser.add_argument('--artifacts', type=Path, default=ARTIFACTS)
    args = parser.parse_args()
    if min(args.k, args.depth, args.ocr_dpi) <= 0 or not 0 < args.constant < float('inf'):
        parser.error('Result count, candidate depth, OCR DPI and RRF constant must be positive')
    if not args.question.strip() or (args.page is not None and args.page <= 0):
        parser.error('Supply a question and a positive page number when filtering')
    if args.threshold is not None and not -1 <= args.threshold <= 1:
        parser.error('The cosine cutoff must be in [-1, 1]')
    try:
        run(args)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f'Could not run the search: {exc}\n')


if __name__ == '__main__':
    main()
