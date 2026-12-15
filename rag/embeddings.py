import numpy as np

MODEL_NAME = 'sentence-transformers/all-MiniLM-L6-v2'
MODEL_REVISION = '1110a243fdf4706b3f48f1d95db1a4f5529b4d41'


class Embedder:
    def __init__(self, name=MODEL_NAME, device='cpu', revision=None):
        from sentence_transformers import SentenceTransformer

        if name == MODEL_NAME and revision is None:
            revision = MODEL_REVISION
        self.model = SentenceTransformer(name, device=device, revision=revision)

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts or any(not t.strip() for t in texts):
            raise ValueError('Supply non-empty texts')
        vectors = self.model.encode(
            texts, batch_size=16, normalize_embeddings=True,
            convert_to_numpy=True, show_progress_bar=False)
        return np.asarray(vectors, dtype=np.float32)
