"""Stable CLI adapter. The cosine cutoff is applied to the result set."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from rag.v2.store import fingerprint
from rag.v3.gate import EvidenceGate
from rag.v3.hybrid import Result
from rag.v3.sparse import BM25
from rag.v4.contracts import Config

PROFILE = Config.load(Path(__file__).resolve().parents[1] / "configs/week04.json")
NOTICE = "Ranked passages may be relevant without answering your question."


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Query(Input):
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=3, ge=1, le=20)
    source: str | None = None
    kind: Literal["pdf", "txt", "docx"] | None = None
    page: int | None = Field(default=None, ge=1, le=100)
    mode: Literal["stable"] = "stable"


class Search:
    def __init__(self, index):
        self.index = index
        self.sparse = BM25(index.chunks)
        self.gate = EvidenceGate(index)
        self.version = fingerprint(index.config)
        self.by_id = {c.id: c for c in index.chunks}

    def ranked(self, q: Query):
        rows = self.sparse.search(
            q.query, q.limit, source=q.source, kind=q.kind, page=q.page
        )
        score = self.gate.score(q.query, [Result(c, s) for c, s in rows])
        return rows, score, score is not None and score >= PROFILE.cosine_threshold

    def search(self, q: Query, documents):
        rows, score, passed = self.ranked(q)
        items = []
        if passed:
            for rank, (c, s) in enumerate(rows, 1):
                items.append(
                    {
                        "rank": rank,
                        "document_id": documents[c.source],
                        "filename": c.source,
                        "source_hash": c.sha256,
                        "kind": c.kind,
                        "page": c.page,
                        "page_kind": c.page_kind,
                        "chunk_id": c.id,
                        "passage": c.text,
                        "start": c.start,
                        "end": c.end,
                        "revision": self.version,
                        "bm25": s,
                        "query": q.query,
                        "profile": "stable-bm25-cosine",
                        "set_cosine": score,
                    }
                )
        return {
            "status": "ranked_passages" if items else "no_results_above_threshold",
            "results": items,
            "notice": NOTICE,
            "threshold": PROFILE.cosine_threshold,
            "set_cosine": score,
        }
