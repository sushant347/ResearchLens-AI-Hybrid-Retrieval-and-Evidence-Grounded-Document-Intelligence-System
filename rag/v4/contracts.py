from dataclasses import asdict, dataclass
import hashlib
import json


@dataclass(frozen=True)
class Config:
    mode: str = 'hybrid'          # sparse | dense | hybrid | auto
    depth: int = 10
    constant: float = 10
    sparse_weight: float = .5
    top_k: int = 3
    rerank: bool = False
    threshold: float = .75
    reranker_revision: str | None = None
    cosine_threshold: float | None = None

    def __post_init__(self):
        if (self.mode not in ('sparse', 'dense', 'hybrid', 'auto') or self.depth < 1
                or self.top_k < 1 or self.constant <= 0 or not 0 <= self.sparse_weight <= 1):
            raise ValueError('invalid Week 4 configuration')

    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()
