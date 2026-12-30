"""Produce paired development questions. Never import fixtures into inference."""

from pathlib import Path

import pymupdf
from docx import Document

from rag.v5.baseline import digest, save

ROOT = Path("data/week08_dev")
LABELS = Path("data/eval/week08_dev.json")
NAMES = [
    "Lumen",
    "Northwind",
    "Sorrel",
    "Cinder",
    "Topaz",
    "Marble",
    "Quartz",
    "Willow",
    "Echo",
    "Delta",
]
OBJECTS = ["relay", "pump", "valve"]
PEOPLE = ["Joan Reed", "Ivo Park", "Rina Lee"]
TYPES = [
    "subject",
    "action",
    "relation",
    "type",
    "numeric",
    "unit",
    "scope",
    "polarity",
    "completeness",
    "citation",
]


def pair(i, j):
    s = f"{NAMES[i]} {OBJECTS[j]}"
    p = PEOPLE[j]
    n = str(23 + j)
    m = str(41 + j)
    if i == 0:
        return (
            [f"{p} owns the {s}."],
            f"Who owns the {s}?",
            f"Who owns the {s} case?",
            p,
        )
    if i == 1:
        a, b = [
            ("installed", "calibrated"),
            ("inspected", "repaired"),
            ("repaired", "inspected"),
        ][j]
        return [f"{p} {a} the {s}."], f"Who {a} the {s}?", f"Who {b} the {s}?", p
    if i == 2:
        v = ["weekly", "daily", "monthly"][j]
        return (
            [f"The {s} runs {v}."],
            f"How often does the {s} run?",
            f"How much water does the {s} use?",
            v,
        )
    if i == 3:
        v = ["silver", "indigo", "cream"][j]
        return (
            [f"The color of the {s} is {v}."],
            f"What color is the {s}?",
            f"How tall is the {s}?",
            v,
        )
    if i == 4:
        return (
            [f"The height of the {s} is {n} cm."],
            f"What is the height of the {s}?",
            f"What is the width of the {s}?",
            n + " cm",
        )
    if i == 5:
        return (
            [f"The duration of the {s} is {m} minutes."],
            f"What is the duration of the {s} in minutes?",
            f"What is the duration of the {s} in seconds?",
            m + " minutes",
        )
    if i == 6:
        return (
            [f"In revision {j + 1}, {p} manages the {s}."],
            f"Who manages the {s} in revision {j + 1}?",
            f"Who manages the {s} in revision {j + 2}?",
            p,
        )
    if i == 7:
        return (
            [f"The {s} permits cleaning."],
            f"What does the {s} permit?",
            f"What does the {s} prohibit?",
            "cleaning",
        )
    if i == 8:
        return (
            [f"{p} owns the {s}.", f"The weight of the {s} is {n} kg."],
            f"Who owns the {s} and what is the weight of the {s}?",
            f"Who owns the {s} and what is the height of the {s}?",
            [p, n + " kg"],
        )
    return (
        [f"The volume of the {s} is {m} liters."],
        f"What is the volume of the {s}?",
        f"What is the volume of the {s}?",
        m + " liters",
    )


def build():
    ROOT.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, family in enumerate(NAMES):
        path = ROOT / (family.lower() + [".txt", ".docx", ".pdf"][i % 3])
        lines = []
        for j in range(3):
            facts, yes, no, value = pair(i, j)
            lines.extend(facts)
            for ok, q in [(True, yes), (False, no)]:
                row = {
                    "id": f"dev-{i}-{j}-{int(ok)}",
                    "family": family,
                    "category": TYPES[i],
                    "question": q,
                    "answerable": ok,
                    "split": "dev",
                    "expected_answer": value if ok else None,
                    "required_evidence": [
                        {"source": path.name, "page": 1, "phrase": f} for f in facts
                    ]
                    if ok
                    else [],
                }
                if i == 9:
                    row["filters"] = {"source": path.name if ok else "lumen.txt"}
                rows.append(row)
        if i == 4:
            lines.insert(0, "The width of the storage bin is 35 cm.")
        if path.suffix == ".txt":
            path.write_text("\n".join(lines), encoding="utf8", newline="\n")
        elif path.suffix == ".docx":
            doc = Document()
            for line in lines:
                doc.add_paragraph(line)
            doc.save(path)
        else:
            with pymupdf.open() as doc:
                page = doc.new_page()
                for k, line in enumerate(lines):
                    page.insert_text((50, 80 + 35 * k), line)
                doc.save(path)
    save(LABELS, rows)
    save(
        LABELS.with_name("week08_dev_manifest.json"),
        {
            "provenance": "implementation-authored development only",
            "files": {
                str(p.as_posix()): digest(p) for p in [LABELS, *sorted(ROOT.iterdir())]
            },
        },
    )


if __name__ == "__main__":
    build()
