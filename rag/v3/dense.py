"""Qdrant local exact search backed by the existing Week 2 embedding matrix."""

import hashlib
import math
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import numpy as np
from qdrant_client import QdrantClient, models

from rag.v2.store import canonical, storage_path


TIE_TOLERANCE = 1e-6
BATCH_SIZE = 128


class QdrantDense:
    def __init__(self, index, path=':memory:'):
        self.index = index
        self.matrix = np.ascontiguousarray(index.matrix, dtype='<f4')
        if (self.matrix.ndim != 2 or self.matrix.shape[0] != len(index.chunks)
                or not self.matrix.shape[0] or not self.matrix.shape[1]
                or not np.isfinite(self.matrix).all()
                or not np.allclose(np.linalg.norm(self.matrix, axis=1), 1, atol=1e-3)
                or len({c.id for c in index.chunks}) != len(index.chunks)):
            raise ValueError('Qdrant requires unique chunks and aligned, normalized vectors')
        self.records = {}
        for i, chunk in enumerate(index.chunks):
            point_id = str(uuid5(NAMESPACE_URL, 'researchlens:' + chunk.id))
            payload = dict(chunk_id=chunk.id, source=chunk.source, kind=chunk.kind, page=chunk.page)
            self.records[point_id] = (i, payload)
        digest = hashlib.sha256(canonical({'shape': self.matrix.shape, 'points': self.records}))
        digest.update(memoryview(self.matrix))
        self.name = 'researchlens_' + digest.hexdigest()
        if path == ':memory:':
            self.client = QdrantClient(':memory:')
        else:
            # Account for the longer collection path the local client will create.
            database = storage_path(Path(path) / 'collection' / self.name).parents[1]
            database.mkdir(parents=True, exist_ok=True)
            self.client = QdrantClient(path=str(database))
        try:
            if not self._verified():
                if self.client.collection_exists(self.name):
                    self.client.delete_collection(self.name)
                self._populate()
                if not self._verified():
                    raise RuntimeError('Qdrant collection failed the migration integrity check')
        except Exception:
            self.client.close()
            raise

    def _verified(self):
        if not self.client.collection_exists(self.name):
            return False
        config = self.client.get_collection(self.name).config.params.vectors
        if (not isinstance(config, models.VectorParams) or config.distance != models.Distance.COSINE
                or config.size != self.matrix.shape[1]
                or self.client.count(self.name, exact=True).count != len(self.records)):
            return False
        seen = set()
        offset = None
        while True:
            points, offset = self.client.scroll(self.name, offset=offset, limit=BATCH_SIZE,
                                                with_payload=True, with_vectors=True)
            for point in points:
                point_id = str(point.id)
                record = self.records.get(point_id)
                if (record is None or point_id in seen or point.payload != record[1]
                        or not isinstance(point.vector, list)
                        or not np.allclose(point.vector, self.matrix[record[0]], atol=2e-5)):
                    return False
                seen.add(point_id)
            if offset is None:
                return seen == self.records.keys()

    def _populate(self):
        self.client.create_collection(
            self.name, vectors_config=models.VectorParams(size=self.matrix.shape[1],
                                                          distance=models.Distance.COSINE))
        points = []
        for point_id, (i, payload) in self.records.items():
            points.append(models.PointStruct(id=point_id, payload=payload,
                                             vector=self.matrix[i].tolist()))
            if len(points) == BATCH_SIZE:
                self.client.upsert(self.name, points, wait=True)
                points = []
        if points:
            self.client.upsert(self.name, points, wait=True)

    def search(self, query, k=10, source=None, kind=None, page=None):
        if not query.strip() or k <= 0:
            raise ValueError('Require a question and positive result count')
        vector = np.asarray(self.index.embedder.encode([query])[0], dtype=np.float32)
        if vector.shape != (self.matrix.shape[1],) or not np.isfinite(vector).all():
            raise ValueError('Invalid query embedding or vector dimension')
        conditions = [models.FieldCondition(key=key, match=models.MatchValue(value=value))
                      for key, value in (('source', source), ('kind', kind), ('page', page))
                      if value is not None]
        query_filter = models.Filter(must=conditions) if conditions else None

        def read(limit):
            # Embedded Qdrant uses exact search by construction.
            return self.client.query_points(self.name, query=vector.tolist(), limit=limit,
                                            query_filter=query_filter, with_payload=False).points

        points = read(min(k + 1, len(self.records)))
        if len(points) > k and math.isclose(points[k - 1].score, points[k].score,
                                            rel_tol=0, abs_tol=TIE_TOLERANCE):
            points = read(len(self.records))
        ranked = [(self.records[str(point.id)][0], float(np.clip(point.score, -1, 1)))
                  for point in points]
        ranked.sort(key=lambda row: (-row[1], row[0]))
        return [(self.index.chunks[i], score) for i, score in ranked[:k]]

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
