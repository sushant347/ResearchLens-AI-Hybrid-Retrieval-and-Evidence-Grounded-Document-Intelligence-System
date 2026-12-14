import argparse
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from pypdf.errors import PdfReadError

from rag.chunking import chunk_pages
from rag.embeddings import Embedder
from rag.ingest import load_documents
from rag.retrieval import VectorIndex


def retrieval_metrics(hits, relevant):
    relevant = {tuple(r) for r in relevant}
    if not relevant:
        raise ValueError('Metrics require answerable questions')
    ranked = [(h.chunk.source, h.chunk.page) for h in hits]
    found = set(ranked) & relevant
    rr = next((1 / rank for rank, item in enumerate(ranked, 1)
               if item in relevant), 0.0)
    return {'hit': float(bool(found)),
            'recall': len(found) / len(relevant), 'rr': rr}


def main():
    parser = argparse.ArgumentParser(description='Benchmark exact page-level retrieval')
    parser.add_argument('--data', default='data/raw')
    parser.add_argument('--questions', type=Path, default=Path('data/eval/questions.json'))
    parser.add_argument('--split', choices=('all', 'dev', 'test'), default='all')
    parser.add_argument('--k', type=int, default=3)
    parser.add_argument('--size', type=int, default=180)
    parser.add_argument('--overlap', type=int, default=30)
    parser.add_argument('--threshold', type=float, default=0.30)
    parser.add_argument('--verbose', action='store_true', help='Show ranks and excerpts')
    args = parser.parse_args()
    if args.k <= 0 or not -1 <= args.threshold <= 1:
        parser.error('k must be positive and threshold must be in [-1, 1]')
    if args.size <= 0 or not 0 <= args.overlap < args.size:
        parser.error('require size > 0 and 0 <= overlap < size')
    try:
        cases = json.loads(args.questions.read_text(encoding='utf-8'))
        cases = [case for case in cases
                 if args.split == 'all' or case.get('split') == args.split]
        if not cases:
            parser.error('no questions in the requested split')
        pages = load_documents(args.data)
        available = {(page.source, page.page) for page in pages}
        missing = {tuple(pair) for case in cases for pair in case['relevant']} - available
        if missing:
            parser.error(f'missing labelled source pages: {sorted(missing)}')
        chunks = chunk_pages(pages, args.size, args.overlap)
        embedder = Embedder()
        index = VectorIndex(chunks, embedder)
    except (OSError, ValueError, PdfReadError) as exc:
        parser.exit(1, f'Could not initialize benchmark: {exc}\n')

    print(f'{args.split} | {len(cases)} queries | {len(pages)} pages | {len(chunks)} chunks | '
          f'size={args.size} overlap={args.overlap} k={args.k} threshold={args.threshold:.2f}')
    index.search('warm up the retrieval benchmark', k=args.k)
    rows = []
    times = []
    abstentions = []
    answerable_rejections = []
    for case in cases:
        start = perf_counter()
        hits = index.search(case['question'], k=args.k)
        times.append((perf_counter() - start) * 1000)
        rejected = hits[0].score < args.threshold
        if case['relevant']:
            row = retrieval_metrics(hits, case['relevant'])
            rows.append(row)
            answerable_rejections.append(rejected)
            print(case['question'], row, f'top score={hits[0].score:.3f}, rejected={rejected}')
        else:
            abstentions.append(rejected)
            print(case['question'], f'top score={hits[0].score:.3f}, rejected={rejected}')
        if args.verbose:
            print('Expected pages', case['relevant'])
            for rank, hit in enumerate(hits, 1):
                print(f'  {rank}. {hit.chunk.id} ({hit.score:.3f}) {hit.chunk.text}')
    if rows:
        print(f'Hit@{args.k}: {mean(r["hit"] for r in rows):.3f}')
        print(f'Recall@{args.k}: {mean(r["recall"] for r in rows):.3f}')
        print(f'MRR@{args.k}: {mean(r["rr"] for r in rows):.3f}')
        print(f'Answerable rejection rate: {mean(answerable_rejections):.3f}')
    if abstentions:
        print(f'Unanswerable rejection rate: {mean(abstentions):.3f}')
    print(f'Mean retrieval latency: {mean(times):.2f} ms')
    tokenizer = embedder.model.tokenizer
    lengths = tokenizer([chunk.text for chunk in chunks], truncation=False,
                        return_length=True, verbose=False)['length']
    limit = embedder.model.max_seq_length
    print(f'Tokenizer limit: {limit}, longest chunk: {max(lengths)}, '
          f'chunks over limit: {sum(length > limit for length in lengths)}/{len(chunks)}')


if __name__ == '__main__':
    main()
