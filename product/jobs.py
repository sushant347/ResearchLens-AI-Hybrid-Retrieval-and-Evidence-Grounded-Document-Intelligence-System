"""One bounded indexing lane, one shared CPU embedder."""

import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Lock, RLock
from time import perf_counter, time

from app_v2 import prepare_index
from rag.embeddings import Embedder
from rag.v2.documents import PARSER_VERSION, DocumentPage

from .extract import extract
from .files import Problem, atomic, child
from .library import Library, editable
from .search import Search


class Jobs(Library):
    def __init__(self, root, model=None):
        super().__init__(root)
        self.lock = RLock()
        self.cpu = Lock()
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.model = model
        for c in self.collections.values():
            if c["documents"] and c["status"] not in {"pending", "failed"}:
                c["status"] = "pending"
                self.queue(c)

    def queue(self, c, rebuild=False):
        with self.lock:
            editable(c)
            if not c["documents"]:
                raise Problem("Add a source first.")
            self.loaded.pop(c["id"], None)
            c.update(status="queued", done=0, error=None, revision=None)
            self.save(c)
            return self.worker.submit(self.build, c, rebuild)

    def pages(self, c, d, rebuild):
        raw = self.original(c, d)
        path = child(self.folder(c), d["id"] + ".json")
        if not rebuild and path.exists() and d.get("parser") == PARSER_VERSION:
            cache = path.read_bytes()
            if sha256(cache).hexdigest() == d.get("cache"):
                return json.loads(cache)
        parsed = extract(raw, d["kind"])
        atomic(path, parsed)
        with self.lock:
            d.update(cache=sha256(path.read_bytes()).hexdigest(), parser=PARSER_VERSION)
        return parsed

    def build(self, c, rebuild):
        start = perf_counter()
        try:
            pages = []
            manifest = []
            chars = 0
            with self.lock:
                c.update(status="indexing")
            for d in sorted(c["documents"], key=lambda x: x["name"]):
                with self.lock:
                    d.update(status="indexing", warnings=[])
                try:
                    parsed = self.pages(c, d, rebuild)
                    size = sum(len(x[1]) for x in parsed["pages"])
                    if chars + size > 1500000:
                        raise Problem("Collection exceeds 1.5 million characters.")
                    chars += size
                    pages.extend(
                        DocumentPage(d["name"], n, t, d["sha256"], d["kind"], m, k)
                        for n, t, m, k in parsed["pages"]
                    )
                    manifest.append(
                        {
                            "source": d["name"],
                            "sha256": d["sha256"],
                            "bytes": d["size"],
                            "kind": d["kind"],
                        }
                    )
                    with self.lock:
                        d.update(
                            pages=parsed["count"],
                            warnings=parsed["warnings"],
                            status="ready",
                        )
                except Problem as exc:
                    with self.lock:
                        d.update(status="failed", warnings=[str(exc)])
                with self.lock:
                    c["done"] += 1
                    d["updated"] = time()
                    self.save(c)
            if not pages:
                raise Problem("No readable sources. Inspect file warnings.")
            folder = self.folder(c)
            from .files import tree_path

            indexes = tree_path(child(folder, "indexes"))
            if indexes.exists() and any(
                p.is_symlink() or p.is_junction() for p in indexes.rglob("*")
            ):
                raise Problem("Unsafe index path.")
            with self.cpu:
                if self.model is None:
                    self.model = Embedder()
                ready = prepare_index(
                    (pages, manifest, []),
                    self.model,
                    strategy="token",
                    size=220,
                    overlap=32,
                    ocr=True,
                    lang="eng",
                    dpi=200,
                    artifacts=folder,
                )
                search = Search(ready.index)
            lookup = {(p.source, p.page): p.text for p in pages}
            for hit in search.index.chunks:
                if lookup[hit.source, hit.page][hit.start : hit.end] != hit.text:
                    raise Problem("Index citation mismatch.")
            with self.lock:
                self.loaded[c["id"]] = (search, lookup)
                c.update(
                    status="partial"
                    if any(d["warnings"] for d in c["documents"])
                    else "ready",
                    revision=search.version,
                    cached=ready.cached,
                    seconds=perf_counter() - start,
                )
                self.save(c)
        except Exception as exc:  # noqa: BLE001 - never leave a failed background job marked active
            with self.lock:
                self.loaded.pop(c["id"], None)
                c.update(
                    status="failed",
                    error=str(exc)
                    if isinstance(exc, Problem)
                    else "Indexing failed. Check the local model cache and disk space.",
                )
                self.save(c)
