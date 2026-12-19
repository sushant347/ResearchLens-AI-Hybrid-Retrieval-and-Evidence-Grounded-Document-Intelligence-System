"""Validate saved collection structure before looking up any files."""

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .files import LIMIT, Problem
from .search import Query

Identifier = Annotated[str, Field(pattern="^[a-f0-9]{32}$")]
Digest = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class Document(Record):
    id: Identifier
    name: str = Field(min_length=1, max_length=140)
    sha256: Digest
    kind: Literal["pdf", "txt", "docx"]
    size: int = Field(gt=0, le=LIMIT)
    status: Literal["pending", "indexing", "ready", "failed"]
    updated: float
    warnings: list[str]
    pages: int | None
    cache: Digest | None = None
    parser: int | None = None


class Bookmark(Record):
    id: Identifier
    document_id: Identifier
    source_hash: Digest
    chunk_id: Digest
    revision: Digest
    filename: str
    kind: Literal["pdf", "txt", "docx"]
    passage: str
    query: str
    profile: Literal["stable-bm25-cosine"]
    rank: int
    page: int
    page_kind: Literal["physical", "logical"]
    start: int
    end: int
    bm25: float
    set_cosine: float
    filters: Query


class Manifest(Record):
    id: Identifier
    name: str = Field(min_length=1, max_length=80)
    status: Literal[
        "empty", "pending", "queued", "indexing", "ready", "partial", "failed"
    ]
    documents: list[Document] = Field(max_length=30)
    bookmarks: list[Bookmark] = Field(max_length=100)
    revision: Digest | None
    updated: float
    done: int = 0
    cached: bool = False
    seconds: float = 0
    error: str | None = None


def decode_metadata(raw):
    """Refuse ambiguous fields at every nesting level before schema validation."""

    def unique_object(pairs):
        fields = {}
        for key, value in pairs:
            if key in fields:
                raise Problem("Ambiguous metadata. A field appears more than once.")
            fields[key] = value
        return fields

    return json.loads(raw, object_pairs_hook=unique_object)


def check(data, folder):
    c = Manifest.model_validate(data)
    docs = {d.id: d for d in c.documents}
    if (
        c.id != folder
        or len(docs) != len(c.documents)
        or len({d.name.casefold() for d in c.documents}) != len(docs)
        or len({m.id for m in c.bookmarks}) != len(c.bookmarks)
    ):
        raise ValueError("Collection identity mismatch")
    for m in c.bookmarks:
        d = docs.get(m.document_id)
        if (
            not d
            or (m.filename, m.source_hash, m.kind) != (d.name, d.sha256, d.kind)
            or m.end - m.start != len(m.passage)
            or m.query != m.filters.query
        ):
            raise ValueError("Bookmark mismatch")
    return data
