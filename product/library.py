"""Per-collection manifests. All mutations run under the service lock."""

import shutil
import time
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from .files import Problem, atomic, child, tree_path, validate
from .manifest import check, decode_metadata


def find(rows, key):
    for row in rows:
        if row["id"] == key:
            return row
    raise Problem("Item unavailable in this collection.", 404)


def editable(c):
    if c["status"] in {"queued", "indexing"}:
        raise Problem("Indexing in progress.", 409)


class Library:
    def __init__(self, root):
        self.root = Path(root).absolute()
        if (
            self.root.resolve() != self.root
            or self.root.is_symlink()
            or self.root.is_junction()
        ):
            raise Problem("Use a local storage directory without links.")
        self.root.mkdir(parents=True, exist_ok=True)
        self.collections = {}
        self.loaded = {}
        self.unavailable = []
        for folder in self.root.iterdir():
            if not folder.is_dir():
                continue
            try:
                file = child(self.root, folder.name, "collection.json")
                c = check(decode_metadata(file.read_text(encoding="utf8")), folder.name)
                self.collections[c["id"]] = c
            except (Problem, ValueError, OSError, RecursionError):
                self.unavailable.append(folder.name)

    def folder(self, c):
        return child(self.root, c["id"])

    def get(self, key):
        if key not in self.collections:
            raise Problem("Unknown collection.", 404)
        return self.collections[key]

    def save(self, c):
        c["updated"] = time.time()
        atomic(child(self.folder(c), "collection.json"), c)

    def create(self, name):
        if len(self.collections) >= 20:
            raise Problem("Limit of 20 collections.")
        c = {
            "id": uuid4().hex,
            "name": name,
            "status": "empty",
            "documents": [],
            "bookmarks": [],
            "revision": None,
        }
        self.folder(c).mkdir()
        self.save(c)
        self.collections[c["id"]] = c
        return c

    def remove(self, c):
        editable(c)
        shutil.rmtree(tree_path(self.folder(c)))
        self.loaded.pop(c["id"], None)
        del self.collections[c["id"]]

    def invalidate(self, c):
        self.loaded.pop(c["id"], None)
        c.update(
            status="pending" if c["documents"] else "empty", revision=None, error=None
        )
        self.save(c)

    def upload(self, c, name, raw):
        editable(c)
        kind, h = validate(name, raw)
        docs = c["documents"]
        if any(d["sha256"] == h for d in docs):
            raise Problem("Duplicate content skipped.", 409)
        if any(d["name"].casefold() == name.casefold() for d in docs):
            raise Problem("Remove the existing source before replacing it.", 409)
        if len(docs) >= 30:
            raise Problem("Limit of 30 files per collection.")
        doc = {
            "id": uuid4().hex,
            "name": name,
            "sha256": h,
            "kind": kind,
            "size": len(raw),
            "updated": time.time(),
            "status": "pending",
            "warnings": [],
            "pages": None,
        }
        atomic(child(self.folder(c), doc["id"]), raw)
        docs.append(doc)
        self.invalidate(c)
        return doc

    def original(self, c, d):
        path = child(self.folder(c), d["id"])
        if (
            not path.is_file()
            or path.stat().st_size != d["size"]
            or sha256(raw := path.read_bytes()).hexdigest() != d["sha256"]
        ):
            raise Problem(
                "Source changed or unavailable. Remove and upload again.", 409
            )
        return raw

    def drop(self, c, key):
        editable(c)
        d = find(c["documents"], key)
        folder = self.folder(c)
        paths = [
            child(folder, key),
            child(folder, key + ".json"),
            child(folder, "indexes"),
        ]
        c["documents"].remove(d)
        c["bookmarks"] = [b for b in c["bookmarks"] if b["document_id"] != key]
        self.invalidate(c)
        for path in paths[:2]:
            path.unlink(missing_ok=True)
        if paths[-1].exists():
            shutil.rmtree(tree_path(paths[-1]))
