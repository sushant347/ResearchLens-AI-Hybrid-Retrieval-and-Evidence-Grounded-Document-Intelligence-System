"""Week 4 ablations. Calibrate on dev (--freeze), then run test once."""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import platform
from collections import Counter
from importlib.metadata import version
import subprocess
from time import perf_counter
from types import SimpleNamespace

import numpy as np

from app_v4 import offline_chunks
from evaluate_v2 import matches
from rag.v3.gate import EvidenceGate, choose_threshold as choose_cosine
from rag.v3.hybrid import Result
from rag.v3.sparse import BM25
from rag.v4.calibration import choose_threshold
from rag.v4.benchmark import validate
from rag.v4.citations import answer
from rag.v4.contracts import Config
from rag.v4.pipeline import Pipeline


def found(chunk, label):
    return matches(SimpleNamespace(chunk=chunk), label)


def score(hits, gold):
    covered = [any(found(h, g) for h in hits) for g in gold]
    first = next((i for i, h in enumerate(hits, 1) if any(found(h, g) for g in gold)), 0)
    return dict(hit=bool(first), recall=sum(covered) / len(gold),
                rr=1 / first if first else 0, complete=all(covered))


def evaluate(pipe, cases, detailed=True):
    rows = []
    by_id = {c.id: c for c in pipe.sparse.chunks}
    for case in cases:
        hits, v, trace = pipe.run(case['question'], **case.get('filters', {}))
        gold = case['required_evidence']
        m = score(hits, gold) if gold else {}
        grounded = False
        if gold and v.supported:
            spans = [SimpleNamespace(source=by_id[cid].source, page=by_id[cid].page, text=span)
                     for cid, span in zip(v.span_ids, v.spans) if cid in by_id]
            grounded = all(any(found(span, label) for span in spans) for label in gold)
        row = dict(id=case['id'], category=case.get('category', 'unspecified'), answerable=case['answerable'], **m,
                         support=v.score, accepted=v.supported, reason=v.reason,
                         sufficient=bool(gold) and m['complete'],
                         grounded=grounded, ms=trace['timing']['total_ms'], timing=trace['timing'])
        if detailed:
            row['trace'] = trace
            row['reference_ids'] = [g.get('evidence_id', str(i)) for i, g in enumerate(gold, 1)]
            row['selected_evidence'] = list(v.evidence_ids)
            if gold:
                groups = {
                    'sparse': trace['sparse'], 'dense': trace['dense'], 'union': trace['union'],
                    'fused': [i for i, _ in trace['fused']],
                    'pre_top_k': [i for i, _ in trace['fused'][:pipe.config.top_k]],
                }
                for label, ids in groups.items():
                    row[label + '_recall'] = score([by_id[i] for i in ids], gold)['recall']
                oracle = all(any(found(c, g) for c in by_id.values()) for g in gold)
                if not oracle:
                    row['failure_stage'] = 'chunking'
                elif row['union_recall'] < 1:
                    row['failure_stage'] = 'candidate'
                elif row['fused_recall'] < 1:
                    row['failure_stage'] = 'fusion'
                elif not m['complete']:
                    row['failure_stage'] = 'rerank_or_top_k'
                elif not grounded:
                    row['failure_stage'] = 'verification'
                else:
                    row['failure_stage'] = 'covered'
            else:
                row['failure_stage'] = 'unsupported_accepted' if v.supported else 'unsupported_rejected'
            row['answer_mode'] = answer(case['question'], hits, v)[1]
        rows.append(row)
    return rows


def summarize(rows):
    pos = [r for r in rows if r['answerable']]
    neg = [r for r in rows if not r['answerable']]
    mean = lambda key: round(float(np.mean([r[key] for r in pos])), 3) if pos else None
    result = dict(hit=mean('hit'), recall=mean('recall'), mrr=mean('rr'),
                false_accept=f"{sum(r['accepted'] for r in neg)}/{len(neg)}",
                false_reject=f"{sum(not r['accepted'] for r in pos)}/{len(pos)}",
                insufficient_accept=f"{sum(r['accepted'] and not r['grounded'] for r in pos)}/{len(pos)}",
                grounded_accept=f"{sum(r['grounded'] for r in pos)}/{len(pos)}",
                hit_count=sum(r['hit'] for r in pos), answerable=len(pos), unsupported=len(neg),
                p50_ms=round(float(np.median([r['ms'] for r in rows])), 2),
                p95_ms=round(float(np.percentile([r['ms'] for r in rows], 95)), 2))
    if rows and 'trace' in rows[0]:
        result.update({key: mean(key) for key in ('sparse_recall', 'dense_recall', 'union_recall',
                                                  'fused_recall', 'pre_top_k_recall')})
        result['failure_stages'] = dict(Counter(row['failure_stage'] for row in rows))
        result['stage_ms'] = {}
        for name in {key for row in rows for key in row['trace']['timing']}:
            values = [row['trace']['timing'][name] for row in rows if name in row['trace']['timing']]
            result['stage_ms'][name] = dict(p50=float(np.median(values)),
                                            p95=float(np.percentile(values, 95)), n=len(values))
    return result


def tune(cfg, sparse, dense, cases):
    """Dev only: depth and c at equal weights, then sparse weight."""
    cases = [c for c in cases if c['required_evidence']]

    def quality(config):
        pipe = Pipeline(config, sparse, dense)
        rows = [score(pipe.run(c['question'], gate=False, **c.get('filters', {}))[0],
                      c['required_evidence']) for c in cases]
        return tuple(float(np.mean([r[k] for r in rows])) for k in ('recall', 'rr'))

    base = replace(cfg, mode='hybrid', rerank=False, sparse_weight=.5)
    trials = [replace(base, depth=d, constant=c) for d in (5, 10, 20, 30) for c in (5, 10, 30, 60)]
    best = max(trials, key=quality)
    trials += [replace(best, sparse_weight=w) for w in (.7, .8, 1.0)]
    log = [dict(depth=t.depth, c=t.constant, weight=t.sparse_weight, recall_mrr=quality(t))
           for t in trials]
    return max(trials, key=quality), log


def cosine_gate(pipe, gate, cases, cutoff):
    """E6: the Week 3 cosine gate on the same ranking as the verifier."""
    rows = []
    for case in cases:
        hits, _, _ = pipe.run(case['question'], gate=False, **case.get('filters', {}))
        value = gate.score(case['question'], [Result(c, 0.) for c in hits])
        gold = case['required_evidence']
        rows.append((value, bool(gold) and score(hits, gold)['complete'], case['answerable']))
    if cutoff is None:
        cutoff = choose_cosine([(v, s) for v, s, _ in rows]).cutoff
    accept = [(v is not None and v >= cutoff, a) for v, _, a in rows]
    return cutoff, dict(false_accept=f"{sum(x for x, a in accept if not a)}/{sum(not a for _, a in accept)}",
                        false_reject=f"{sum(not x for x, a in accept if a)}/{sum(a for _, a in accept)}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--benchmark', type=Path, default=Path('data/eval/week04.json'))
    p.add_argument('--data', type=Path, default=Path('data/week04'))
    p.add_argument('--split', choices=('dev', 'test'), required=True)
    p.add_argument('--config', type=Path, default=Path('configs/week04_experimental.json'))
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--offline', action='store_true')
    p.add_argument('--freeze', action='store_true', help='calibrate threshold on dev')
    p.add_argument('--tune', action='store_true', help='fusion grid, dev only')
    p.add_argument('--repeats', type=int, default=5)
    a = p.parse_args()
    if a.tune and (a.split != 'dev' or not a.freeze or a.offline):
        p.error('--tune needs --split dev --freeze and real models')
    if a.freeze and a.split != 'dev':
        p.error('calibration is allowed on dev only')
    if a.repeats < 1:
        p.error('repeats must be positive')
    if a.freeze and a.config.resolve().parent == Path('configs').resolve():
        p.error('copy the experimental configuration to an artifact path before freezing')
    cfg = Config.load(a.config)
    if cfg.gate_profile != 'verifier':
        p.error('evaluation requires an experimental verifier configuration')
    parsed = json.loads(a.benchmark.read_text(encoding='utf-8'))
    cases = [c for c in parsed if c['split'] == a.split]
    if not cases:
        p.error('requested split is empty')
    if len({c['id'] for c in parsed}) != len(parsed):
        p.error('benchmark IDs must be unique')
    if any(bool(c['required_evidence']) != c['answerable'] for c in parsed):
        p.error('answerability disagrees with required evidence')
    if {c.get('family') for c in parsed if c['split'] == 'dev' and c.get('family')}.intersection(
            {c.get('family') for c in parsed if c['split'] == 'test' and c.get('family')}):
        p.error('document families overlap between development and test')
    if not a.freeze and a.split == 'test' and not a.offline and cfg.cosine_threshold is None:
        p.error('run --split dev --freeze with real models first')
    dense = reranker = None
    reranker_error = None
    start = perf_counter()
    if a.offline:
        from rag.v2.documents import load_corpus
        corpus = load_corpus(a.data, False)
        chunks = offline_chunks(a.data)
        runs = {'E0_bm25': replace(cfg, mode='sparse', rerank=False)}
    else:
        from rag.embeddings import Embedder
        from rag.v2.documents import load_corpus
        from rag.v3.dense import QdrantDense
        from rag.v3.pipeline import prepare
        from rag.v4.reranker import PairReranker
        corpus = load_corpus(a.data, True, 'eng', 200)
        index = prepare(a.data, corpus, Embedder()).index
        chunks, dense = index.chunks, QdrantDense(index)
        try:
            reranker = PairReranker.load(cfg.reranker_revision)
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            reranker_error = type(exc).__name__
            print(f'Reranker unavailable ({reranker_error}); reranked variants use retrieval-order fallback.')
        base = replace(cfg, rerank=False)
        runs = {'E0_bm25': replace(base, mode='sparse'), 'E1_dense': replace(base, mode='dense'),
                'E2_equal_rrf': replace(base, mode='hybrid', sparse_weight=.5),
                **{f'E3_weight_{w}': replace(base, mode='hybrid', sparse_weight=w) for w in (.7, .8)},
                'E4_bm25_rerank': replace(cfg, mode='sparse', rerank=True),
                'E5_rrf_rerank': replace(cfg, mode='hybrid', rerank=True),
                'E8_routed': replace(base, mode='auto')}
    cold_seconds = perf_counter() - start
    audit = validate(parsed, corpus[0])
    sparse = BM25(chunks)
    trials = None
    if a.tune:
        cfg, trials = tune(cfg, sparse, dense, cases)
        runs = {k: replace(v, depth=cfg.depth, constant=cfg.constant) for k, v in runs.items()}
        runs['E9_tuned'] = replace(cfg, rerank=False)
    if a.freeze:
        rows = evaluate(Pipeline(replace(cfg, mode='sparse' if a.offline else cfg.mode,
                                         threshold=0.), sparse, dense, reranker), cases, detailed=False)
        t = choose_threshold([(r['support'], r['sufficient']) for r in rows])
        if not np.isfinite(t):
            p.error('only a reject-all threshold is feasible; not freezing')
        cfg = replace(cfg, threshold=t)
        runs = {k: replace(v, threshold=t) for k, v in runs.items()}
        a.config.write_text(json.dumps(asdict(cfg), indent=2) + '\n')
    manifest = sorted({(c.source, c.sha256) for c in chunks})
    report = dict(trials=trials, machine=platform.platform(), repeats=a.repeats,
                  python=platform.python_version(), split=a.split, questions=len(cases), config=cfg.digest(),
                  benchmark_sha256=hashlib.sha256(a.benchmark.read_bytes()).hexdigest(),
                  threshold=cfg.threshold, offline=a.offline, runs={}, configuration=asdict(cfg),
                  corpus_manifest=manifest, corpus_sha256=hashlib.sha256(json.dumps(manifest).encode()).hexdigest(),
                  reranker_revision=reranker and reranker.revision,
                  reranker_load_seconds=reranker and reranker.load_seconds,
                  reranker_error=reranker_error,
                  cold_initialization_seconds=cold_seconds, generation='extractive',
                  generated_claim_validation_failures=None, dataset_audit=audit,
                  dependencies={name: version(name) for name in ('numpy', 'sentence-transformers', 'qdrant-client')},
                  git=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True,
                                              cwd=Path(__file__).resolve().parent).strip())
    for name, config in runs.items():
        pipe = Pipeline(config, sparse, dense, reranker)
        pipe.run(cases[0]['question'], **cases[0].get('filters', {}))
        rows = evaluate(pipe, cases)
        timed = [evaluate(pipe, cases, detailed=False) for _ in range(a.repeats - 1)]
        for i, row in enumerate(rows):
            row['ms'] = float(np.median([row['ms'], *(t[i]['ms'] for t in timed)]))
            for key in row['timing']:
                row['timing'][key] = float(np.median([row['timing'][key], *(
                    t[i]['timing'][key] for t in timed if key in t[i]['timing'])]))
        report['runs'][name] = dict(summary=summarize(rows), rows=rows,
                                    configuration=asdict(config),
                                    by_category={category: summarize([r for r in rows if r['category'] == category])
                                                 for category in sorted({r['category'] for r in rows})})
        print(name, report['runs'][name]['summary'])
    if dense:
        pipe = Pipeline(cfg, sparse, dense, reranker)
        cutoff, report['E6_cosine_gate'] = cosine_gate(pipe, EvidenceGate(index), cases,
                                                       None if a.freeze else cfg.cosine_threshold)
        report['E7_verifier'] = summarize(evaluate(pipe, cases))
        if a.freeze:
            cfg = replace(cfg, cosine_threshold=cutoff)
            a.config.write_text(json.dumps(asdict(cfg), indent=2) + '\n')
            report['frozen_config'] = cfg.digest()
        print('E6', report['E6_cosine_gate'], 'E7', report['E7_verifier'])
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, indent=2))
    if dense:
        dense.close()


if __name__ == '__main__':
    main()
