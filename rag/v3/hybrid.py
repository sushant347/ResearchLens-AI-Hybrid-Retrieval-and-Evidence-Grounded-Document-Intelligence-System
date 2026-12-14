"""Retrieval modes and reciprocal rank fusion."""

from dataclasses import dataclass
import math

from rag.v2.chunks import RichChunk
from .sparse import BM25


MODES = ('numpy', 'dense', 'sparse', 'hybrid')


@dataclass(frozen=True)
class Result:
    chunk: RichChunk
    score: float
    dense_score: float | None = None
    sparse_score: float | None = None
    dense_rank: int | None = None
    sparse_rank: int | None = None


def fuse(dense, sparse, limit=3, constant=60, weights=(1.0, 1.0)):
    if (limit <= 0 or not math.isfinite(constant) or constant <= 0 or len(weights) != 2
            or any(not math.isfinite(w) or w <= 0 for w in weights)):
        raise ValueError('Invalid fusion settings')
    records = {}
    for branch, ranking in enumerate((dense, sparse)):
        seen = set()
        for rank, (chunk, score) in enumerate(ranking, 1):
            if chunk.id in seen:
                continue
            seen.add(chunk.id)
            fields = records.setdefault(chunk.id, [chunk, 0., None, None, None, None])
            fields[1] += weights[branch] / (constant + rank)
            fields[2 + branch] = score
            fields[4 + branch] = rank
    order = sorted(records.values(), key=lambda row: (-row[1], row[0].id))
    return [Result(*row) for row in order[:limit]]


class Retriever:
    def __init__(self, index, dense=None, mode='hybrid', depth=20, constant=60, sparse=None):
        if mode not in MODES or depth <= 0 or not math.isfinite(constant) or constant <= 0:
            raise ValueError('Invalid retriever settings')
        if mode in {'dense', 'hybrid'} and dense is None:
            raise ValueError(f'{mode} mode requires a Qdrant dense index')
        self.index = index
        self.dense = dense
        self.mode = mode
        self.depth = depth
        self.constant = constant
        self.sparse = sparse
        if mode in {'sparse', 'hybrid'} and self.sparse is None:
            self.sparse = BM25(index.chunks)

    def search(self, query, k=3, source=None, kind=None, page=None):
        if not query.strip() or k <= 0:
            raise ValueError('Require a question and positive result count')
        filters = dict(source=source, kind=kind, page=page)
        if self.mode == 'numpy':
            return [Result(hit.chunk, hit.score, dense_score=hit.score, dense_rank=i)
                    for i, hit in enumerate(self.index.search(query, k, **filters), 1)]
        if self.mode == 'dense':
            return [Result(chunk, score, dense_score=score, dense_rank=i)
                    for i, (chunk, score) in enumerate(self.dense.search(query, k, **filters), 1)]
        if self.mode == 'sparse':
            return [Result(chunk, score, sparse_score=score, sparse_rank=i)
                    for i, (chunk, score) in enumerate(self.sparse.search(query, k, **filters), 1)]
        depth = max(k, self.depth)
        return fuse(self.dense.search(query, depth, **filters),
                    self.sparse.search(query, depth, **filters), k, self.constant)
