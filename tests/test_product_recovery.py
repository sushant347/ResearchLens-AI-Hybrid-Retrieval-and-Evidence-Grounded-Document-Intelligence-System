import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from zipfile import ZipFile

import pytest

from product.backup import backup, restore
from product.evidence import Query, Save, Selection, Workspace
from product.files import Problem
from product.library import Library


def test_corrupt_manifest_isolated(tmp_path):
    w = Library(tmp_path)
    c = w.create("damaged")
    good = w.create("good")
    path = w.folder(c) / "collection.json"
    for raw in ["{", json.dumps({**c, "documents": [{"id": "../other"}]})]:
        path.write_text(raw)
        reopened = Library(tmp_path)
        assert reopened.unavailable == [c["id"]]
        assert reopened.get(good["id"]) == good
        assert path.read_text() == raw


def test_interrupt_and_cancel(tmp_path):
    w = Workspace(tmp_path)
    c = w.create("queued")
    w.upload(c, "q.txt", b"first source")
    gate = Event()
    w.worker.submit(gate.wait, 5)
    job = w.queue(c)
    with pytest.raises(Problem):
        w.queue(c)
    w.cancel(c)
    gate.set()
    job.result()
    w.worker.shutdown()
    assert c["status"] == "failed" and "stopped" in c["error"]
    assert (w.folder(c) / c["documents"][0]["id"]).exists()


@pytest.mark.skipif(not os.getenv("WEEK05_REAL"), reason="requires cached encoder")
def test_restore_and_interrupted_restart():
    with TemporaryDirectory(dir=".") as tmp:
        root = Path(tmp).absolute()
        w = Workspace(root / "library")
        c = w.create("docs")
        d = w.upload(c, "notes.txt", b"Joan Reed owns the Lumen relay.")
        c["status"] = "indexing"
        w.save(c)
        w.worker.shutdown()
        w = Workspace(w.root)
        w.worker.shutdown()
        c = w.get(c["id"])
        assert c["status"] == "ready"
        query = Query(query="Who owns the Lumen relay?")
        hit = w.search(c, query)["results"][0]
        saved = w.bookmark(
            c,
            Save(
                search=query,
                document_id=d["id"],
                revision=c["revision"],
                chunk_id=hit["chunk_id"],
            ),
        )
        path = root / "portable.zip"
        backup(w, c, path)
        with pytest.raises(FileExistsError):
            backup(w, c, path)
        lib = Library(root / "copies")
        key = restore(lib, path, "restored", w.model)
        assert key != c["id"]
        copy = Workspace(lib.root, w.model)
        copy.worker.shutdown()
        restored = copy.get(key)
        assert copy.original(restored, restored["documents"][0]) == w.original(c, d)
        assert copy.export(restored, Selection(ids=[saved["id"]]))["citations"] == [
            saved
        ]
        with pytest.raises(Problem):
            restore(lib, path, "restored", w.model)
        for bad in ["../escape", "vectors.npy", d["id"], "quote"]:
            corrupt = root / "bad.zip"
            with ZipFile(path) as src, ZipFile(corrupt, "w") as dst:
                for name in src.namelist():
                    data = src.read(name)
                    if bad == name:
                        data = b"changed"
                    if name == "manifest.json" and bad == "quote":
                        meta = json.loads(data)
                        meta["collection"]["bookmarks"][0]["passage"] = "x" * len(
                            saved["passage"]
                        )
                        data = json.dumps(meta)
                    dst.writestr(name, data)
                if bad in ("../escape", "vectors.npy"):
                    dst.writestr(bad, b"data")
            with pytest.raises(Problem):
                restore(lib, corrupt, "invalid", w.model)
            assert list(Library(lib.root).collections) == [key]
