import math
from time import perf_counter

from .contracts import RERANKER_REVISION

MODEL = 'cross-encoder/ms-marco-MiniLM-L-6-v2'


class PairReranker:
    def __init__(self, model, revision=None, load_seconds=None):
        self.model = model
        self.revision = revision
        self.load_seconds = load_seconds

    @classmethod
    def load(cls, revision=None):
        from sentence_transformers import CrossEncoder
        revision = revision or RERANKER_REVISION
        start = perf_counter()
        model = CrossEncoder(MODEL, device='cpu', revision=revision)
        return cls(model, revision, perf_counter() - start)

    def rank(self, question, candidates):
        """candidates: (stable_id, text) pairs; returns (id, score) best first."""
        if not candidates:
            return []
        scores = self.model.predict([(question, t) for _, t in candidates],
                                    batch_size=8, show_progress_bar=False)
        if len(scores) != len(candidates):
            raise ValueError('reranker output count mismatch')
        ranked = [(cid, float(s)) for (cid, _), s in zip(candidates, scores)]
        if not all(math.isfinite(s) for _, s in ranked):
            raise ValueError('nonfinite reranker score')
        return sorted(ranked, key=lambda p: (-p[1], str(p[0])))

    def truncated(self, question, text):
        tok = getattr(self.model, 'tokenizer', None)
        limit = getattr(self.model, 'max_length', None) or getattr(tok, 'model_max_length', None)
        if not tok or not limit:
            return None
        return len(tok(question, text, truncation=False)['input_ids']) > limit
