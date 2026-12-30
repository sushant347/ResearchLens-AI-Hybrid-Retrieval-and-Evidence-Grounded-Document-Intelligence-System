"""A readable quote alone cannot validate a recovered citation."""

from types import SimpleNamespace

import pytest

from product.evidence import Selection, Workspace
from product.files import Problem
from product.manifest import check


def test_export_rechecks_recovered_locator(tmp_path):
    w = Workspace(tmp_path)
    w.worker.shutdown()
    c = w.create("pilot")
    d = w.upload(c, "notes.txt", b"Some text")
    chunk = SimpleNamespace(
        source=d["name"],
        sha256=d["sha256"],
        page=1,
        start=0,
        end=9,
        text="Some text",
        page_kind="logical",
        kind="txt",
    )
    c["revision"] = "a" * 64
    key = "b" * 64
    w.loaded[c["id"]] = (
        SimpleNamespace(version=c["revision"], by_id={key: chunk}),
        {("notes.txt", 1): chunk.text},
    )
    mark = {
        "id": "e" * 32,
        "document_id": d["id"],
        "chunk_id": key,
        "revision": c["revision"],
        "filename": d["name"],
        "source_hash": d["sha256"],
        "kind": "txt",
        "page": 1,
        "page_kind": "logical",
        "start": 0,
        "end": 9,
        "passage": chunk.text,
        "rank": 1,
        "query": "text",
        "filters": {"query": "text"},
        "bm25": 1.0,
        "set_cosine": 0.9,
        "profile": "stable-bm25-cosine",
    }
    c["bookmarks"] = [mark]
    selected = Selection(ids=[mark["id"]])
    assert w.export(c, selected)["citations"] == [mark]
    for changes in ({"page": 2}, {"start": 1, "end": 10}, {"page_kind": "physical"}):
        c["bookmarks"] = [{**mark, **changes}]
        check(c, c["id"])
        with pytest.raises(Problem, match="Stale saved"):
            w.export(c, selected)
