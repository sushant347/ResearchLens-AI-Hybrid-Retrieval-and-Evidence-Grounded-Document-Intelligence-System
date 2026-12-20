"""Offline collection archives. Never extract ZIP paths or import cached indexes."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from .evidence import Name, Save, Workspace
from .files import LIMIT, Problem, atomic, child, validate
from .library import Library, editable
from .manifest import check, decode_metadata

META = "manifest.json"
MAX_META = 8 * 1024 * 1024


def backup(lib, c, target):
    editable(c)
    check(c, c["id"])
    if target.resolve().is_relative_to(lib.root):
        raise Problem("Save the backup outside the library.")
    if c["status"] != "ready" or any(
        m["revision"] != c["revision"] for m in c["bookmarks"]
    ):
        raise Problem("Finish indexing and remove stale bookmarks first.")
    with TemporaryDirectory(dir=target.parent) as temp:
        path = Path(temp) / "backup.zip"
        with ZipFile(path, "x") as z:
            z.writestr(
                META,
                json.dumps(
                    {"version": 1, "collection": c}, ensure_ascii=False
                ).encode(),
            )
            for d in c["documents"]:
                z.writestr(d["id"], lib.original(c, d))
        # Windows rename is atomic and refuses existing destinations.
        if os.name == "nt":
            path.rename(target)
        else:
            os.link(path, target)


def restore(lib, source, name, model=None):
    name = Name(name=name).name
    if len(lib.collections) >= 20 or any(
        c["name"].casefold() == name.casefold() for c in lib.collections.values()
    ):
        raise Problem("Choose a new collection name with an available slot.")
    if (
        source.is_symlink()
        or not source.is_file()
        or source.stat().st_size > 31 * LIMIT
    ):
        raise Problem("Invalid archive.")
    with ZipFile(source) as z, TemporaryDirectory(dir=lib.root.parent) as temp:
        entries = z.infolist()
        if not 1 <= len(entries) <= 31 or len(set(z.namelist())) != len(entries):
            raise Problem("Invalid archive entries.")
        for e in entries:
            if (
                e.compress_type != ZIP_STORED
                or e.flag_bits & 1
                or e.file_size != e.compress_size
                or e.file_size > (MAX_META if e.filename == META else LIMIT)
                or (e.external_attr >> 16) & 0o170000 == 0o120000
            ):
                raise Problem("Invalid entry type or size.")
        if META not in z.namelist():
            raise Problem("Missing metadata.")
        data = decode_metadata(z.read(META))
        if (
            not isinstance(data, dict)
            or set(data) != {"version", "collection"}
            or type(data["version"]) is not int
            or data["version"] != 1
        ):
            raise Problem("Unsupported archive.")
        c = data["collection"]
        if not isinstance(c, dict):
            raise Problem("Bad metadata.")
        check(c, c.get("id"))
        if set(z.namelist()) != {META, *[d["id"] for d in c["documents"]]}:
            raise Problem("Unexpected or missing source.")
        stage = Workspace(Path(temp) / "stage", model)
        try:
            fresh = stage.create(name)
            folder = stage.folder(fresh)
            seen = set()
            for d in c["documents"]:
                raw = z.read(d["id"])
                kind, h = validate(d["name"], raw)
                if h in seen or (h, kind, len(raw)) != (
                    d["sha256"],
                    d["kind"],
                    d["size"],
                ):
                    raise Problem("Source hash or type mismatch.")
                seen.add(h)
                atomic(child(folder, d["id"]), raw)
                fresh["documents"].append(
                    {
                        **d,
                        "status": "pending",
                        "warnings": [],
                        "pages": None,
                        "cache": None,
                        "parser": None,
                    }
                )
            stage.queue(fresh, True).result()
            if fresh["status"] != "ready":
                raise Problem("Could not rebuild every source. Check model and OCR.")
            for b in c["bookmarks"]:
                saved = stage.bookmark(
                    fresh,
                    Save(
                        document_id=b["document_id"],
                        revision=fresh["revision"],
                        chunk_id=b["chunk_id"],
                        search=b["filters"],
                    ),
                )
                if any(
                    saved[k] != b[k]
                    for k in (
                        "source_hash",
                        "page",
                        "page_kind",
                        "start",
                        "end",
                        "passage",
                    )
                ):
                    raise Problem("Saved quote no longer matches.")
                saved["id"] = b["id"]
            stage.save(fresh)
            dest = lib.folder(fresh)
            if dest.exists():
                raise Problem("Restore destination occupied.")
            folder.rename(dest)
            lib.collections[fresh["id"]] = fresh
            return fresh["id"]
        finally:
            stage.worker.shutdown()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path(".researchlens"))
    p.add_argument("action", choices=["list", "save", "restore"])
    p.add_argument("value", nargs="?")
    p.add_argument("archive", type=Path, nargs="?")
    a = p.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ.setdefault("HF_HOME", str(Path(".cache/huggingface").absolute()))
    lib = Library(a.root)
    try:
        if a.action == "list":
            for c in lib.collections.values():
                print(c["id"], c["name"], c["status"])
        elif not a.value or not a.archive:
            p.error("Supply collection ID or new name followed by archive path.")
        elif a.action == "save":
            backup(lib, lib.get(a.value), a.archive)
        else:
            print("Restored", restore(lib, a.archive, a.value))
    except (BadZipFile, OSError, ValueError, Problem, RecursionError) as exc:
        p.error(
            str(exc)
            if isinstance(exc, Problem)
            else "Check the archive, destination, permissions and free space."
        )


if __name__ == "__main__":
    main()
