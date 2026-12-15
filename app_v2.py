"""ResearchLens Week 2 command-line document search."""

import argparse
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from rag.embeddings import Embedder, MODEL_NAME, MODEL_REVISION
from rag.generation import extractive_answer, select_evidence
from rag.v2.chunks import semantic_chunks, token_windows, word_windows
from rag.v2.documents import OCR_DEFAULT_DPI, PARSER_VERSION, load_corpus
from rag.v2.store import PersistentIndex, fingerprint, storage_path


ARTIFACTS = Path('artifacts/week02')
STRATEGIES = ('word', 'token', 'semantic')


@dataclass(frozen=True)
class PreparedIndex:
    index: PersistentIndex
    path: Path
    cached: bool
    seconds: float
    recovered: bool = False


def prepare_index(corpus, embedder, *, strategy='token', size=None, overlap=None,
                  semantic_threshold=0.45, ocr=False, lang='eng', dpi=OCR_DEFAULT_DPI,
                  artifacts=ARTIFACTS, use_cache=True):
    start = perf_counter()
    pages, manifest, issues = corpus
    if not pages:
        raise ValueError(f'Empty corpus. Extraction issues: {issues}')
    tokenizer = embedder.model.tokenizer
    if not tokenizer.is_fast:
        raise ValueError('The embedding model needs a fast tokenizer with offset mappings')
    budget = embedder.model.max_seq_length - tokenizer.num_special_tokens_to_add(pair=False)
    size, overlap = chunk_settings(strategy, size, overlap, semantic_threshold)
    if strategy != 'word' and size > budget:
        raise ValueError(f'{strategy} chunk size must be <= {budget} content tokens')
    config = dict(
        manifest=manifest, issues=issues, model=MODEL_NAME, model_revision=MODEL_REVISION,
        dimension=embedder.model.get_sentence_embedding_dimension(),
        parser_version=PARSER_VERSION, strategy=strategy, size=size, overlap=overlap,
        semantic_threshold=semantic_threshold if strategy == 'semantic' else None,
        budget=budget, ocr=ocr, lang=lang if ocr else None, dpi=dpi if ocr else None,
        pages=[fingerprint([p.source, p.page, p.text, p.method]) for p in pages],
    )
    path = storage_path(Path(artifacts) / 'indexes' / fingerprint(config))
    recovered = False
    if use_cache and path.exists():
        try:
            index = PersistentIndex.load(path, embedder, config)
            return PreparedIndex(index, path, True, perf_counter() - start)
        except (OSError, ValueError):
            # Retain the incomplete or corrupt artifact for inspection.
            try:
                path.rename(path.with_name(f'.invalid-{uuid4().hex}'))
                recovered = True
            except FileNotFoundError:
                pass  # Another process already moved the old artifact.

    chunks = []
    for page in pages:
        if strategy == 'word':
            chunks.extend(word_windows(page, tokenizer, size, overlap))
        elif strategy == 'token':
            chunks.extend(token_windows(page, tokenizer, size, overlap))
        else:
            chunks.extend(semantic_chunks(page, tokenizer, embedder, size,
                                          min(40, size), semantic_threshold, overlap))
    index = PersistentIndex.build(chunks, embedder, config)
    if use_cache:
        try:
            index.save(path)
        except FileExistsError:
            index = PersistentIndex.load(path, embedder, config)
    return PreparedIndex(index, path, False, perf_counter() - start, recovered)


def chunk_settings(strategy, size, overlap, semantic_threshold):
    if strategy not in STRATEGIES:
        raise ValueError(f'Unknown chunking strategy: {strategy}')
    size = (180 if strategy == 'word' else 160) if size is None else size
    overlap = (30 if strategy == 'word' else 24) if overlap is None else overlap
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError('Require size > 0 and 0 <= overlap < size')
    if not 0 <= semantic_threshold <= 2:
        raise ValueError('Semantic threshold must be in [0, 2]')
    return size, overlap


def prepare(data='data/raw', strategy='token', ocr=False, lang='eng',
            size=None, overlap=None, threshold=0.45, *, dpi=OCR_DEFAULT_DPI,
            artifacts=ARTIFACTS):
    corpus = load_corpus(data, ocr, lang, dpi)
    pages, _, issues = corpus
    for issue in issues:
        location = f", page {issue['page']}" if issue['page'] is not None else ''
        print(f"Extraction issue in {issue['source']}{location}: {issue['error']}")
    if not pages:
        raise ValueError('No extractable pages in the corpus')
    result = prepare_index(corpus, Embedder(), strategy=strategy, size=size,
                           overlap=overlap, semantic_threshold=threshold,
                           ocr=ocr, lang=lang, dpi=dpi, artifacts=artifacts)
    index = result.index
    budget = index.config['budget']
    if result.recovered:
        print('Rebuilt an invalid saved index. The old files were retained.')
    print(f"{'Loaded cached' if result.cached else 'Built'} embeddings in {result.seconds:.2f} s.")
    print(f"Indexed {len(pages)} pages and {len(index.chunks)} chunks "
          f"({sum(c.token_count > budget for c in index.chunks)} over budget).")
    return index


def answer_question(question, index, args):
    start = perf_counter()
    hits = index.search(question, args.k, args.source, args.kind, args.page)
    hits = select_evidence(hits, args.threshold)
    print(extractive_answer(hits))
    for number, hit in enumerate(hits, 1):
        chunk = hit.chunk
        print(f'[S{number}] {chunk.source}, {chunk.page_kind} page {chunk.page}, '
              f'{chunk.method}, similarity={hit.score:.3f}, version={chunk.sha256[:12]}')
    print(f'Retrieval: {(perf_counter() - start) * 1000:.1f} ms')


def main():
    parser = argparse.ArgumentParser(description='ResearchLens Week 2 document search')
    parser.add_argument('--data', default='data/raw')
    parser.add_argument('--artifacts', type=Path, default=ARTIFACTS)
    parser.add_argument('--strategy', choices=STRATEGIES, default='token')
    parser.add_argument('--ocr', action='store_true')
    parser.add_argument('--lang', default='eng')
    parser.add_argument('--ocr-dpi', type=int, default=OCR_DEFAULT_DPI)
    parser.add_argument('--size', type=int, help='Window in words or content tokens')
    parser.add_argument('--overlap', type=int)
    parser.add_argument('--semantic-threshold', type=float, default=0.45)
    parser.add_argument('--source', help='File path relative to the corpus')
    parser.add_argument('--kind', choices=('pdf', 'txt', 'docx'))
    parser.add_argument('--page', type=int)
    parser.add_argument('--k', type=int, default=3)
    parser.add_argument('--threshold', type=float, default=0.30)
    parser.add_argument('--question', help='Answer one question and exit')
    args = parser.parse_args()
    if args.k <= 0 or not -1 <= args.threshold <= 1:
        parser.error('Require positive k and evidence threshold in [-1, 1]')
    if args.ocr_dpi <= 0 or (args.page is not None and args.page <= 0):
        parser.error('OCR DPI and page numbers must be positive')
    if args.question is not None and not args.question.strip():
        parser.error('Question must contain text')
    if args.source:
        args.source = args.source.replace('\\', '/')
    try:
        chunk_settings(args.strategy, args.size, args.overlap, args.semantic_threshold)
        index = prepare(args.data, args.strategy, args.ocr, args.lang, args.size,
                        args.overlap, args.semantic_threshold, dpi=args.ocr_dpi,
                        artifacts=args.artifacts)
    except (ValueError, OSError) as exc:
        parser.exit(1, f'Could not prepare the index: {exc}\n')
    if args.question is not None:
        answer_question(args.question, index, args)
        return
    print('Type exit to quit.')
    while True:
        try:
            question = input('Question: ').strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in {'exit', 'quit'}:
            break
        if question:
            answer_question(question, index, args)


if __name__ == '__main__':
    main()
