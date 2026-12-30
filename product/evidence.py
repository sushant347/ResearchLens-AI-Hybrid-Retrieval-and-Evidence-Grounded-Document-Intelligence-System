"""Resolve all stored quotes server-side against current collection membership."""

from uuid import uuid4

from pydantic import Field

from .files import Problem
from .jobs import Jobs
from .library import find
from .search import Input, Query


class Name(Input):
    name: str = Field(min_length=1, max_length=80)


class Locator(Input):
    revision: str
    document_id: str
    chunk_id: str


class Save(Locator):
    search: Query


class Selection(Input):
    ids: list[str] = Field(min_length=1, max_length=100)


class Workspace(Jobs):
    def active(self, c):
        if c["id"] not in self.loaded:
            raise Problem(
                "Index this collection before searching.", 409, "index_not_ready"
            )
        return self.loaded[c["id"]]

    def search(self, c, q):
        search, _ = self.active(c)
        names = {d["name"]: d["id"] for d in c["documents"]}
        if q.source and q.source not in names:
            raise Problem("Unknown source.", 404)
        with self.cpu:
            result = search.search(q, names)
        for doc in {r["document_id"] for r in result["results"]}:
            self.original(c, find(c["documents"], doc))
        return result

    def context(self, c, loc):
        service, pages = self.active(c)
        hit = service.by_id.get(loc.chunk_id)
        d = find(c["documents"], loc.document_id)
        if (
            loc.revision != service.version
            or not hit
            or hit.source != d["name"]
            or hit.sha256 != d["sha256"]
        ):
            raise Problem("Stale citation. Search again.", 409)
        self.original(c, d)
        page = pages[hit.source, hit.page]
        if page[hit.start : hit.end] != hit.text:
            raise Problem("Citation no longer matches.", 409)
        return {
            "before": page[max(0, hit.start - 900) : hit.start],
            "quote": hit.text,
            "after": page[hit.end : hit.end + 900],
        }

    def bookmark(self, c, request):
        self.context(c, request)
        for result in self.search(c, request.search)["results"]:
            if result["chunk_id"] == request.chunk_id:
                if len(c["bookmarks"]) >= 100:
                    raise Problem("Limit of 100 saved excerpts.")
                if any(
                    b["chunk_id"] == request.chunk_id
                    and b["revision"] == request.revision
                    for b in c["bookmarks"]
                ):
                    raise Problem("Already saved.", 409)
                mark = {
                    **result,
                    "id": uuid4().hex,
                    "filters": request.search.model_dump(),
                }
                c["bookmarks"].append(mark)
                self.save(c)
                return mark
        raise Problem("Passage unavailable in this search.", 409)

    def export(self, c, selection):
        marks = []
        for key in dict.fromkeys(selection.ids):
            mark = find(c["bookmarks"], key)
            loc = Locator(**{k: mark[k] for k in Locator.model_fields})
            quote = self.context(c, loc)["quote"]
            hit = self.active(c)[0].by_id[loc.chunk_id]
            if quote != mark["passage"] or any(
                mark[field] != getattr(hit, field)
                for field in ("page", "page_kind", "start", "end")
            ):
                raise Problem("Stale saved excerpt.", 409)
            marks.append(mark)
        return {
            "collection": c["name"],
            "offsets": "cleaned page characters, end exclusive",
            "citations": marks,
        }
