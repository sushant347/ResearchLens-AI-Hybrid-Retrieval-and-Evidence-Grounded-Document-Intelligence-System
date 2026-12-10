"""Preserve negative reader findings separately from retrieval counts."""

import json
from zipfile import ZipFile

from scripts.check_run_archives import DOCS


def counts(data, profile):
    rows = data["rows"]
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate reader decision")
    out = []
    for supported, field, metric in (
        (True, "grounded", "grounded"),
        (False, "accepted", "unsupported"),
    ):
        selected = [r[profile][field] for r in rows if r["answerable"] is supported]
        summary = data["summary"][profile][metric]
        if any(type(v) is not bool for v in selected) or (
            sum(selected),
            len(selected),
        ) != (summary["count"], summary["total"]):
            raise ValueError(f"{profile}: inconsistent {metric} decisions")
        out.append(sum(selected))
    return tuple(out)


def verify():
    with ZipFile(DOCS / "week07_consensus_runs.zip") as z:
        reports = [
            json.loads(z.read(name))
            for name in z.namelist()
            if name.startswith("consensus-regression/")
        ]
    expected = {"base": (149, 0), "3": (151, 22), "oracle": (152, 22)}
    for profile, target in expected.items():
        result = tuple(
            map(sum, zip(*(counts(d, profile) for d in reports), strict=True))
        )
        if len(reports) != 7 or result != target:
            raise ValueError(f"Week 7 {profile} outcome mismatch")
    return expected


if __name__ == "__main__":
    print(verify())
