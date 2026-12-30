"""Exercise failure paths only on disposable copies of public benchmark data."""

import sys
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from threading import Event

import pytest

from product.evidence import Query, Selection, Workspace
from product.files import Problem
from product.library import Library


def exercise(base):
    with TemporaryDirectory(dir=base) as tmp:
        root = Path(tmp)
        full = Library(copytree(base / "30" / "store", root / "limit"))
        (c,) = full.collections.values()
        with pytest.raises(Problem, match="Limit of 30"):
            full.upload(c, "extra.txt", b"Additional source beyond file limit.")
        assert len(c["documents"]) == 30
        print("File 31 refused")
        w = Workspace(copytree(base / "5" / "store", root / "refresh"))
        gate = Event()
        try:
            w.worker.submit(lambda: None).result()
            (c,) = w.collections.values()
            (mark,) = c["bookmarks"]
            selection = Selection(ids=[mark["id"]])
            query = Query(**mark["filters"])
            before = w.search(c, query)["results"]
            w.worker.submit(gate.wait, 10)
            job = w.queue(c, True)
            w.cancel(c)
            gate.set()
            job.result()
            assert c["status"] == "ready" and "previous index" in c["error"]
            assert before == w.search(c, query)["results"]
            print("Cancelled refresh preserved ranked results")
            path = w.folder(c) / mark["document_id"]
            raw = path.read_bytes()
            path.write_bytes(b"!" + raw[1:])
            with pytest.raises(Problem, match="Source changed"):
                w.export(c, selection)
            with pytest.raises(Problem, match="Source changed"):
                w.search(c, query)
            print("Same-size source change blocked export and search")
        finally:
            gate.set()
            w.worker.shutdown()


if __name__ == "__main__":
    exercise(Path(sys.argv[1]))
