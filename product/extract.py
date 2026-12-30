"""Run the original document parser in a disposable process."""

import json
import subprocess
import sys

from .files import Problem


def extract(raw, kind):
    try:
        result = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "product.extract", kind],
            input=raw,
            capture_output=True,
            timeout=90,
            check=True,
        )
        if kind.startswith("page:"):
            if not result.stdout.startswith(b"\x89PNG"):
                raise ValueError
            return result.stdout
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        raise Problem("Extraction timed out after 90 seconds.") from None
    except (ValueError, subprocess.CalledProcessError):
        raise Problem(
            "Cannot read this file. Check encryption, damage or page limits."
        ) from None


def parse(raw, kind):
    import pymupdf

    from rag.v2.documents import OCR_MIN_NATIVE_CHARS, _extract

    count = 1
    if kind == "pdf":
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            count = len(doc)
            if not 1 <= count <= 100 or doc.needs_pass:
                raise ValueError
            scans = 0
            for page in doc:
                if page.rect.width * page.rect.height > 2000000:
                    raise ValueError
                scans += len(page.get_text().strip()) < OCR_MIN_NATIVE_CHARS
                if scans > 10:
                    raise ValueError
    pages = []
    warnings = []
    chars = 0
    for number, text, method, location, error in _extract(raw, kind, True, "eng", 200):
        chars += len(text)
        if chars > 500000:
            raise ValueError
        if error or not text:
            warnings.append(f"Page {number}: OCR unavailable or missing text.")
        if text:
            pages.append([number, text, method, location])
    if not pages:
        raise ValueError
    return {"pages": pages, "count": count, "warnings": warnings}


def preview(raw, number):
    import pymupdf

    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        if not 1 <= number <= len(doc):
            raise ValueError
        page = doc[number - 1]
        scale = min(2, 1600 / max(page.rect.width, page.rect.height))
        return page.get_pixmap(
            matrix=pymupdf.Matrix(scale, scale), annots=False
        ).tobytes("png")


if __name__ == "__main__":
    raw = sys.stdin.buffer.read()
    kind = sys.argv[1]
    if kind.startswith("page:"):
        sys.stdout.buffer.write(preview(raw, int(kind.split(":")[1])))
    else:
        print(json.dumps(parse(raw, kind)))
