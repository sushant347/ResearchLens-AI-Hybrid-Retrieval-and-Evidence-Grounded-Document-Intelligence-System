import os
from pathlib import Path

import pytest

from product.api import route
from product.evidence import Workspace
from product.files import Problem
from rag.embeddings import Embedder


@pytest.mark.skipif(not os.environ.get("WEEK05_REAL"), reason="uses cached MiniLM")
def test_index_citations_and_recovery(tmp_path):
    model = Embedder()
    w = Workspace(tmp_path, model)
    c = w.create("Lab")
    other = w.create("Other")
    base = "/api/collections/" + c["id"]

    def post(endpoint, body):
        return route(w, "POST", base + "/" + endpoint, body)

    with pytest.raises(Problem, match="Index"):
        post("search", {"query": "relay"})
    docs = []
    for name in ("lumen.txt", "echo.pdf", "northwind.docx"):
        docs.append(w.upload(c, name, (Path("data/week08_dev") / name).read_bytes()))
    bad = w.upload(c, "broken.pdf", b"%PDF-1.7 bad %%EOF")
    w.queue(c).result()
    assert c["status"] == "partial" and bad["status"] == "failed"
    w.drop(c, bad["id"])
    w.queue(c).result()
    assert c["status"] == "ready"
    for d, q in zip(
        docs,
        [
            "Who owns the Lumen relay?",
            "Who owns the Echo pump?",
            "Who installed the Northwind relay?",
        ],
        strict=True,
    ):
        query = {"query": q, "page": 1, "source": d["name"], "kind": d["kind"]}
        result = post("search", query)
        assert result["status"] == "ranked_passages" and "answer" not in result
        hit = result["results"][0]
        loc = {k: hit[k] for k in ("document_id", "revision", "chunk_id")}
        assert post("context", loc)["quote"] == hit["passage"]
        assert hit["page_kind"] == ("physical" if d["kind"] == "pdf" else "logical")
        with pytest.raises(Problem):
            post("context", {**loc, "revision": "old"})
        with pytest.raises(Problem):
            route(
                w,
                "GET",
                "/api/collections/" + other["id"] + "/documents/" + d["id"] + "/file",
                {},
            )
        mark = post("bookmarks", {**loc, "search": query})
        assert post("export", {"ids": [mark["id"]]})["citations"] == [mark]
    assert (
        post("search", {"query": "xyznonexistent"})["status"]
        == "no_results_above_threshold"
    )
    w.worker.shutdown()
    w = Workspace(tmp_path, model)
    w.worker.shutdown()
    c = w.get(c["id"])
    assert c["cached"] and len(c["bookmarks"]) == 3
    assert post("context", loc)["quote"] == hit["passage"]
    from product.files import tree_path

    vectors = next(tree_path(w.folder(c) / "indexes").glob("*/vectors.npy"))
    vectors.write_bytes(b"damaged")
    w = Workspace(tmp_path, model)
    w.worker.shutdown()
    c = w.get(c["id"])
    assert not c["cached"] and c["status"] == "ready"
    (w.folder(c) / d["id"]).write_bytes(b"changed")
    with pytest.raises(Problem, match="changed"):
        post("context", loc)
    with pytest.raises(Problem):
        post("export", {"ids": [mark["id"]]})
    w.drop(c, d["id"])
    assert len(c["bookmarks"]) == 2 and not (w.folder(c) / "indexes").exists()
    with pytest.raises(Problem):
        post("search", query)
    w.remove(c)
    assert not w.folder(c).exists()
