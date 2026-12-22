from time import perf_counter

from .evidence import verify
from .fusion import weighted_rrf
from .query_analysis import analyze, route


class Pipeline:
    def __init__(self, config, sparse, dense=None, reranker=None):
        if config.mode != 'sparse' and dense is None:
            raise ValueError(f'{config.mode} mode requires a dense index')
        self.config, self.sparse, self.dense, self.reranker = config, sparse, dense, reranker

    def run(self, question, gate=True, **filters):
        cfg, timing, start = self.config, {}, perf_counter()
        depth = max(cfg.depth, cfg.top_k)
        mark = perf_counter()
        prefetched = self.sparse.search(question, depth, **filters) if cfg.mode == 'auto' else None
        prefetch_ms = (perf_counter() - mark) * 1000 if prefetched is not None else 0.
        features = analyze(question, prefetched[0][0].text if prefetched else None)
        weight, why = {'sparse': (1., 'fixed'), 'dense': (0., 'fixed'),
                       'hybrid': (cfg.sparse_weight, 'fixed')}.get(cfg.mode) or route(question, features=features)
        chunks, ranked_ids, branches = {}, [], []
        for branch, (engine, used) in enumerate(((self.sparse, weight > 0), (self.dense, weight < 1))):
            mark = perf_counter()
            rows = (prefetched if branch == 0 and prefetched is not None else
                    engine.search(question, depth, **filters)) if used else []
            chunks.update({c.id: c for c, _ in rows})
            ranked_ids.append([c.id for c, _ in rows])
            branches.append([dict(id=c.id, source=c.source, page=c.page, start=c.start, end=c.end,
                                  score=s, rank=i) for i, (c, s) in enumerate(rows, 1)])
            timing['sparse_ms' if branch == 0 else 'dense_ms'] = (
                (perf_counter() - mark) * 1000 + (prefetch_ms if branch == 0 else 0.))
        mark = perf_counter()
        fused = weighted_rrf(*ranked_ids, sparse_weight=weight, c=cfg.constant)[:depth]
        timing['fusion_ms'] = (perf_counter() - mark) * 1000
        ranked, fallback = fused, None
        truncation = {}
        timing['retrieval_ms'] = (perf_counter() - start) * 1000
        if cfg.rerank:
            mark = perf_counter()
            try:
                if self.reranker is None:
                    raise ValueError('reranker unavailable')
                truncation = {i: self.reranker.truncated(question, chunks[i].text) for i, _ in fused}
                if any(truncation.values()):
                    raise ValueError('reranker input exceeds tokenizer budget')
                ranked = self.reranker.rank(question, [(i, chunks[i].text) for i, _ in fused])
            except (OSError, ValueError, RuntimeError) as exc:
                fallback = str(exc)  # keep the fused order, never invent scores
            timing['rerank_ms'] = (perf_counter() - mark) * 1000
        hits = [chunks[i] for i, _ in ranked[:cfg.top_k]]
        verdict = None
        if gate:
            mark = perf_counter()
            verdict = verify(question, [(c.id, c.text) for c in hits], cfg.threshold)
            timing['verify_ms'] = (perf_counter() - mark) * 1000
        timing['total_ms'] = (perf_counter() - start) * 1000
        trace = dict(config=cfg.digest(), route=why, features=features, sparse_weight=weight, filters=filters,
                     sparse=ranked_ids[0], dense=ranked_ids[1], fused=fused,
                     branches=dict(sparse=branches[0], dense=branches[1]), candidate_depth=depth,
                     union=list(dict.fromkeys(ranked_ids[0] + ranked_ids[1])),
                     reranked=ranked if cfg.rerank else None, fallback=fallback,
                     truncation=truncation,
                     reason=verdict and verdict.reason,
                     evidence_ids=verdict and verdict.evidence_ids,
                     selected=[c.id for c in hits], timing=timing)
        return hits, verdict, trace
