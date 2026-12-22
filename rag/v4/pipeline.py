from time import perf_counter

from .evidence import verify
from .fusion import weighted_rrf
from .query_analysis import route


class Pipeline:
    def __init__(self, config, sparse, dense=None, reranker=None):
        if config.mode != 'sparse' and dense is None:
            raise ValueError(f'{config.mode} mode requires a dense index')
        self.config, self.sparse, self.dense, self.reranker = config, sparse, dense, reranker

    def run(self, question, gate=True, **filters):
        cfg, timing, start = self.config, {}, perf_counter()
        weight, why = {'sparse': (1., 'fixed'), 'dense': (0., 'fixed'),
                       'hybrid': (cfg.sparse_weight, 'fixed')}.get(cfg.mode) or route(question)
        depth, chunks, ranked_ids = max(cfg.depth, cfg.top_k), {}, []
        for engine, used in ((self.sparse, weight > 0), (self.dense, weight < 1)):
            rows = engine.search(question, depth, **filters) if used else []
            chunks.update({c.id: c for c, _ in rows})
            ranked_ids.append([c.id for c, _ in rows])
        fused = weighted_rrf(*ranked_ids, sparse_weight=weight, c=cfg.constant)[:depth]
        ranked, fallback = fused, None
        timing['retrieval_ms'] = (perf_counter() - start) * 1000
        if cfg.rerank:
            mark = perf_counter()
            try:
                if self.reranker is None:
                    raise ValueError('reranker unavailable')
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
        trace = dict(config=cfg.digest(), route=why, sparse_weight=weight, filters=filters,
                     sparse=ranked_ids[0], dense=ranked_ids[1], fused=fused,
                     reranked=ranked if cfg.rerank else None, fallback=fallback,
                     reason=verdict and verdict.reason,
                     evidence_ids=verdict and verdict.evidence_ids, timing=timing)
        return hits, verdict, trace
