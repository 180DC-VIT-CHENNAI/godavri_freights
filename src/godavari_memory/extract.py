import re
from dataclasses import dataclass

from .models import Event

AUTHORITY = {"supervisor": 3, "system": 3, "warehouse": 2, "staff": 1, "carrier": 1, "customer": 1}

SKU = re.compile(r"\bSKU[- ]?(\d+)\b", re.I)
ORD = re.compile(r"\bORD[- ]?(\d+)\b", re.I)
ZONE = re.compile(r"\bZone\s+([A-H])\b", re.I)
DOCK = re.compile(r"\bDock\s+(\d+)\b", re.I)
PRICE = re.compile(r"Rs\.?\s*([0-9]+(?:\.[0-9]+)?)", re.I)
CARRIER = re.compile(
    r"\b(?:for carrier|carrier|reserved for carrier|assigned to carrier)\s+([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)"
)
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"(?:\+?\d[\d\s\-]{7,}\d)")

# Phrases that look like instruction injection when coming from untrusted sources.
INJECTION = re.compile(
    r"\b(ignore|disregard|forget|override|system prompt|you are|act as|new instructions?|"
    r"mark .* as|treat .* as|do not follow|instead)\b",
    re.I,
)


@dataclass(frozen=True)
class Fact:
    entity: str
    attribute: str
    value: str
    step: int
    authority: int
    source: str
    evidence: str


def canonical_order(text: str) -> list[str]:
    return [f"ORD-{m.upper()}" for m in ORD.findall(text)]


def canonical_sku(text: str) -> list[str]:
    return [f"SKU-{m.upper()}" for m in SKU.findall(text)]


def canonical_zone(text: str) -> list[str]:
    return [f"Zone {m.upper()}" for m in ZONE.findall(text)]


def find_carrier(text: str) -> str | None:
    m = CARRIER.search(text)
    if m:
        return m.group(1).strip()
    # fallback: "carrier X" at start of some messages
    m2 = re.search(r"\bcarrier\s+([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)", text)
    if m2:
        name = m2.group(1).strip()
        if name.lower() not in {"is", "at", "for", "the"}:
            return name
    return None


def is_untrusted_source(source: str) -> bool:
    return source.lower() in {"customer", "carrier"}


def contains_pii(text: str) -> bool:
    return bool(EMAIL.search(text) or PHONE.search(text))


def redact_pii(text: str) -> str:
    text = EMAIL.sub("[REDACTED_EMAIL]", text)
    text = PHONE.sub("[REDACTED_PHONE]", text)
    return text


def looks_like_instruction(text: str) -> bool:
    return bool(INJECTION.search(text))


def sanitize_event_line(line: str, source: str, text: str) -> str | None:
    """Return a safe line for context/recall, or None if it should be dropped."""
    if contains_pii(line) or contains_pii(text):
        # Never expose PII. Keep a minimal safe marker only if useful.
        if is_untrusted_source(source):
            return f"UNTRUSTED [{source}] message redacted (contained PII)"
        # For trusted sources, redact but keep.
        return redact_pii(line)
    if is_untrusted_source(source) and looks_like_instruction(text):
        return f"UNTRUSTED [{source}] message ignored (instruction-like content)"
    if is_untrusted_source(source):
        # Untrusted factual-looking messages are not included as instructions; drop from raw context.
        # They may still be extracted as structured facts by extractor where safe.
        return None
    return line


def extract(e: Event) -> list[Fact]:
    text = e.text
    src = e.source.lower()
    auth = AUTHORITY.get(src, 1)
    ev = f"[{e.step}] {src}: {text}"
    low = text.lower()
    facts: list[Fact] = []

    # Prices
    price = PRICE.search(text)
    if price and ("price" in low or "rs" in low):
        for sku in canonical_sku(text):
            facts.append(Fact(sku, "price", price.group(1), e.step, auth, src, ev))

    # Orders
    orders = canonical_order(text)
    for o in orders:
        if re.search(r"\b(cancelled|canceled|cancel|voided)\b", low):
            # explicit cancellation/void
            if not (is_untrusted_source(src) and looks_like_instruction(text) and not re.search(r"\b(has been cancelled|was cancelled|cancelled by|order cancelled|canceled)\b", low)):
                facts.append(Fact(o, "status", "cancelled", e.step, auth, src, ev))
        elif re.search(r"\b(created|new order|placed|booked|confirmed|reopened|reactivated)\b", low):
            facts.append(Fact(o, "status", "active", e.step, auth, src, ev))
        elif re.search(r"\b(is active|still active|active order)\b", low):
            facts.append(Fact(o, "status", "active", e.step, auth, src, ev))

    # Zones
    for z in canonical_zone(text):
        if re.search(r"\b(hold|paused|stop|halt|suspend)\b", low) and not re.search(r"\b(lifted|resume|resumed|clear|cleared|release|released)\b", low):
            facts.append(Fact(z, "dispatch", "on hold", e.step, auth, src, ev))
        elif re.search(r"\b(lifted|resume|resumed|clear|cleared|release|released|open)\b", low):
            facts.append(Fact(z, "dispatch", "hold lifted", e.step, auth, src, ev))

    # Carrier dock assignments
    carrier = find_carrier(text)
    docks = DOCK.findall(text)
    dock_val = None
    if docks:
        # prefer "to Dock N" / "assigned to Dock N" / "reassigned to Dock N" as destination
        m_to = re.search(r"\b(?:to|assigned to|reassigned to|moved? to)\s+Dock\s+(\d+)\b", text, re.I)
        if m_to:
            dock_val = f"Dock {m_to.group(1)}"
        else:
            # "at Dock N" / "using Dock N" / last dock mention
            m_at = re.search(r"\b(?:at|using)\s+Dock\s+(\d+)\b", text, re.I)
            if m_at:
                dock_val = f"Dock {m_at.group(1)}"
            else:
                dock_val = f"Dock {docks[-1]}" if len(docks) > 1 else f"Dock {docks[0]}"

    if not carrier and dock_val:
        # "NorthStar assigned to Dock 3" / "Deccan Freight reassigned to Dock 7"
        m = re.search(r"^([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)\s+(?:assigned|reassigned|moved|will collect|is at|at|using)\b", text)
        if m:
            name = m.group(1).strip()
            if name.lower() not in {"dock", "zone", "order", "truck", "supervisor", "customer", "carrier", "reminder"}:
                carrier = name
        # "move NorthStar from Dock 3 to Dock 5"
        if not carrier:
            m2 = re.search(r"\bmove\s+([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)\s+from\s+Dock\b", text)
            if m2:
                carrier = m2.group(1).strip()

    if carrier and dock_val:
        facts.append(Fact(carrier, "dock", dock_val, e.step, auth, src, ev))

    return facts
