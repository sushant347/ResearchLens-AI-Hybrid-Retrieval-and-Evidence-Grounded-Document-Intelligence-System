from types import SimpleNamespace

import pytest

from rag.v5.verifier import decide, extract


class Fake:
    def predict(self, question, chunks, budget):
        return [dict(chunk=c.id, start=0, end=3, margin=7) for c in chunks]


def check(question, *texts, model=Fake()):
    chunks = [SimpleNamespace(text=t, id=str(i), page=1, source="a", start=10)
              for i,t in enumerate(texts)]
    return decide(extract(model, question, chunks, 256), chunks, 3)


def test_context_and_provenance():
    result = check("How many bags does Cedar hold?", "Cedar holds 12 individual bags.")
    assert result["accepted"] and result["spans"][0]["evidence_id"].startswith("a:p1:10-")


@pytest.mark.parametrize("text", ["Elm holds 12 bags.", "Cedar holds 12 crates.",
                                  "Cedar holds 12 crates while Elm holds 12 bags."])
def test_wrong_binding(text):
    assert not check("How many bags does Cedar hold?", text)["accepted"]


def test_binary_conflict_and_polarity():
    q = "Does Cedar allow smoking?"
    assert check(q, "Cedar does not allow smoking.")["answer"].startswith("No.")
    assert not check(q, "Cedar allows smoking.", "Cedar does not allow smoking.")["accepted"]


def test_multipart():
    question = "Who manages Cedar and how many bags does Cedar hold?"
    assert not check(question, "Rita Lee manages Cedar.")["accepted"]
    assert len(check(question, "Rita Lee manages Cedar.", "Cedar holds 12 bags.")["spans"]) == 2


def test_failed_model():
    class Broken:
        def predict(self, *args):
            raise RuntimeError("unavailable")
    assert check("Who manages Cedar?", "Rita Lee manages Cedar.", model=Broken())["reason"] == "qa_unavailable"
