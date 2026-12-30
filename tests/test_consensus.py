from types import SimpleNamespace

import pytest

from rag.consensus import consensus, eligible


def verdict(query, lines, value, margin=7):
    chunks = []
    predictions = []
    for i, text in enumerate(lines):
        chunks.append(
            SimpleNamespace(
                id=i, start=10, text=text, source="guide.txt", page=2, sha256="abc"
            )
        )
        pos = text.index(value)
        predictions.append(
            dict(chunk=i, start=pos, end=pos + len(value), text=value, margin=margin)
        )
    trace = dict(slots=[query], candidates=[predictions], error=None)
    return consensus(query, chunks, trace, trace, 3)


def test_signed_value_and_offsets():
    result = verdict(
        "What is the sensor offset?", ["The sensor offset is -8 C."], "8 C"
    )
    assert result["answer"] == "-8 C"
    span = result["evidence"][0]
    assert span["value_start"] == 31 and span["text"].startswith("The sensor")


@pytest.mark.parametrize(
    "query,line,value",
    [
        ("What is the fee?", "The fee covers 18 days.", "18"),
        ("What is the weight?", "The scale reads 7 cm.", "7 cm"),
        ("Who manages Cedar?", "Rita Smith manages Oak.", "Rita Smith"),
        ("Who manages Cedar?", "Rita Smith visits Cedar.", "Rita Smith"),
        ("Who manages GH-1?", "Rita Smith manages GH-11.", "Rita Smith"),
        (
            "Who manages the shop?",
            "Rita Smith manages the shop only when staffed.",
            "Rita Smith",
        ),
        ("Who manages the shop?", "Rita Smith does not manage the shop.", "Rita Smith"),
    ],
)
def test_reject_misbinding(query, line, value):
    assert not verdict(query, [line], value)["accepted"]


def test_person_and_action_match():
    assert verdict("Who manages Cedar?", ["Rita Smith manages Cedar."], "Rita Smith")[
        "accepted"
    ]


def test_null_and_structural_gates():
    assert not verdict("Who manages it?", ["Rita Smith manages it."], "Rita Smith", 3)[
        "accepted"
    ]
    for reason in ["CONFLICT", "MISSING_SLOT", "UNCERTAIN_HEADER", "SCOPE_MISMATCH"]:
        assert not eligible("Who manages it?", dict(accepted=False, reason=reason))


@pytest.mark.parametrize(
    "witness,reason",
    [
        (dict(chunk=0, start=5, end=9, text="blue"), "NO_AGREEMENT"),
        (dict(chunk=1, start=0, end=4, text="gold"), "NO_AGREEMENT"),
        (dict(chunk=0, start=0, end=4, text="gray"), "NO_AGREEMENT"),
        (dict(chunk=0, start=0, end=4, text="gold"), "CONFLICT"),
    ],
)
def test_require_matching_source_offsets_and_unique_value(witness, reason):
    query = "What color is the label?"
    chunk = SimpleNamespace(
        id=0, start=0, text="gold blue", source="guide.txt", page=1, sha256="abc"
    )
    gold = dict(chunk=0, start=0, end=4, text="gold", margin=7)
    blue = dict(chunk=0, start=5, end=9, text="blue", margin=7)
    candidates = [gold, blue] if reason == "CONFLICT" else [gold]
    first = dict(slots=[query], candidates=[[witness, *candidates[1:]]], error=None)
    second = dict(slots=[query], candidates=[candidates], error=None)
    result = consensus(query, [chunk], first, second, 3)
    assert not result["accepted"] and result["reason"] == reason
