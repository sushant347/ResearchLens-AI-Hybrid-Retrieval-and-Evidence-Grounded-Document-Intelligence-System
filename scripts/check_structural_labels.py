"""Locate the published structural evidence on its original cleaned pages."""

from rag.v2.documents import _extract
from scripts.check_evaluation_inputs import ROOT, read


def check_labels(rows, pages):
    total = 0
    for row in rows:
        for label in row["required_evidence"]:
            key = label["source"], label["page"]
            if (
                key not in pages
                or not label["phrase"]
                or label["phrase"] not in pages[key]
            ):
                raise ValueError(
                    f"{row['id']}: missing evidence in {key[0]} page {key[1]}"
                )
            total += 1
    return total


def verify():
    counts = {}
    for suite in ("week06_dev", "week07_dev"):
        pages = {}
        for p in (ROOT / "data" / suite).iterdir():
            if p.suffix not in {".pdf", ".txt", ".docx"}:
                continue
            for number, text, *_ in _extract(
                p.read_bytes(), p.suffix[1:], False, "eng", 200
            ):
                pages[p.name, number] = text
        counts[suite] = check_labels(read(suite), pages)
    return counts


if __name__ == "__main__":
    print(verify())
