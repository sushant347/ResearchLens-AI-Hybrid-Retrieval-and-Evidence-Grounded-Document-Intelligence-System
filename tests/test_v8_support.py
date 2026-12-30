from types import SimpleNamespace

import pytest

from rag.v4.evidence import parts
from rag.v6.structure import records
from rag.v8.verifier import verify


def decide(q, text, answer, corrupt=False, profile="E5"):
    page = SimpleNamespace(
        source="x", page=1, text=text, sha256="a", kind="txt", method="native"
    )
    chunk = SimpleNamespace(**vars(page), start=0, end=len(text), id=1)
    start = text.index(answer)
    proposal = {
        "start": start,
        "end": start + len(answer),
        "text": answer,
        "chunk": 1,
        "margin": 10,
    }
    run = {
        "slots": parts(q),
        "candidates": [[proposal] for _ in parts(q)],
        "error": None,
    }
    if corrupt:
        page.sha256 = "b"
    return verify(
        q,
        [chunk],
        {("x", 1): page},
        [r for r in records(page) if r.block == "cell"],
        {"first": run, "second": run},
        profile,
        0,
    )


@pytest.mark.parametrize(
    "q,line,value,reason",
    [
        (
            "Who installed the dock?",
            "Tom Hall calibrated the dock.",
            "Tom Hall",
            "ACTION_MISMATCH",
        ),
        (
            "Who owns the dock?",
            "Tom Hall owns the dock wall.",
            "Tom Hall",
            "SUBJECT_MISMATCH",
        ),
        (
            "Who owns the dock?",
            "Tom Hall owns the dock only if approved.",
            "Tom Hall",
            "CONTRADICTED",
        ),
        (
            "Who owns the dock?",
            "Tom Hall owns the dock.\nSam Lane owns the dock.",
            "Tom Hall",
            "AMBIGUOUS",
        ),
        (
            "Who owns the dock in revision 4?",
            "In revision 3, Tom Hall owns the dock.",
            "Tom Hall",
            "SCOPE_MISMATCH",
        ),
        (
            "What is the height of the dock?",
            "The height of the dock is yellow.",
            "yellow",
            "TYPE_MISMATCH",
        ),
        (
            "What is the height of the dock in cm?",
            "The height of the dock is 5 mm.",
            "5",
            "UNIT_MISMATCH",
        ),
        (
            "How much water does the dock use?",
            "The dock runs monthly.",
            "monthly",
            "RELATION_MISMATCH",
        ),
        (
            "Who owns the dock and what color is the dock?",
            "Tom Hall owns the dock.",
            "Tom Hall",
            "MISSING_SLOT",
        ),
        ("Who owns the dock?", "Tom Hall owns the dock.", "dock", "NO_CANDIDATE"),
        (
            "What does the dock permit?",
            "The dock prohibits fishing.",
            "fishing",
            "CONTRADICTED",
        ),
    ],
)
def test_even_agreeing_readers_must_prove_request(q, line, value, reason):
    result = decide(q, line, value)
    assert result["reason"] == reason and not result["evidence"]


def test_provenance():
    q = "Who owns the dock?"
    text = "Tom Hall owns the dock."
    assert decide(q, text, "Tom Hall", True)["reason"] == "MISSING_CITATION"
    assert decide(q, text, "Tom Hall")["answer"] == "Tom Hall"


def test_cell_binding():
    text = "Item | Height | Width\nDock | 12 cm | 13 cm"
    q = "How tall is the dock?"
    assert not decide(q, text, "13 cm")["accepted"]
    assert decide(q, text, "12 cm")["answer"] == "12 cm"


def test_context():
    assert not decide(
        "Who owns the dock?", "# Old version\nTom Hall owns the dock.", "Tom Hall"
    )["accepted"]
    text = "The dock was inspected by Kim West."
    q = "Who inspected the dock?"
    assert not decide(q, text, "Kim West", profile="E3")["accepted"]
    assert decide(q, text, "Kim West")["answer"] == "Kim West"
