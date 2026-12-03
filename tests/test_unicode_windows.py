import re

from rag.v2.chunks import token_windows
from rag.v2.documents import DocumentPage, clean_text


def tokenizer(text, **kwargs):
    spans = [m.span() for m in re.finditer(r"\S+", text)]
    return {"input_ids": list(range(len(spans))), "offset_mapping": spans}


def test_unicode_offsets_with_nonzero_start():
    text = clean_text("Header\r\nCafe\u0301\tशोध  🔍\r\nco\u00adoperate \x00 end")
    page = DocumentPage("a.txt", 1, text, "a" * 64, "txt", "text", "logical")
    chunks = token_windows(page, tokenizer, size=3, overlap=1, begin=text.index("Café"))
    assert [c.text for c in chunks] == ["Café शोध 🔍", "🔍\ncooperate end"]
    assert all(text[c.start : c.end] == c.text for c in chunks)
    assert chunks[0].end == chunks[1].start + 1
