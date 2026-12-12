"""An accepted wrong answer also breaks the recorded all-abstain result."""

import json
from zipfile import ZipFile

from scripts.check_reader_outcomes import counts
from scripts.check_run_archives import DOCS


def verify_abstentions(data):
    if counts(data, "E5-3") != (0, 0) or any(
        r["E5-3"]["accepted"] is not False for r in data["rows"]
    ):
        raise ValueError("E5 did not abstain on every row")
    return sum(r["answerable"] for r in data["rows"]), sum(
        not r["answerable"] for r in data["rows"]
    )


def verify():
    with ZipFile(DOCS / "week08_runs.zip") as z:
        pairs = [
            verify_abstentions(json.loads(z.read(n)))
            for n in z.namelist()
            if n.startswith("regression/")
        ]
    totals = tuple(map(sum, zip(*pairs, strict=True)))
    if len(pairs) != 7 or totals != (190, 163):
        raise ValueError("Week 8 comparison population mismatch")
    return totals


if __name__ == "__main__":
    print(verify())
