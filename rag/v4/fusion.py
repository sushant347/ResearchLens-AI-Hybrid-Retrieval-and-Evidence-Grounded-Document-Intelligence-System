from collections import defaultdict
import math


def weighted_rrf(sparse, dense, *, sparse_weight=.5, c=10):
    """Rank-only fusion of two ID lists; a zero-weight branch adds nothing."""
    if not math.isfinite(sparse_weight) or not 0 <= sparse_weight <= 1 or not math.isfinite(c) or c <= 0:
        raise ValueError('invalid fusion parameters')
    scores = defaultdict(float)
    for ids, weight in ((sparse, sparse_weight), (dense, 1 - sparse_weight)):
        if weight:
            for rank, chunk_id in enumerate(dict.fromkeys(ids), 1):
                scores[chunk_id] += weight / (c + rank)
    return sorted(scores.items(), key=lambda p: (-p[1], str(p[0])))
