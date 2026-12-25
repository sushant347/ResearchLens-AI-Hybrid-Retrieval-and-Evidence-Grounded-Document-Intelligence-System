"""Cross-check the published timing samples and nested source manifests."""

import json

from scripts.check_release_history import check_times, verify_counts
from scripts.check_run_archives import DOCS, verify


def read(name):
    return json.loads((DOCS / "week11" / f"{name}.json").read_text(encoding="utf8"))


def compare(n, initial, restart, previous):
    if (
        initial["matched"] is not True
        or initial["cached"] is not False
        or restart["cached"] is not True
    ):
        raise ValueError(f"{n} files: restore or cache verification failed")
    sources = initial["sources"]
    if len(sources) != n or sources[: len(previous)] != previous:
        raise ValueError(f"{n} files: unexpected source sequence")
    if len({d["sha256"] for d in sources}) != n:
        raise ValueError(f"{n} files: duplicate sources")
    if sum(d["pages"] for d in sources) != initial["pages"]:
        raise ValueError(f"{n} files: page count mismatch")
    for key in (
        "sources",
        "chunks",
        "pages",
        "words",
        "vector_bytes",
        "queries",
        "counts",
        "ocr_pages",
    ):
        if initial[key] != restart[key]:
            raise ValueError(f"{n} files: {key} changed after restart")
    for phase, run in (("initial", initial), ("restart", restart)):
        if run["errors"] != 0 or run["status"] != "ready":
            raise ValueError(f"{n} files: incomplete {phase} trial")
        try:
            check_times(run["samples_ms"], run["latency_ms"])
        except ValueError as error:
            raise ValueError(f"{n} files, {phase}: {error}") from error
    return sources


def main():
    expected = verify()
    for name in ("parity", "parity-after"):
        verify_counts(read(name), expected)
    previous = []
    for n in (5, 15, 30):
        a, b = (read(f"{n}-{step}") for step in ("initial", "restart"))
        previous = compare(n, a, b, previous)
        print(n, a["chunks"], "chunks, 60 samples verified")


if __name__ == "__main__":
    main()
