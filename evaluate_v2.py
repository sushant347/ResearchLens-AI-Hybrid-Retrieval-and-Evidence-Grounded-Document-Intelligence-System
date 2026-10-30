"""Compare retrieval strategies against source/page/phrase evidence labels."""

import argparse
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from app_v2 import ARTIFACTS, prepare_index
from rag.chunking import chunk_pages
from rag.embeddings import Embedder
from rag.ingest import load_documents
from rag.retrieval import VectorIndex
from rag.v2.chunks import count_tokens
from rag.v2.documents import OCR_DEFAULT_DPI, load_corpus


CONFIGURATIONS = {
    'word': ('word', 180, 30),
    'token80': ('token', 80, 12),
    'token160': ('token', 160, 24),
    'token220': ('token', 220, 32),
    'semantic': ('semantic', 160, 24),
}


def norm(text):
    return ' '.join(text.casefold().split())


def labels(gold):
    yield gold
    yield from gold.get('alternatives', ())


def matches(hit, gold):
    chunk = hit.chunk
    text = norm(chunk.text)
    return any(chunk.source == label['source'] and chunk.page == label['page']
               and (phrase := norm(label['phrase'])) and phrase in text
               for label in labels(gold))


def validate_questions(questions, pages):
    available = {(page.source, page.page): norm(page.text) for page in pages}
    for case in questions:
        for item in case['gold']:
            if not any(norm(label['phrase']) and norm(label['phrase']) in
                       available.get((label['source'], label['page']), '')
                       for label in labels(item)):
                raise ValueError(f"No labelled phrase found for {case['id']}: {item}")


def evaluate(index, questions, k, threshold=0.30):
    index.search('warm up the document retrieval benchmark', k)
    rows = []
    for case in questions:
        start = perf_counter()
        hits = index.search(case['question'], k)
        elapsed = (perf_counter() - start) * 1000
        gold = case['gold']
        score = hits[0].score if hits else None
        row = dict(id=case['id'], split=case.get('split'), ms=elapsed, top_score=score,
                   rejected=score is None or score < threshold, hits=[])
        covered = set()
        for rank, hit in enumerate(hits, 1):
            found = [i for i, item in enumerate(gold) if matches(hit, item)]
            covered.update(found)
            chunk = hit.chunk
            row['hits'].append(dict(rank=rank, source=chunk.source, page=chunk.page,
                                    chunk=chunk.id, score=hit.score, gold_items=found,
                                    text=chunk.text))
        if gold:
            first = next((hit['rank'] for hit in row['hits'] if hit['gold_items']), None)
            row.update(recall=len(covered) / len(gold), hit=int(first is not None),
                       rr=1 / first if first else 0)
        rows.append(row)

    answerable = [row for row in rows if 'recall' in row]
    unanswerable = [row for row in rows if 'recall' not in row]
    if not answerable:
        raise ValueError('No answerable benchmark questions')
    summary = {key: mean(row[key] for row in answerable) for key in ('recall', 'hit', 'rr')}
    summary.update(ms=mean(row['ms'] for row in rows), chunks=len(index.chunks),
                   answerable=len(answerable), unanswerable=len(unanswerable),
                   answerable_rejection=mean(row['rejected'] for row in answerable),
                   unanswerable_rejection=(mean(row['rejected'] for row in unanswerable)
                                           if unanswerable else None))
    return {'summary': summary, 'rows': rows}


def _print_summary(name, summary, k):
    print(f"{name:8s} Hit@{k}={summary['hit']:.3f}  Recall@{k}={summary['recall']:.3f}  "
          f"MRR@{k}={summary['rr']:.3f}  {summary['chunks']} chunks  "
          f"{summary['over_budget']} over budget  {summary['ms']:.2f} ms/search  "
          f"{summary['index_seconds']:.2f} s ({summary['index_mode']})")


def run(args):
    questions = json.loads(args.questions.read_text(encoding='utf-8'))
    questions = [case for case in questions
                 if (args.suite != 'shared' or case.get('suite', 'shared') == 'shared')
                 and (args.split == 'all' or case.get('split') == args.split)]
    if not questions:
        raise ValueError('No benchmark questions in the requested suite and split')
    start = perf_counter()
    corpus = load_corpus(args.data, args.ocr, args.lang, args.ocr_dpi)
    pages, manifest, issues = corpus
    parse_seconds = perf_counter() - start
    validate_questions(questions, pages)
    start = perf_counter()
    embedder = Embedder()
    model_seconds = perf_counter() - start
    tokenizer = embedder.model.tokenizer
    budget = embedder.model.max_seq_length - tokenizer.num_special_tokens_to_add(pair=False)
    report = dict(k=args.k, threshold=args.threshold, suite=args.suite, split=args.split,
                  ocr=args.ocr, lang=args.lang, ocr_dpi=args.ocr_dpi,
                  parse_seconds=parse_seconds, model_seconds=model_seconds,
                  pages=len(pages), manifest=manifest, issues=issues, configurations={})
    print(f'{len(pages)} pages, {len(questions)} questions, {len(issues)} extraction issues')
    if args.include_week1:
        start = perf_counter()
        original = load_documents(args.data)
        if {(p.source, p.page) for p in original} != {(p.source, p.page) for p in pages}:
            raise ValueError('Week 1 comparison requires the same supported source pages')
        validate_questions(questions, original)
        original_parse_seconds = perf_counter() - start
        start = perf_counter()
        index = VectorIndex(chunk_pages(original), embedder)
        index_seconds = perf_counter() - start
        result = evaluate(index, questions, args.k, args.threshold)
        result['summary'].update(
            over_budget=sum(count_tokens(tokenizer, c.text) > budget for c in index.chunks),
            index_seconds=index_seconds, index_mode='build', parse_seconds=original_parse_seconds)
        report['configurations']['week1'] = result
        _print_summary('week1', result['summary'], args.k)

    for name in args.configuration or CONFIGURATIONS:
        strategy, size, overlap = CONFIGURATIONS[name]
        prepared = prepare_index(corpus, embedder, strategy=strategy, size=size, overlap=overlap,
                                 semantic_threshold=args.semantic_threshold, ocr=args.ocr,
                                 lang=args.lang, dpi=args.ocr_dpi, artifacts=args.artifacts,
                                 use_cache=not args.cold)
        index = prepared.index
        result = evaluate(index, questions, args.k, args.threshold)
        result['summary'].update(
            over_budget=sum(c.token_count > budget for c in index.chunks),
            index_seconds=prepared.seconds, index_mode='cache' if prepared.cached else 'build',
            size=size, overlap=overlap,
            semantic_threshold=args.semantic_threshold if strategy == 'semantic' else None)
        report['configurations'][name] = result
        _print_summary(name, result['summary'], args.k)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Wrote {args.output}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', default='data/raw')
    parser.add_argument('--questions', type=Path, default=Path('data/eval/week02.json'))
    parser.add_argument('--suite', choices=('shared', 'all'), default='shared')
    parser.add_argument('--split', choices=('all', 'dev', 'test'), default='all')
    parser.add_argument('--configuration', choices=CONFIGURATIONS, action='append')
    parser.add_argument('--include-week1', action='store_true')
    parser.add_argument('--cold', action='store_true', help='Build in memory and bypass saved indexes')
    parser.add_argument('--ocr', action='store_true')
    parser.add_argument('--lang', default='eng')
    parser.add_argument('--ocr-dpi', type=int, default=OCR_DEFAULT_DPI)
    parser.add_argument('--semantic-threshold', type=float, default=0.45)
    parser.add_argument('--k', type=int, default=3)
    parser.add_argument('--threshold', type=float, default=0.30)
    parser.add_argument('--artifacts', type=Path, default=ARTIFACTS)
    parser.add_argument('--output', type=Path, default=ARTIFACTS / 'evaluation.json')
    args = parser.parse_args()
    if args.k <= 0 or args.ocr_dpi <= 0 or not -1 <= args.threshold <= 1:
        parser.error('Require positive k and OCR DPI, with evidence threshold in [-1, 1]')
    if not 0 <= args.semantic_threshold <= 2:
        parser.error('Semantic threshold must be in [0, 2]')
    if args.include_week1 and args.suite != 'shared':
        parser.error('Week 1 comparisons require the shared suite')
    try:
        run(args)
    except (ValueError, OSError) as exc:
        parser.exit(1, f'Could not evaluate the index: {exc}\n')


if __name__ == '__main__':
    main()
