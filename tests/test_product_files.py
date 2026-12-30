from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pymupdf
import pytest

from product.extract import extract, parse
from product.files import LIMIT, Problem, child, validate
from product.library import Library


@pytest.mark.parametrize(
    "name,data",
    [
        ("../notes.txt", b"text"),
        ("D:\\memo.txt", b"text"),
        ("NUL.txt", b"x"),
        ("x.html", b"html"),
        ("x.pdf", b"text"),
        ("x.docx", b"text"),
        ("a.txt", b"MZbinary"),
        ("a.txt", b"\xff"),
        ("x.txt", b"\0"),
        ("x.txt", b""),
    ],
)
def test_reject_invalid_upload(name, data):
    with pytest.raises(Problem):
        validate(name, data)


def test_size_and_archive_limits():
    with pytest.raises(Problem):
        validate("big.txt", b"x" * (LIMIT + 1))
    for name, data in [
        ("../part", b""),
        ("word/vbaProject.bin", b"test"),
        ("large.xml", b"z" * (33 * 1024 * 1024)),
    ]:
        buf = BytesIO()
        with ZipFile(buf, "w", ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", b"<Types/>")
            z.writestr("word/document.xml", b"<doc/>")
            z.writestr(name, data)
        with pytest.raises(Problem):
            validate("doc.docx", buf.getvalue())


def test_ocr_and_page_limits():
    with pymupdf.open() as pdf:
        for _ in range(11):
            pdf.new_page()
        with pytest.raises(ValueError):
            parse(pdf.tobytes(), "pdf")
        for _ in range(90):
            pdf.new_page()
        with pytest.raises(ValueError):
            parse(pdf.tobytes(), "pdf")


def test_timeout(monkeypatch):
    import subprocess

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("parser", 90)

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(Problem, match="timed out"):
        extract(b"x", "txt")


def test_upload_boundaries(tmp_path):
    lib = Library(tmp_path)
    a = lib.create("one")
    b = lib.create("two")
    x = lib.upload(a, "source.txt", b"quote")
    with pytest.raises(Problem, match="Duplicate"):
        lib.upload(a, "different.txt", b"quote")
    with pytest.raises(Problem, match="existing"):
        lib.upload(a, "SOURCE.txt", b"changed")
    lib.upload(b, "source.txt", b"quote")
    with pytest.raises(Problem):
        lib.drop(b, x["id"])
    for bad in ["..", "../hidden", "a:b", "C:\\root"]:
        with pytest.raises(Problem):
            child(tmp_path, bad)
    for i in range(29):
        lib.upload(a, f"{i}.txt", str(i).encode())
    with pytest.raises(Problem):
        lib.upload(a, "more.txt", b"more")
    lib.remove(a)
    assert not (tmp_path / a["id"]).exists()
    assert len(Library(tmp_path).collections) == 1
