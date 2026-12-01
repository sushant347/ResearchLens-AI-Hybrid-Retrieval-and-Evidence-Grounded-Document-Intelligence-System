from types import SimpleNamespace

import pytest

from rag.recovery import recover
from rag.v5.verifier import extract


def check(question, answer, *lines):
    class Model:
        def predict(self, query, chunks, budget):
            predictions = []
            for chunk in chunks:
                pos = chunk.text.find(answer)
                if pos >= 0:
                    predictions.append(dict(chunk=chunk.id, text=answer, start=pos,
                                            end=pos+len(answer), margin=9))
            return predictions
    chunks = [SimpleNamespace(id=str(i), source="memo", page=1, start=0, text=line)
              for i, line in enumerate(lines)]
    return recover(extract(Model(), question, chunks, 256), chunks, 6)


def test_permission_polarity():
    result = check("Does Delta permit rowing?", "rowing", "Delta does not allow rowing.")
    assert result["answer"].startswith("No.")
    assert not check("Does Delta allow rowing?", "rowing", "Delta permits rowing.",
                     "Delta does not allow rowing.")["accepted"]


@pytest.mark.parametrize("line", ["Delta does not permit skating.", "Echo permits rowing.",
                                  "Delta allows rowing only if accompanied."])
def test_unrelated_permission(line):
    assert not check("Does Delta allow rowing?", "rowing", line)["accepted"]


def test_color_conflict():
    question = "Which hue is the Delta lid?"
    assert check(question, "blue", "The Delta lid is blue.")["accepted"]
    assert not check(question, "blue", "The Delta lid is blue.", "The Delta lid is red.")["accepted"]
    assert not check(question, "blue", "The Delta lid is heavy and the box is blue.")["accepted"]


def test_measurement_binding():
    assert check("How heavy is the box?", "9 kg", "The hall holds 50 seats. Its box weighs 9 kg.")["accepted"]
    assert not check("How heavy is the box?", "9 cm", "The box is 9 cm wide.")["accepted"]


def test_complete_response():
    result = check("Which hue is the Delta lid and who built it?", "blue", "The Delta lid is blue.")
    assert not result["accepted"] and not result["spans"]
