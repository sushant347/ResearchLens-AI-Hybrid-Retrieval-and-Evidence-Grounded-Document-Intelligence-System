from dataclasses import dataclass
from typing import Protocol

import numpy as np

from .chunking import Chunk


class Encoder(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray: ...


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float


class VectorIndex:
    def __init__(self, chunks: list[Chunk], embedder: Encoder):
        if not chunks:
            raise ValueError('Cannot index an empty corpus')
        self.chunks = list(chunks)
        self.embedder = embedder
        self.matrix = embedder.encode([c.text for c in chunks])

    def search(self, query: str, k: int = 3) -> list[Hit]:
        if k <= 0 or not query.strip():
            raise ValueError('Positive k and non-empty query required')
        q = self.embedder.encode([query])[0]
        # Dot products of unit vectors can drift just outside [-1, 1].
        scores = np.clip(self.matrix @ q, -1.0, 1.0)
        order = np.argsort(-scores, kind='stable')[:k]
        return [Hit(self.chunks[i], float(scores[i])) for i in order]
