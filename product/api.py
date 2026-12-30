"""Same-origin local API. The caller holds the workspace lock."""

from urllib.parse import unquote

from .evidence import Locator, Name, Save, Selection
from .extract import extract
from .files import Problem
from .library import find
from .search import Query


def route(w, method, path, body, name=""):
    parts = path.strip("/").split("/")
    if parts == ["api", "health"] and method == "GET":
        return {
            "status": "online",
            "model_loaded": w.model is not None,
            "unavailable": len(w.unavailable),
        }
    if parts[:2] != ["api", "collections"]:
        raise Problem("Unknown route.", 404)
    if len(parts) == 2:
        if method == "GET":
            return [
                {k: v for k, v in c.items() if k != "bookmarks"}
                for c in w.collections.values()
            ]
        if method == "POST":
            return w.create(Name.model_validate(body).name)
        raise Problem("Invalid operation.", 405)
    c = w.get(parts[2])
    match method, parts[3:]:
        case "GET", []:
            return c
        case "PATCH", []:
            c["name"] = Name.model_validate(body).name
            w.save(c)
            return c
        case "DELETE", []:
            w.remove(c)
        case "GET", ["documents"]:
            return c["documents"]
        case "POST", ["documents"]:
            return w.upload(c, unquote(name, errors="strict"), body)
        case "DELETE", ["documents", key]:
            w.drop(c, key)
        case "GET", ["documents", key, "file"]:
            return w.original(c, find(c["documents"], key))
        case "POST", ["index"]:
            w.queue(c, rebuild=True)
            return {"status": "queued"}
        case "POST", ["cancel"]:
            w.cancel(c)
            return {"status": "stopping"}
        case "POST", ["search"]:
            return w.search(c, Query.model_validate(body))
        case "POST", ["context"]:
            return w.context(c, Locator.model_validate(body))
        case "GET", ["preview", key, revision, chunk]:
            w.context(c, Locator(document_id=key, revision=revision, chunk_id=chunk))
            hit = w.active(c)[0].by_id[chunk]
            if hit.kind != "pdf":
                raise Problem("PDF previews only.")
            return extract(w.original(c, find(c["documents"], key)), f"page:{hit.page}")
        case "GET", ["bookmarks"]:
            return c["bookmarks"]
        case "POST", ["bookmarks"]:
            return w.bookmark(c, Save.model_validate(body))
        case "DELETE", ["bookmarks", key]:
            c["bookmarks"].remove(find(c["bookmarks"], key))
            w.save(c)
        case "POST", ["export"]:
            return w.export(c, Selection.model_validate(body))
        case _:
            raise Problem("Unknown collection operation.", 404)
    return {"status": "ok"}
