"""Developer-only HTTP validation. Input files stay under artifacts."""

import json
import sys
from pathlib import Path
from threading import Event, Thread
from time import perf_counter as clock

import httpx
import numpy as np
import psutil

from product.backup import backup, restore
from product.evidence import Save
from product.library import Library
from product.search import Query
from product.server import LocalServer, Workspace
from rag.embeddings import Embedder
from scripts.week11_sources import NUMBERS
from scripts.week11_sources import ROOT as SOURCES

FILES = [
    SOURCES / "rfc9111.pdf",
    SOURCES / "rfc9112.pdf",
    *[SOURCES / f"rfc{i}.txt" for i in NUMBERS],
    Path("data/week02/intake-scan.pdf"),
]
QUERIES = [
    {"query": "Cache-Control header field", "source": "rfc9111.pdf"},
    {"query": "HTTP message framing", "kind": "pdf"},
    {"query": "What is the syntax of a URI reference?"},
    {"query": "mailbox address", "kind": "txt"},
    {"query": "cache validation and freshness lifetime"},
]


def observe(stop, stats):
    p = psutil.Process()
    while not stop.wait(0.15):
        stats["parent"] = max(stats["parent"], p.memory_info().rss)
        for child in p.children(recursive=True):
            try:
                stats["child"] = max(stats["child"], child.memory_info().rss)
            except psutil.NoSuchProcess:
                continue


class TimedWorkspace(Workspace):
    def pages(self, *args):
        t = clock()
        try:
            return super().pages(*args)
        finally:
            self.parse_s += clock() - t


class Encoder(Embedder):
    seconds = 0

    def encode(self, texts):
        t = clock()
        result = super().encode(texts)
        self.seconds += clock() - t
        return result


def trial(root, n, cached):
    start = clock()
    peak = {"parent": 0, "child": 0}
    stop = Event()
    Thread(target=observe, args=(stop, peak), daemon=True).start()
    location = root / str(n)
    if not cached:
        location.mkdir(parents=True, exist_ok=False)
    target = location / ("restart.json" if cached else "initial.json")
    if target.exists():
        raise FileExistsError(target)
    encoder = Encoder()
    model_s = clock() - start
    TimedWorkspace.parse_s = 0
    w = TimedWorkspace(location / "store", encoder)
    if cached:
        w.worker.submit(lambda: None).result()
        c = next(iter(w.collections.values()))
    else:
        c = w.create("Public standards")
        for p in FILES[:n]:
            w.upload(c, p.name, p.read_bytes())
    base = "/api/collections/" + c["id"]
    with LocalServer(w, 0) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        with httpx.Client(
            base_url=url,
            headers={"Origin": url, "X-ResearchLens": "local"},
            trust_env=False,
            timeout=180,
        ) as h:

            def request(q):
                t = clock()
                r = h.post(base + "/search", json=q)
                return r.json(), (clock() - t) * 1000

            if not cached:
                job = w.queue(c)
                assert request(QUERIES[0])[0]["status"] == "index_not_ready"
                job.result()
            ready = clock() - start
            search, pages = w.active(c)
            raw = {
                "cached": c["cached"],
                "status": c["status"],
                "ready_s": ready,
                "model_s": model_s,
                "parse_s": w.parse_s,
                "encode_s": encoder.seconds,
                "index_s": c["seconds"],
                "chunks": len(search.index.chunks),
                "vector_bytes": search.index.matrix.nbytes,
                "pages": len(pages),
                "words": sum(len(x.split()) for x in pages.values()),
                "disk_bytes": sum(
                    f.stat().st_size for f in w.folder(c).rglob("*") if f.is_file()
                ),
                "sources": [
                    {
                        k: d[k]
                        for k in (
                            "name",
                            "sha256",
                            "size",
                            "pages",
                            "status",
                            "warnings",
                        )
                    }
                    for d in c["documents"]
                ],
                "ocr_pages": len(
                    {
                        (x.source, x.page)
                        for x in search.index.chunks
                        if x.method == "ocr"
                    }
                ),
                "queries": QUERIES,
            }
            hits = [request(q)[0]["results"] for q in QUERIES]
            samples = [request(QUERIES[i % len(QUERIES)]) for i in range(30)]
            raw["samples_ms"] = [ms for _, ms in samples]
            raw["latency_ms"] = np.percentile(raw["samples_ms"], [50, 95, 100]).tolist()
            raw["errors"] = sum(
                r.get("status") not in {"ranked_passages", "no_results_above_threshold"}
                for r, _ in samples
            )
            raw["counts"] = [len(h) for h in hits]
            hit = hits[0][0]
            t = clock()
            assert (
                h.get(
                    base
                    + "/preview/"
                    + "/".join(hit[k] for k in ("document_id", "revision", "chunk_id"))
                )
                .raise_for_status()
                .content.startswith(b"\x89PNG")
            )
            raw["preview_ms"] = (clock() - t) * 1000
            if not cached:
                w.bookmark(
                    c,
                    Save(
                        document_id=hit["document_id"],
                        revision=hit["revision"],
                        chunk_id=hit["chunk_id"],
                        search=Query(**QUERIES[0]),
                    ),
                )
        server.shutdown()
    w.worker.shutdown()
    stop.set()
    raw["peak_rss_bytes"] = peak
    target.write_text(json.dumps(raw, indent=2))
    print(n, c["status"], len(search.index.chunks), raw["latency_ms"], flush=True)
    if not cached and c["status"] == "ready":
        archive = location / "backup.zip"
        t = clock()
        backup(w, c, archive)
        raw["backup_s"] = clock() - t
        raw["archive_bytes"] = archive.stat().st_size
        t = clock()
        lib = Library(location / "restored")
        restored = lib.get(restore(lib, archive, "Restored", encoder))
        raw["restore_s"] = clock() - t
        assert restored["bookmarks"] == c["bookmarks"]
        raw["matched"] = True
        target.write_text(json.dumps(raw, indent=2))


if __name__ == "__main__":
    trial(Path(sys.argv[1]), int(sys.argv[2]), "--restart" in sys.argv)
