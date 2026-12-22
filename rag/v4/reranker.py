import math

MODEL = 'cross-encoder/ms-marco-MiniLM-L-6-v2'


class PairReranker:
    def __init__(self, model):
        self.model = model

    @classmethod
    def load(cls, revision=None):
        from sentence_transformers import CrossEncoder
        return cls(CrossEncoder(MODEL, device='cpu', revision=revision))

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
        return bool(tok and limit and len(tok(question, text, truncation=False)['input_ids']) > limit)
