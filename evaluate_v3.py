"""Tune hybrid search on development data and measure the frozen Week 2 split."""

import argparse
from dataclasses import asdict
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
from statistics import mean, median
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from evaluate_v2 import matches, norm, validate_questions
from rag.embeddings import Embedder, MODEL_NAME, MODEL_REVISION
from rag.v2.chunks import semantic_chunks
from rag.v2.documents import load_corpus
from rag.v2.store import PersistentIndex, fingerprint
from rag.v3.dense import QdrantDense
from rag.v3.gate import EvidenceGate, choose_threshold, gate_settings
from rag.v3.hybrid import MODES, Result, Retriever, fuse
from rag.v3.pipeline import ARTIFACTS, PROFILES, prepare
from rag.v3.sparse import BM25, eligible


FROZEN_QUESTIONS = Path('data/eval/week02.json')
DEPTHS = (5, 10, 20, 40)
CONSTANTS = (10, 30, 60)
DIAGNOSTIC_DEPTH = 20


def split_questions(questions):
    split = {'dev': [], 'test': []}
    ids, texts = set(), set()
    for case in questions:
        if not isinstance(case, dict) or not all(key in case for key in ('id', 'question', 'gold', 'split')):
            raise ValueError('Each benchmark case needs id, question, gold and split')
        case_id, question, gold, part = (case[k] for k in ('id', 'question', 'gold', 'split'))
        if (not isinstance(case_id, str) or not case_id.strip() or case_id in ids
                or not isinstance(question, str) or not question.strip()
                or norm(question) in texts or part not in split or not isinstance(gold, list)):
            raise ValueError(f'Invalid case or split leakage for {case_id!r}')
        for item in gold:
            if not isinstance(item, dict) or not isinstance(item.get('alternatives', []), list):
                raise ValueError(f'Invalid gold evidence for {case_id}')
            for label in [item, *item.get('alternatives', [])]:
                if (not isinstance(label, dict)
                        or not isinstance(label.get('source'), str) or not label['source'].strip()
                        or type(label.get('page')) is not int or label['page'] < 1
                        or not isinstance(label.get('phrase'), str) or not label['phrase'].strip()):
                    raise ValueError(f'Invalid source, page or phrase for {case_id}')
        filters = case.get('filters', {})
        if (not isinstance(filters, dict) or filters.keys() - {'source', 'page', 'kind'}
                or ('page' in filters and (type(filters['page']) is not int or filters['page'] < 1))
                or ('source' in filters and not isinstance(filters['source'], str))
                or ('kind' in filters and filters['kind'] not in ('pdf', 'txt', 'docx'))):
            raise ValueError(f'Invalid metadata filters for {case_id}')
        ids.add(case_id)
        texts.add(norm(question))
        split[part].append(case)
    for name, cases in split.items():
        if not cases or not any(c['gold'] for c in cases) or all(c['gold'] for c in cases):
            raise ValueError(f'The {name} split needs answerable and unsupported questions')
    return split['dev'], split['test']


def metrics(hits, gold):
    if not gold:
        return {}
    covered = [any(matches(hit, label) for hit in hits) for label in gold]
    first = next((i for i, hit in enumerate(hits, 1) if any(matches(hit, g) for g in gold)), None)
    return dict(hit=int(first is not None), recall=mean(covered),
                rr=1 / first if first is not None else 0., complete=int(all(covered)))


def evaluate(retriever, gate, cases, k):
    retriever.search(cases[0]['question'], k, **cases[0].get('filters', {}))
    rows = []
    for case in cases:
        start = perf_counter()
        hits = retriever.search(case['question'], k, **case.get('filters', {}))
        retrieval_ms = (perf_counter() - start) * 1000
        score = gate.score(case['question'], hits)
        gated_ms = (perf_counter() - start) * 1000
        rows.append(dict(id=case['id'], answerable=bool(case['gold']), score=score,
                         ms=retrieval_ms, gated_ms=gated_ms,
                         **metrics(hits, case['gold']), hits=[
                             {'chunk': hit.chunk.id, 'source': hit.chunk.source,
                              'page': hit.chunk.page, 'text': hit.chunk.text,
                              'score': hit.score, 'dense_score': hit.dense_score,
                              'sparse_score': hit.sparse_score, 'dense_rank': hit.dense_rank,
                              'sparse_rank': hit.sparse_rank} for hit in hits]))
    return rows


def summarize(rows, cutoff):
    positive = [row for row in rows if row['answerable']]
    negative = [row for row in rows if not row['answerable']]
    accepted = {row['id'] for row in rows if row['score'] is not None and row['score'] >= cutoff}
    accepted_positive = [row for row in positive if row['id'] in accepted]
    return dict(**{key: mean(row[key] for row in positive) for key in ('hit', 'recall', 'rr', 'complete')},
                median_ms=median(row['ms'] for row in rows), p95_ms=float(np.percentile([r['ms'] for r in rows], 95)),
                gated_p95_ms=float(np.percentile([r['gated_ms'] for r in rows], 95)),
                false_accept=sum(r['id'] in accepted for r in negative) / len(negative),
                false_reject=1 - len(accepted_positive) / len(positive),
                coverage=len(accepted) / len(rows), answerable=len(positive), unsupported=len(negative),
                accepted_answerable=len(accepted_positive),
                accepted_hit=mean(row['hit'] for row in accepted_positive) if accepted_positive else None)


def tune(dense, sparse, dev, k):
    candidates = [(case, dense.search(case['question'], max(k, *DEPTHS), **case.get('filters', {})),
                   sparse.search(case['question'], max(k, *DEPTHS), **case.get('filters', {})))
                  for case in dev if case['gold']]
    trials = []
    for depth in DEPTHS:
        for constant in CONSTANTS:
            rows = [metrics(fuse(d[:max(k, depth)], s[:max(k, depth)], k, constant),
                            case['gold']) for case, d, s in candidates]
            trials.append(dict(depth=depth, constant=constant,
                               **{key: mean(row[key] for row in rows)
                                  for key in ('hit', 'recall', 'rr', 'complete')}))
    best = max(trials, key=lambda row: (row['recall'], row['complete'], row['hit'],
                                       row['rr'], -row['depth'], -row['constant']))
    return best, trials


def exact_parity(index, dense, cases, k):
    max_difference = 0.
    for query, filters in cases:
        original = index.search(query, len(index.chunks), **filters)
        actual = dense.search(query, k, **filters)
        if len(actual) != min(k, len(original)):
            raise ValueError(f'Qdrant returned a different number of eligible hits for {filters}')
        if not actual:
            continue
        expected = {hit.chunk.id: hit.score for hit in original}
        for rank, (chunk, score) in enumerate(actual):
            if chunk.id not in expected or abs(score - expected[chunk.id]) > 1e-5:
                raise ValueError(f'Qdrant score/payload mismatch for {query!r}')
            if abs(score - original[rank].score) > 1e-5:
                raise ValueError(f'Qdrant rank mismatch outside score ties for {query!r}')
            max_difference = max(max_difference, abs(score - expected[chunk.id]))
    return dict(queries=len(cases), k=k, max_difference=max_difference, tolerance=1e-5)


def diagnose(index, dense, sparse, cases, saved_rows, cutoff, depth):
    """Classify each gold item and keep the candidate branches for inspection."""
    outputs = []
    for case, row in zip(cases, saved_rows, strict=True):
        filters = case.get('filters', {})
        probe_depth = max(depth, DIAGNOSTIC_DEPTH)
        dense_hits = dense.search(case['question'], probe_depth, **filters)
        sparse_hits = sparse.search(case['question'], probe_depth, **filters)
        ranked = [Result(c, s) for c, s in dense_hits[:depth] + sparse_hits[:depth]]
        accepted = row['score'] is not None and row['score'] >= cutoff
        problems = []
        for gold in case['gold']:
            oracle = [c for c in index.chunks if matches(Result(c, 0.), gold)]
            in_top = any(h['chunk'] == c.id for h in row['hits'] for c in oracle)
            if not oracle:
                stage = 'segmentation'
            elif not any(eligible(c, **filters) for c in oracle):
                stage = 'metadata_filter'
            elif not any(matches(hit, gold) for hit in ranked):
                stage = 'candidate_ranking'
            elif not in_top:
                stage = 'fusion_cutoff'
            else:
                stage = 'covered' if accepted else 'evidence_gate'
            problems.append(dict(gold=gold, stage=stage, candidate=any(matches(h, gold) for h in ranked)))
        outputs.append(dict(id=case['id'], supported=bool(case['gold']), accepted=accepted,
                            gold=problems, dense=[_candidate(c, s) for c, s in dense_hits],
                            sparse=[_candidate(c, s) for c, s in sparse_hits]))
    return outputs


def _candidate(chunk, score):
    return dict(id=chunk.id, source=chunk.source, page=chunk.page, score=score, text=chunk.text)


def semantic_probe(corpus, embedder, dev, k):
    tokenizer = embedder.model.tokenizer
    budget = embedder.model.max_seq_length - tokenizer.num_special_tokens_to_add(pair=False)
    results = []
    for constant, minimum, overlap in ((.30, 24, 12), (.45, 40, 24), (.60, 60, 32)):
        start = perf_counter()
        chunks = [chunk for page in corpus[0] for chunk in semantic_chunks(
            page, tokenizer, embedder, size=160, min_tokens=minimum,
            threshold=constant, overlap=overlap)]
        index = PersistentIndex.build(chunks, embedder, {})
        build = perf_counter() - start
        result = chunk_probe(index, dev, k)
        results.append(dict(**result, strategy='semantic', build_seconds=build, size=160,
                            threshold=constant, minimum=minimum, overlap=overlap,
                            over_budget=sum(c.token_count > budget for c in chunks)))
        print(f"semantic dev cap=160 c={constant}: recall={result['recall']:.3f}", flush=True)
    return results


def chunk_probe(index, dev, k):
    retriever = Retriever(index, mode='numpy')
    supported = [q for q in dev if q['gold']]
    rows = [metrics(retriever.search(q['question'], k, **q.get('filters', {})), q['gold'])
            for q in supported]
    gold = [g for q in supported for g in q['gold']]
    oracle = mean(any(matches(Result(c, 0), g) for c in index.chunks) for g in gold)
    lengths = [chunk.token_count for chunk in index.chunks]
    return dict(recall=mean(row['recall'] for row in rows), span_coverage=oracle,
                chunks=len(lengths), median_tokens=median(lengths), mean_tokens=mean(lengths))


def evaluate_profile(index, dense, sparse, dev, test, k, depth, constant, modes):
    gate = EvidenceGate(index)
    results = {}
    for mode in modes:
        retriever = Retriever(index, dense, mode, depth, constant, sparse)
        dev_rows = evaluate(retriever, gate, dev, k)
        selected = choose_threshold((r['score'], r['answerable']) for r in dev_rows)
        test_rows = evaluate(retriever, gate, test, k)
        test_summary = summarize(test_rows, selected.cutoff)
        settings = gate_settings(index, retriever, k)
        results[mode] = dict(calibration=dict(settings=settings, **asdict(selected)),
                             dev=summarize(dev_rows, selected.cutoff), test=test_summary,
                             dev_rows=dev_rows, test_rows=test_rows)
        print(f"{mode:7s} Hit={test_summary['hit']:.3f} Recall={test_summary['recall']:.3f} "
              f"MRR={test_summary['rr']:.3f} gate={selected.cutoff:.3f}", flush=True)
        if mode == 'hybrid':
            results[mode]['diagnostics'] = diagnose(index, dense, sparse, test, test_rows,
                                                     selected.cutoff, max(depth, k))
    return results


def read_questions(args):
    if (args.dev is None) != (args.test is None):
        raise ValueError('Supply both --dev and --test together')
    paths = [args.questions] if args.dev is None else [args.dev, args.test]
    inputs, files = [], {}
    for path in paths:
        raw = path.read_bytes()
        files[str(path)] = hashlib.sha256(raw).hexdigest()
        cases = json.loads(raw)
        if not isinstance(cases, list):
            raise ValueError(f'Expected a question array in {path}')
        if args.dev is not None:
            part = 'dev' if path == args.dev else 'test'
            for case in cases:
                if not isinstance(case, dict) or case.get('split', part) != part:
                    raise ValueError(f'Incorrect split in {path}')
                case.setdefault('split', part)
        inputs.extend(cases)
    return (*split_questions(inputs), files)


def negative_probe(path, index, dense, sparse, results, k, depth, constant):
    raw = path.read_bytes()
    cases = json.loads(raw)
    if (not isinstance(cases, list) or not cases
            or any(not isinstance(c, dict) or not c.get('id') or not c.get('question')
                   or c.get('gold') != [] for c in cases)
            or len({c['id'] for c in cases}) != len(cases)):
        raise ValueError('The negative probe requires unique IDs and empty gold lists')
    gate = EvidenceGate(index)
    modes = {}
    for mode, run in results.items():
        retriever = Retriever(index, dense, mode, depth, constant, sparse)
        cutoff = run['calibration']['cutoff']
        rows = evaluate(retriever, gate, cases, k)
        for row in rows:
            row['accepted'] = row['score'] is not None and row['score'] >= cutoff
        modes[mode] = dict(accepted=sum(row['accepted'] for row in rows), total=len(rows), rows=rows)
    return dict(sha256=hashlib.sha256(raw).hexdigest(), modes=modes)


def run(args):
    dev, test, files = read_questions(args)
    start = perf_counter()
    corpus = load_corpus(args.data, args.ocr, args.lang, args.ocr_dpi)
    parse_seconds = perf_counter() - start
    validate_questions(dev + test, corpus[0])
    start = perf_counter()
    embedder = Embedder()
    model_seconds = perf_counter() - start
    print(f'Frozen split: {len(dev)} development, {len(test)} held-out. Parsing: {parse_seconds:.2f} s.',
          flush=True)
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, check=False)
    report = dict(
        provenance=dict(question_files=files, dev_ids=fingerprint([q['id'] for q in dev]),
                        test_ids=fingerprint([q['id'] for q in test]), model=MODEL_NAME,
                        model_revision=MODEL_REVISION, python=platform.python_version(),
                        platform=platform.platform(), numpy=np.__version__, torch=version('torch'),
                        qdrant=version('qdrant-client'), git=head.stdout.strip() or None,
                        manifest=corpus[1], corpus_hash=fingerprint(corpus[1]), ocr=args.ocr,
                        lang=args.lang, dpi=args.ocr_dpi, parse_seconds=parse_seconds,
                        model_seconds=model_seconds, issues=corpus[2], seed=None, k=args.k),
        profiles={})
    control = prepare(args.data, corpus, embedder, artifacts=args.artifacts, ocr=args.ocr,
                      lang=args.lang, dpi=args.ocr_dpi, use_cache=not args.cold)
    selected_depth, selected_constant = args.depth, args.constant
    for profile in PROFILES if args.experiments else ('control',):
        prepared = control if profile == 'control' else prepare(
            args.data, corpus, embedder, profile=profile, artifacts=args.artifacts, ocr=args.ocr,
            lang=args.lang, dpi=args.ocr_dpi, use_cache=not args.cold)
        index = prepared.index
        sparse = BM25(index.chunks)
        start = perf_counter()
        with QdrantDense(index, args.db) as dense:
            info = dict(index_seconds=prepared.seconds, index_cached=prepared.cached,
                        qdrant_seconds=perf_counter() - start, chunks=len(index.chunks),
                        collection=dense.name, config=index.config, layout=prepared.layout_evidence,
                        tables=prepared.table_evidence, matrix_bytes=index.matrix.nbytes)
            report['profiles'][profile] = info
            print(f'{profile}: {len(index.chunks)} chunks', flush=True)
            if profile == 'control':
                if args.tune:
                    best, trials = tune(dense, sparse, dev, args.k)
                    selected_depth, selected_constant = best['depth'], best['constant']
                    report['dev_fusion_grid'] = trials
                checks = [(case['question'], case.get('filters', {})) for case in dev + test]
                checks.extend([
                    ('Quartz capacity', {'source': 'station-handover.docx', 'kind': 'docx', 'page': 1}),
                    ('violet seal', {'kind': 'pdf', 'page': 2}),
                    ('sensor', {'source': 'no-such-file.txt'}),
                ])
                info['exact_parity'] = exact_parity(index, dense, checks, args.k)
            info['strategies'] = evaluate_profile(index, dense, sparse, dev, test, args.k,
                                                   selected_depth, selected_constant,
                                                   MODES if profile == 'control' else ('hybrid',))
            if args.negative_probe is not None and profile == 'control':
                report['negative_probe'] = negative_probe(
                    args.negative_probe, index, dense, sparse, info['strategies'],
                    args.k, selected_depth, selected_constant)
    report['rrf'] = dict(depth=selected_depth, constant=selected_constant)
    if args.semantic_grid:
        token160 = prepare(args.data, corpus, embedder, size=160, overlap=24,
                           artifacts=args.artifacts, ocr=args.ocr, lang=args.lang,
                           dpi=args.ocr_dpi, use_cache=not args.cold)
        report['dev_chunk_probes'] = [
            dict(strategy='token', size=220, overlap=32, **chunk_probe(control.index, dev, args.k)),
            dict(strategy='token', size=160, overlap=24, **chunk_probe(token160.index, dev, args.k)),
            *semantic_probe(corpus, embedder, dev, args.k),
        ]
    write_json(args.out, report)
    manifest = {'profiles': {profile: {mode: entry['calibration'] for mode, entry in
                                       result['strategies'].items()}
                             for profile, result in report['profiles'].items()}}
    write_json(args.calibration_out, manifest)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as directory:
        staged = Path(directory) / path.name
        staged.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        staged.replace(path)
    print(f'Wrote {path}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--questions', type=Path, default=FROZEN_QUESTIONS)
    parser.add_argument('--dev', type=Path)
    parser.add_argument('--test', type=Path)
    parser.add_argument('--out', type=Path, default=ARTIFACTS / 'results.json')
    parser.add_argument('--calibration-out', type=Path, default=ARTIFACTS / 'calibration.json')
    parser.add_argument('--db', default=':memory:')
    parser.add_argument('--artifacts', type=Path, default=ARTIFACTS)
    parser.add_argument('--ocr', action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument('--lang', default='eng')
    parser.add_argument('--ocr-dpi', type=int, default=200)
    parser.add_argument('--k', type=int, default=3)
    parser.add_argument('--depth', type=int, default=20)
    parser.add_argument('--constant', type=float, default=60)
    parser.add_argument('--tune', action='store_true', help='Select RRF settings on dev only')
    parser.add_argument('--experiments', action='store_true', help='Measure the layout and table variants')
    parser.add_argument('--semantic-grid', action='store_true', help='Compare chunkers on dev only')
    parser.add_argument('--negative-probe', type=Path, help='Score separate unsupported examples')
    parser.add_argument('--cold', action='store_true', help='Bypass saved document embeddings')
    args = parser.parse_args()
    if min(args.k, args.depth, args.ocr_dpi) <= 0 or not 0 < args.constant < float('inf'):
        parser.error('Result count, candidate depth, OCR DPI and RRF constant must be positive')
    try:
        run(args)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f'Could not evaluate retrieval: {exc}\n')


if __name__ == '__main__':
    main()
