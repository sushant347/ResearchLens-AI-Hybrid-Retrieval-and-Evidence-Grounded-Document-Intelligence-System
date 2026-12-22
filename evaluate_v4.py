"""Week 4 ablations. Calibrate on dev (--freeze), then run test once."""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import platform
from types import SimpleNamespace

import numpy as np

from app_v4 import offline_chunks
from evaluate_v2 import matches
from rag.v3.gate import EvidenceGate, choose_threshold as choose_cosine
from rag.v3.hybrid import Result
from rag.v3.sparse import BM25
from rag.v4.calibration import choose_threshold
from rag.v4.contracts import Config
from rag.v4.pipeline import Pipeline


def found(chunk, label):
    return matches(SimpleNamespace(chunk=chunk), label)


def score(hits, gold):
    covered = [any(found(h, g) for h in hits) for g in gold]
    first = next((i for i, h in enumerate(hits, 1) if any(found(h, g) for g in gold)), 0)
    return dict(hit=bool(first), recall=sum(covered) / len(gold),
                rr=1 / first if first else 0, complete=all(covered))


def evaluate(pipe, cases):
    rows = []
    for case in cases:
        hits, v, trace = pipe.run(case['question'], **case.get('filters', {}))
        gold = case['required_evidence']
        m = score(hits, gold) if gold else {}
        rows.append(dict(id=case['id'], answerable=case['answerable'], **m,
                         support=v.score, accepted=v.supported, reason=v.reason,
                         sufficient=bool(gold) and m['complete'],
                         ms=sum(trace['timing'].values())))
    return rows


def summarize(rows):
    pos = [r for r in rows if r['answerable']]
    neg = [r for r in rows if not r['answerable']]
    mean = lambda key: round(float(np.mean([r[key] for r in pos])), 3)
    return dict(hit=mean('hit'), recall=mean('recall'), mrr=mean('rr'),
                false_accept=f"{sum(r['accepted'] for r in neg)}/{len(neg)}",
                false_reject=f"{sum(not r['accepted'] for r in pos)}/{len(pos)}",
                p50_ms=round(float(np.median([r['ms'] for r in rows])), 2),
                p95_ms=round(float(np.percentile([r['ms'] for r in rows], 95)), 2))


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
    p.add_argument('--config', type=Path, default=Path('configs/week04.json'))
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
    cfg = Config(**json.loads(a.config.read_text()))
    cases = [c for c in json.loads(a.benchmark.read_text()) if c['split'] == a.split]
    if not a.freeze and a.split == 'test' and not a.offline and cfg.cosine_threshold is None:
        p.error('run --split dev --freeze with real models first')
    dense = reranker = None
    if a.offline:
        chunks = offline_chunks(a.data)
        runs = {'E0_bm25': replace(cfg, mode='sparse', rerank=False)}
    else:
        from rag.embeddings import Embedder
        from rag.v2.documents import load_corpus
        from rag.v3.dense import QdrantDense
        from rag.v3.pipeline import prepare
        from rag.v4.reranker import PairReranker
        index = prepare(a.data, load_corpus(a.data, True, 'eng', 200), Embedder()).index
        chunks, dense = index.chunks, QdrantDense(index)
        reranker = PairReranker.load(cfg.reranker_revision)
        base = replace(cfg, rerank=False)
        runs = {'E0_bm25': replace(base, mode='sparse'), 'E1_dense': replace(base, mode='dense'),
                'E2_equal_rrf': replace(base, mode='hybrid', sparse_weight=.5),
                **{f'E3_weight_{w}': replace(base, mode='hybrid', sparse_weight=w) for w in (.7, .8)},
                'E4_bm25_rerank': replace(cfg, mode='sparse', rerank=True),
                'E5_rrf_rerank': replace(cfg, mode='hybrid', rerank=True),
                'E8_routed': replace(base, mode='auto')}
    sparse = BM25(chunks)
    trials = None
    if a.tune:
        cfg, trials = tune(cfg, sparse, dense, cases)
        runs = {k: replace(v, depth=cfg.depth, constant=cfg.constant) for k, v in runs.items()}
        runs['E9_tuned'] = replace(cfg, rerank=False)
    if a.freeze:
        rows = evaluate(Pipeline(replace(cfg, mode='sparse' if a.offline else cfg.mode,
                                         threshold=0.), sparse, dense, reranker), cases)
        t = choose_threshold([(r['support'], r['sufficient']) for r in rows])
        if not np.isfinite(t):
            p.error('only a reject-all threshold is feasible; not freezing')
        cfg = replace(cfg, threshold=t)
        runs = {k: replace(v, threshold=t) for k, v in runs.items()}
        a.config.write_text(json.dumps(asdict(cfg), indent=2) + '\n')
    report = dict(trials=trials, machine=platform.platform(), repeats=a.repeats,
                  python=platform.python_version(), split=a.split, questions=len(cases), config=cfg.digest(),
                  benchmark_sha256=hashlib.sha256(a.benchmark.read_bytes()).hexdigest(),
                  threshold=cfg.threshold, offline=a.offline, runs={})
    for name, config in runs.items():
        pipe = Pipeline(config, sparse, dense, reranker)
        rows = evaluate(pipe, cases)
        timed = [evaluate(pipe, cases) for _ in range(a.repeats - 1)]
        for i, row in enumerate(rows):
            row['ms'] = float(np.median([row['ms'], *(t[i]['ms'] for t in timed)]))
        report['runs'][name] = dict(summary=summarize(rows), rows=rows)
        print(name, report['runs'][name]['summary'])
    if dense:
        pipe = Pipeline(cfg, sparse, dense, reranker)
        cutoff, report['E6_cosine_gate'] = cosine_gate(pipe, EvidenceGate(index), cases,
                                                       None if a.freeze else cfg.cosine_threshold)
        report['E7_verifier'] = summarize(evaluate(pipe, cases))
        if a.freeze:
            cfg = replace(cfg, cosine_threshold=cutoff)
            a.config.write_text(json.dumps(asdict(cfg), indent=2) + '\n')
        print('E6', report['E6_cosine_gate'], 'E7', report['E7_verifier'])
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, indent=2))
    if dense:
        dense.close()


if __name__ == '__main__':
    main()
