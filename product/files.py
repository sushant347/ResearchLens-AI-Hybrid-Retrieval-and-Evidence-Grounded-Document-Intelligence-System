"""Validate uploads before parsing. Display names are never paths."""

import io
import json
import os
import re
import zipfile
from hashlib import sha256
from pathlib import Path, PureWindowsPath
from uuid import uuid4

LIMIT = 12 * 1024 * 1024


def tree_path(path):
    """Allow deeply nested fingerprint directories when walking a checked local tree."""
    name = os.path.abspath(path)
    if os.name != "nt" or name.startswith("\\\\?\\"):
        return Path(name)
    return Path(
        "\\\\?\\UNC\\" + name[2:] if name.startswith("\\\\") else "\\\\?\\" + name
    )


class Problem(Exception):
    def __init__(self, message, status=400, state="error"):
        super().__init__(message)
        self.status = status
        self.state = state


def child(root, *parts):
    path = root
    for part in parts:
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", part) or part in {".", ".."}:
            raise Problem("Invalid identifier")
        path = path / part
        if path.is_symlink() or path.is_junction() or path.resolve() != path.absolute():
            raise Problem("Unsafe storage location")
    return path


def atomic(path, data):
    temp = path.with_name(uuid4().hex + ".tmp")
    try:
        with temp.open("xb") as f:
            f.write(
                data
                if isinstance(data, bytes)
                else json.dumps(data, ensure_ascii=False).encode()
            )
            f.flush()
            os.fsync(f.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def validate(name, raw):
    if not raw or len(raw) > LIMIT:
        raise Problem("Choose a nonempty file up to 12 MiB.", 413)
    if (
        not name
        or len(name) > 140
        or name != name.strip()
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        or PureWindowsPath(name).is_reserved()
    ):
        raise Problem("Invalid filename.")
    kind = Path(name).suffix.lower()[1:]
    if kind == "txt":
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeError:
            raise Problem("Text must use UTF-8.") from None
        if (
            not text.strip()
            or re.search(r"[\x00-\x08\x0b\x0e-\x1f]", text)
            or raw.startswith((b"MZ", b"%PDF-", b"PK\x03\x04"))
        ):
            raise Problem("Invalid plain text.")
    elif kind == "pdf":
        if not raw.startswith(b"%PDF-") or b"%%EOF" not in raw[-2048:]:
            raise Problem("Invalid PDF.")
    elif kind == "docx":
        try:
            if not raw.startswith(b"PK\x03\x04"):
                raise ValueError
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                entries = z.infolist()
                if (
                    len(entries) > 800
                    or sum(x.file_size for x in entries) > 32 * 1024 * 1024
                    or len(set(z.namelist())) != len(entries)
                ):
                    raise ValueError
                for x in entries:
                    p = PureWindowsPath(x.filename)
                    if (
                        p.anchor
                        or ".." in p.parts
                        or (x.external_attr >> 16) & 0o170000 == 0o120000
                        or "vbaproject" in x.filename.lower()
                        or x.flag_bits & 1
                        or x.compress_type not in (0, 8)
                    ):
                        raise ValueError
                if (
                    "word/document.xml" not in z.namelist()
                    or b"macroenabled" in z.read("[Content_Types].xml").lower()
                ):
                    raise ValueError
        except (
            ValueError,
            KeyError,
            zipfile.BadZipFile,
            RuntimeError,
            NotImplementedError,
        ):
            raise Problem("Invalid or oversized DOCX package.") from None
    else:
        raise Problem("Choose PDF, DOCX or TXT.")
    return kind, sha256(raw).hexdigest()
