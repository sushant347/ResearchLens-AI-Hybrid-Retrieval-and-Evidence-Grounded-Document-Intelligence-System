from types import SimpleNamespace

import pytest

from rag.v2.documents import load_corpus
from rag.v7.bundle import answer
from rag.v7.hierarchy import ContextIndex


def ask(root, q):
    pages = load_corpus(root)[0]
    chunks = [
        SimpleNamespace(source=p.source, page=p.page, start=0, end=len(p.text))
        for p in pages
    ]
    return answer(
        q,
        ContextIndex(pages, root),
        chunks,
        {"error": None, "slots": [], "candidates": []},
        6,
    )


def test_alias_must_have_antecedent_and_citation(tmp_path):
    path = tmp_path / "test.txt"
    path.write_text("Spar (also called Bar).\nIts length is 10 cm.")
    result = ask(tmp_path, "What is the length of Bar?")
    assert result["answer"] == "10 cm" and result["evidence"][0]["parent"]["start"] == 0
    path.write_text("Spar (also called Bar).\n# Rail\nIts length is 10 cm.")
    assert not ask(tmp_path, "What is the length of Bar?")["accepted"]


def test_conflicting_definitions(tmp_path):
    (tmp_path / "test.txt").write_text("Cove means shelter.\nCove means opening.")
    assert not ask(tmp_path, "What does Cove mean?")["accepted"]


def test_keep_qualifier_and_require_complete_slot(tmp_path):
    (tmp_path / "test.txt").write_text(
        "# Orchard\nAccess: permitted only when staffed.\n# Mill\nAccess: forbidden."
    )
    assert (
        ask(tmp_path, "Access for Orchard?")["answer"] == "permitted only when staffed"
    )
    assert not ask(tmp_path, "Access for Mill and what is price for Orchard?")[
        "accepted"
    ]


@pytest.mark.parametrize("version,unit", [(2, "kg"), (1, "g")])
def test_invalid_operands(tmp_path, version, unit):
    for name, v, u in [("Elm", 1, "kg"), ("Oak", version, unit)]:
        (tmp_path / f"{name}.txt").write_text(
            f"# Revision {v}\nUnit | Weight ({u})\n{name} | -4"
        )
    assert not ask(tmp_path, "Compare weight of Elm with weight of Oak")["accepted"]


def test_ordered_difference(tmp_path):
    (tmp_path / "scale.txt").write_text("Item | Weight (kg)\nOak | -2\nElm | 3")
    for left, right, expected in [("Elm", "Oak", "5 kg"), ("Oak", "Elm", "-5 kg")]:
        result = ask(tmp_path, f"Compare weight of {left} with weight of {right}")
        assert result["answer"] == expected and len(result["evidence"]) == 2
