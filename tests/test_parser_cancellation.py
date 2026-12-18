from threading import Event

from product.evidence import Workspace


def test_cancel_after_parser_starts(tmp_path, monkeypatch):
    w = Workspace(tmp_path)
    c = w.create("Drafts")
    for name in ("a", "b"):
        w.upload(c, name + ".txt", name.encode())
    entered, release = Event(), Event()
    seen = []

    def parse(collection, doc, rebuild):
        seen.append(doc["name"])
        entered.set()
        assert release.wait(10)
        return {"pages": [[1, "text", "text", "logical"]], "count": 1, "warnings": []}

    monkeypatch.setattr(w, "pages", parse)
    try:
        job = w.queue(c)
        assert entered.wait(10)
        w.cancel(c)
        release.set()
        job.result(timeout=10)
        assert seen == ["a.txt"]
        assert c["status"] == "failed" and "stopped" in c["error"]
        assert c["id"] not in w.loaded
        assert [w.original(c, d) for d in c["documents"]] == [b"a", b"b"]
    finally:
        release.set()
        w.worker.shutdown()
