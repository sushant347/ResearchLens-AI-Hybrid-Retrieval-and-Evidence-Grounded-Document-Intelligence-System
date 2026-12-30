from dataclasses import asdict, dataclass
import hashlib
import json
import math
import re
from pathlib import Path


RERANKER_REVISION = '233902d25c440f23af6f7d6e94d2946bac0bee0a'


@dataclass(frozen=True)
class Config:
    mode: str = 'hybrid'          # sparse | dense | hybrid | auto
    depth: int = 10
    constant: float = 10
    sparse_weight: float = .5
    top_k: int = 3
    rerank: bool = False
    threshold: float = .75
    reranker_revision: str | None = RERANKER_REVISION
    cosine_threshold: float | None = None
    gate_profile: str = 'verifier'

    def __post_init__(self):
        if self.mode not in ('sparse', 'dense', 'hybrid', 'auto'):
            raise ValueError('invalid retrieval mode')
        for name in ('depth', 'top_k'):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f'{name} must be a positive integer')
        for name, low, high in (('constant', 0, None), ('sparse_weight', 0, 1),
                                ('threshold', 0, 1), ('cosine_threshold', -1, 1)):
            value = getattr(self, name)
            if name == 'cosine_threshold' and value is None:
                continue
            if (type(value) not in (int, float) or not math.isfinite(value)
                    or value < low or high is not None and value > high
                    or name == 'constant' and value == 0):
                raise ValueError(f'invalid {name}')
        if type(self.rerank) is not bool:
            raise ValueError('rerank must be boolean')
        if self.reranker_revision is None:
            object.__setattr__(self, 'reranker_revision', RERANKER_REVISION)
        if not isinstance(self.reranker_revision, str) or not re.fullmatch('[0-9a-f]{40}', self.reranker_revision):
            raise ValueError('reranker revision must be an immutable 40-character commit hash')
        if self.gate_profile not in ('cosine', 'verifier'):
            raise ValueError('invalid gate profile')
        if self.gate_profile == 'cosine' and self.cosine_threshold is None:
            raise ValueError('cosine profile requires a calibrated threshold')
        if self.gate_profile == 'cosine' and (self.mode != 'sparse' or self.rerank):
            raise ValueError('stable cosine profile supports BM25 retrieval only')

    @classmethod
    def load(cls, path):
        try:
            return cls(**json.loads(Path(path).read_text(encoding='utf-8')))
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError('invalid Week 4 configuration file') from exc

    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()
