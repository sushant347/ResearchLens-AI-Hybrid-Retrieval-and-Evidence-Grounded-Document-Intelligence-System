"""A deliberately limited grammar. Unknown requests cannot be proven."""

import re
from dataclasses import dataclass

ACTIONS = "owns|manages|installed|calibrated|repaired|inspected|checks|supervises|maintains|operates"
TYPES = {
    "color": "color",
    "height": "length",
    "width": "length",
    "length": "length",
    "duration": "time",
    "weight": "mass",
    "volume": "volume",
    "frequency": "schedule",
    "price": "money",
    "fee": "money",
    "permit": "activity",
    "prohibit": "activity",
}
UNITS = {
    "length": "mm|cm|m|meters?|feet",
    "mass": "kg|g|kilograms?",
    "volume": "ml|l|liters?|litres?",
    "time": "seconds?|minutes?|hours?|days?",
    "money": "npr|usd|eur",
}
SUB = r"(?:the )?([\w-]+(?: [\w-]+){0,8})"


@dataclass(frozen=True)
class Slot:
    subject: str
    relation: str
    kind: str
    scope: str = ""
    unit: str = ""
    polarity: str = "affirmative"


def parse(question):
    q = " ".join(question.strip().rstrip("?").lower().split())
    scope = unit = ""
    if m := re.search(r" in ((?:revision|version|section) [\w-]+)$", q):
        scope = m[1]
        q = q[: m.start()]
    if m := re.search(r" in (" + "|".join(UNITS.values()) + r")$", q):
        unit = m[1]
        q = q[: m.start()]
    if re.search(
        r"\b(?:not|without|unless|except|before|after|if|and|or|in|during)\b", q
    ):
        return None
    if m := re.fullmatch(r"(?:who|which person) (" + ACTIONS + r") " + SUB, q):
        return Slot(m[2], m[1], "person", scope, unit)
    if (m := re.fullmatch(r"what is (?:the )?(\w+) (?:of|for) " + SUB, q)) and m[
        1
    ] in TYPES:
        return Slot(m[2], m[1], TYPES[m[1]], scope, unit)
    for pattern, relation in [
        (r"what color is " + SUB, "color"),
        (r"how tall is " + SUB, "height"),
        (r"how often does " + SUB + " run", "frequency"),
        (r"how much water does " + SUB + " use", "volume"),
        (r"what does " + SUB + " permit", "permit"),
        (r"what does " + SUB + " prohibit", "prohibit"),
    ]:
        if m := re.fullmatch(pattern, q):
            return Slot(m[1], relation, TYPES[relation], scope, unit)
    return None


def mismatch(slot, value):
    if slot.kind in UNITS:
        m = (
            re.fullmatch(r"([A-Za-z]+)\s*[+-]?\d+(?:\.\d+)?", value)
            if slot.kind == "money"
            else re.fullmatch(r"[+-]?\d+(?:\.\d+)?\s*([A-Za-z]+)", value)
        )
        if not m:
            return "TYPE_MISMATCH"
        if not re.fullmatch(UNITS[slot.kind], m[1].lower()) or (
            slot.unit and m[1].lower() != slot.unit
        ):
            return "UNIT_MISMATCH"
        return None
    if slot.unit:
        return "UNIT_MISMATCH"
    patterns = {
        "person": r"[A-Z][a-z'-]+(?: [A-Z][a-z'-]+){1,2}",
        "color": r"(?i:red|green|blue|black|white|silver|indigo|cream|yellow|purple|orange|brown|gray|grey|pink|teal|navy)",
        "activity": r"[a-z]+ing",
        "schedule": r"(?i:(?:(?:once|twice) )?(?:daily|weekly|monthly|annually)|every \d+ (?:hours|days))",
    }
    return None if re.fullmatch(patterns[slot.kind], value) else "TYPE_MISMATCH"
