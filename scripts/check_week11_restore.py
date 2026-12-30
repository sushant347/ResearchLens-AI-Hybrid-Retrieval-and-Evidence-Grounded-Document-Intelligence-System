"""Check the neutral five-source restore offline with the launcher stopped."""

import hashlib
import json
import os
import sys
from pathlib import Path
from zipfile import ZipFile

from product.evidence import Query, Selection, Workspace

DIGEST = "648ad7873715ca414f9bc67106e8c64b4cb7d9aa0b208c33467aae70368d5368"


def verify(root, archive):
    if not root.is_dir() or hashlib.sha256(archive.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Check the restore directory and archive checksum")
    with ZipFile(archive) as z:
        before = json.loads(z.read("manifest.json"))["collection"]
    w = Workspace(root)
    w.worker.shutdown()
    (c,) = w.collections.values()
    if c["id"] == before["id"] or not c["cached"] or c["status"] != "ready":
        raise ValueError("Expected a new collection with a reusable index")
    for d in before["documents"]:
        raw = w.original(c, next(doc for doc in c["documents"] if doc["id"] == d["id"]))
        if hashlib.sha256(raw).hexdigest() != d["sha256"]:
            raise ValueError("Original changed")
    (old,) = before["bookmarks"]
    (saved,) = w.export(c, Selection(ids=[old["id"]]))["citations"]
    hits = w.search(c, Query(**old["filters"]))["results"]
    if saved["revision"] != c["revision"] or not any(
        h["chunk_id"] == saved["chunk_id"] for h in hits
    ):
        raise ValueError("Search did not reproduce the saved citation")
    for k in (
        "filename",
        "document_id",
        "source_hash",
        "chunk_id",
        "page",
        "page_kind",
        "start",
        "end",
        "passage",
    ):
        if old[k] != saved[k]:
            raise ValueError(f"Restore mismatch in {k}")
    print(
        "Verified 5 originals, cached index, search and saved PDF page", saved["page"]
    )


if __name__ == "__main__":
    os.environ["HF_HUB_OFFLINE"] = "1"
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
