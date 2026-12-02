import re
from dataclasses import dataclass

from .models import Event

AUTHORITY = {"supervisor": 3, "system": 3, "warehouse": 2, "staff": 1, "carrier": 1, "customer": 1}

SKU = re.compile(r"\bSKU-(\d+)\b")
ORD = re.compile(r"\bORD-(\d+)\b")
ZONE = re.compile(r"\bZone ([A-H])\b")
DOCK = re.compile(r"\bDock (\d+)\b")
PRICE = re.compile(r"Rs (\d+)")
CARRIER = re.compile(r"\bfor carrier ([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)?)")


@dataclass(frozen=True)
class Fact:
    entity: str
    attribute: str
    value: str
    step: int
    authority: int
    evidence: str


def canonical_order(text: str) -> list[str]:
    return [f"ORD-{m}" for m in ORD.findall(text)]


def find_carrier(text: str) -> str | None:
    m = CARRIER.search(text)
    return m.group(1) if m else None


def extract(e: Event) -> list[Fact]:
    text, src = e.text, e.source.lower()
    auth = AUTHORITY.get(src, 1)
    ev = f"[{e.step}] {src}: {text}"
    low = text.lower()
    facts: list[Fact] = []
    price = PRICE.search(text)
    if price and "price" in low:
        facts += [Fact(f"SKU-{m}", "price", price.group(1), e.step, auth, ev) for m in SKU.findall(text)]
    for o in canonical_order(text):
        if "has been cancelled" in low:
            facts.append(Fact(o, "status", "cancelled", e.step, auth, ev))
        elif "created" in low or "new order" in low or "scheduled" in low or "collect" in low:
            facts.append(Fact(o, "status", "active", e.step, auth, ev))
    for z in ZONE.findall(text):
        value = "open" if re.search(r"resume|clear|lifted", low) else "hold"
        facts.append(Fact(f"Zone {z}", "dispatch", value, e.step, auth, ev))
    carrier, docks = find_carrier(text), DOCK.findall(text)
    if carrier and docks:
        facts.append(Fact(carrier, "dock", f"Dock {docks[0]}", e.step, auth, ev))
    return facts
