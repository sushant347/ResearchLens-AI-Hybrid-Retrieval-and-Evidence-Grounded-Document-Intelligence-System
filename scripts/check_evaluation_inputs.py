"""Offline checks for the published Weeks 1–8 fixture sets."""

import json
from hashlib import sha256
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
SIZES = {
    "questions": 30,
    "week02": 35,
    "week03_near_misses": 10,
    "week04": 60,
    "week04_confirmatory": 24,
    "week04_paraphrase": 16,
    "week05_dev": 60,
    "week05_confirmatory": 120,
    "week05_recovery": 30,
    "week06_dev": 80,
    "week07_dev": 60,
    "week08_dev": 60,
}


def read(name):
    return json.loads((ROOT / "data/eval" / f"{name}.json").read_text(encoding="utf8"))


def page_counts(folders):
    limits = {}
    for folder in folders:
        for path in (ROOT / "data" / folder).iterdir():
            if path.suffix.lower() not in {".pdf", ".txt", ".docx"}:
                continue
            if path.name in limits:
                raise ValueError(f"Ambiguous source: {path.name}")
            if path.suffix.lower() == ".pdf":
                with pymupdf.open(path) as pdf:
                    limits[path.name] = len(pdf)
            else:
                limits[path.name] = 1
    return limits


def validate_rows(name, rows, files):
    if len(rows) != SIZES[name] or len({r["id"] for r in rows}) != len(rows):
        raise ValueError(f"{name}: missing or duplicate cases")
    for row in rows:
        key = f"{name}/{row['id']}"
        if not row["question"].strip() or not row["id"]:
            raise ValueError(f"{key}: blank question or identifier")
        if name == "questions":
            locations = row["relevant"]
        else:
            gold = (
                row["gold"]
                if name in ("week02", "week03_near_misses")
                else row["required_evidence"]
            )
            if name == "week03_near_misses" and gold:
                raise ValueError(f"{key}: near miss has evidence")
            if "required_evidence" in row and row["answerable"] is not bool(gold):
                raise ValueError(f"{key}: inconsistent answerability")
            if any(not g["phrase"].strip() for g in gold):
                raise ValueError(f"{key}: empty evidence")
            locations = [(g["source"], g["page"]) for g in gold]
        for source, page in locations:
            if (
                source not in files
                or type(page) is not int
                or page < 1
                or (isinstance(files, dict) and page > files[source])
            ):
                raise ValueError(f"{key}: invalid source locator {source}, page {page}")


def check_manifest(suite, manifest):
    expected_files = {f"data/eval/{suite}.json"} | {
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "data" / suite).iterdir()
        if p.suffix.lower() in {".pdf", ".txt", ".docx"}
    }
    if set(manifest) != expected_files:
        raise ValueError(f"{suite}: incomplete or unexpected source list")
    for name, expected in manifest.items():
        path = (ROOT / name).resolve()
        if (
            not path.is_relative_to(ROOT / "data")
            or sha256(path.read_bytes()).hexdigest() != expected
        ):
            raise ValueError(f"Source mismatch: {name}")


def require_reference_pdfs(root, questions):
    names = {
        name
        for row in questions
        for name, _ in row["relevant"]
        if name.endswith(".pdf")
    }
    missing = sorted(name for name in names if not (root / name).is_file())
    if missing:
        raise FileNotFoundError(
            f"Missing benchmark PDFs in data/raw: {', '.join(missing)}. "
            "Run python data/eval/fetch_corpus.py from the repository root "
            "with network access, then repeat the offline audit."
        )


def main():
    require_reference_pdfs(ROOT / "data/raw", read("questions"))
    for name in SIZES:
        folders = {
            "questions": ["raw"],
            "week02": ["raw", "week02"],
            "week04_paraphrase": ["week04"],
        }.get(name, [name])
        files = page_counts(folders) if name != "week03_near_misses" else {}
        validate_rows(name, read(name), files)
    shared = {r["id"]: r["question"] for r in read("week02")}
    for r in read("questions"):
        if shared.get(r["id"]) != r["question"]:
            raise ValueError(f"Changed shared question {r['id']}")
    week5 = read("week05_manifest")
    check_manifest("week05_dev", week5["dev"])
    check_manifest("week05_confirmatory", week5["test"])
    for suite in ("week06_dev", "week07_dev"):
        check_manifest(suite, read(suite + "_manifest"))
    check_manifest("week08_dev", read("week08_dev_manifest")["files"])
    print(
        f"{sum(SIZES.values())} fixture rows across {len(SIZES)} suites and five source manifests verified"
    )


if __name__ == "__main__":
    main()
