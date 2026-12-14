import argparse
from time import perf_counter

import requests
from pypdf.errors import PdfReadError
from rag.ingest import load_documents
from rag.chunking import chunk_pages
from rag.embeddings import Embedder
from rag.retrieval import VectorIndex
from rag.generation import extractive_answer, ollama_answer, select_evidence


def main():
    p = argparse.ArgumentParser(description='ResearchLens Week 1')
    p.add_argument('--data', default='data/raw')
    p.add_argument('--size', type=int, default=180)
    p.add_argument('--overlap', type=int, default=30)
    p.add_argument('--k', type=int, default=3)
    p.add_argument('--threshold', type=float, default=0.30)
    p.add_argument('--model', default=None, help='Optional local Ollama model')
    p.add_argument('--question', help='Answer one question and exit')
    args = p.parse_args()
    if args.k <= 0 or not -1 <= args.threshold <= 1:
        p.error('k must be positive and threshold must be in [-1, 1]')
    if args.size <= 0 or not 0 <= args.overlap < args.size:
        p.error('require size > 0 and 0 <= overlap < size')
    if args.question is not None and not args.question.strip():
        p.error('question must contain text')
    try:
        pages = load_documents(args.data)
        chunks = chunk_pages(pages, args.size, args.overlap)
        index = VectorIndex(chunks, Embedder())
    except (OSError, ValueError, PdfReadError) as exc:
        p.exit(1, f'Could not build index: {exc}\n')
    print(f'Indexed {len(pages)} pages and {len(chunks)} chunks.')
    if args.question is not None:
        answer_question(args.question, index, args)
        return
    print('Type exit to quit.')
    while True:
        try:
            question = input('\nQuestion: ').strip()
        except (EOFError, KeyboardInterrupt):
            print('\nGoodbye.')
            break
        if question.lower() in {'exit', 'quit'}:
            break
        if not question:
            continue
        answer_question(question, index, args)


def answer_question(question: str, index: VectorIndex, args: argparse.Namespace):
    start = perf_counter()
    hits = select_evidence(index.search(question, args.k), args.threshold)
    retrieval_ms = (perf_counter() - start) * 1000
    try:
        answer = (ollama_answer(question, hits, args.model) if args.model
                  else extractive_answer(hits))
    except (requests.RequestException, ValueError) as exc:
        print(f'Generation unavailable ({exc}). Showing retrieved evidence.')
        answer = extractive_answer(hits)
    print('\nAnswer / evidence:\n' + answer)
    if hits:
        print('\nRetrieved sources:')
        for i, h in enumerate(hits, 1):
            print(f'[S{i}] {h.chunk.source}, page {h.chunk.page}, '
                  f'similarity={h.score:.3f}, chunk={h.chunk.id}')
    print(f'Retrieval: {retrieval_ms:.1f} ms, '
          f'total: {(perf_counter() - start) * 1000:.1f} ms')


if __name__ == '__main__':
    main()
