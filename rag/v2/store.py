"""Persistent, validated NumPy indexes with metadata-filtered exact search."""

from dataclasses import asdict, dataclass
import hashlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from rag.retrieval import Encoder
from .chunks import RichChunk


SCHEMA = 1


@dataclass(frozen=True)
class RichHit:
    chunk: RichChunk
    score: float


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(',', ':')).encode('utf-8')


def fingerprint(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def storage_path(path) -> Path:
    path = Path(path)
    if os.name != 'nt':
        return path
    # Leave space for temporary subdirectories and files under each artifact.
    name = os.path.abspath(path)
    if len(name) < 215 or name.startswith('\\\\?\\'):
        return Path(name)
    prefix = '\\\\?\\UNC\\' if name.startswith('\\\\') else '\\\\?\\'
    return Path(prefix + (name[2:] if name.startswith('\\\\') else name))


class PersistentIndex:
    def __init__(self, chunks, matrix, embedder: Encoder, config):
        self.chunks = tuple(chunks)
        self.matrix = np.asarray(matrix, dtype=np.float32)
        self.embedder = embedder
        self.config = config
        if not self.chunks or self.matrix.ndim != 2:
            raise ValueError('Empty or invalid index')
        if self.matrix.shape[0] != len(self.chunks) or not self.matrix.shape[1]:
            raise ValueError('Matrix/chunk mismatch')
        if not np.isfinite(self.matrix).all():
            raise ValueError('Non-finite embeddings')
        if not np.allclose(np.linalg.norm(self.matrix, axis=1), 1, atol=1e-3):
            raise ValueError('Expected normalized vectors')
        if len({chunk.id for chunk in self.chunks}) != len(self.chunks):
            raise ValueError('Duplicate chunk IDs')
        dimension = config.get('dimension')
        if dimension is not None and dimension != self.matrix.shape[1]:
            raise ValueError('Embedding dimension mismatch')

    @classmethod
    def build(cls, chunks, embedder, config):
        chunks = tuple(chunks)
        if not chunks:
            raise ValueError('No chunks to index')
        return cls(chunks, embedder.encode([chunk.text for chunk in chunks]), embedder, config)

    def search(self, query, k=3, source=None, kind=None, page=None):
        if not query.strip() or k <= 0:
            raise ValueError('Supply a non-empty query and positive k')
        if source is None and kind is None and page is None:
            eligible = range(len(self.chunks))
            matrix = self.matrix
        else:
            eligible = [i for i, chunk in enumerate(self.chunks)
                        if (source is None or chunk.source == source)
                        and (kind is None or chunk.kind == kind)
                        and (page is None or chunk.page == page)]
            if not eligible:
                return []
            matrix = self.matrix[eligible]
        vector = self.embedder.encode([query])[0]
        if vector.shape != (self.matrix.shape[1],):
            raise ValueError('Query embedding dimension mismatch')
        scores = np.clip(matrix @ vector, -1, 1)
        order = np.argsort(-scores, kind='stable')[:k]
        return [RichHit(self.chunks[eligible[i]], float(scores[i])) for i in order]

    def save(self, root):
        root = storage_path(root)
        root.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix='.building-', dir=root.parent) as temporary:
            staging = Path(temporary) / 'index'
            staging.mkdir()
            records = canonical([asdict(chunk) for chunk in self.chunks])
            (staging / 'chunks.json').write_bytes(records)
            vectors = staging / 'vectors.npy'
            np.save(vectors, self.matrix, allow_pickle=False)
            with vectors.open('rb') as file:
                vector_hash = hashlib.file_digest(file, 'sha256').hexdigest()
            meta = {'schema': SCHEMA, 'config': self.config,
                    'chunks_sha256': hashlib.sha256(records).hexdigest(),
                    'vectors_sha256': vector_hash}
            (staging / 'meta.json').write_bytes(canonical(meta))
            try:
                staging.rename(root)
            except OSError as exc:
                if root.exists():
                    raise FileExistsError(root) from exc
                raise

    @classmethod
    def load(cls, root, embedder, expected_config):
        root = storage_path(root)
        try:
            meta = json.loads((root / 'meta.json').read_bytes())
            if meta['schema'] != SCHEMA or meta['config'] != expected_config:
                raise ValueError('Stale or incompatible index')
            records = (root / 'chunks.json').read_bytes()
            vectors = (root / 'vectors.npy').read_bytes()
            if hashlib.sha256(records).hexdigest() != meta['chunks_sha256']:
                raise ValueError('Chunk checksum mismatch')
            if hashlib.sha256(vectors).hexdigest() != meta['vectors_sha256']:
                raise ValueError('Vector checksum mismatch')
            matrix = np.load(io.BytesIO(vectors), allow_pickle=False)
            if not isinstance(matrix, np.ndarray) or matrix.dtype != np.float32:
                raise ValueError('Expected a float32 NumPy matrix')
            return cls([RichChunk(**item) for item in json.loads(records)], matrix,
                       embedder, expected_config)
        except (KeyError, TypeError, EOFError) as exc:
            raise ValueError(f'Malformed index at {root}') from exc
