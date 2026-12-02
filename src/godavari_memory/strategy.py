import re

from .archive import Archive
from .extract import SKU, ZONE, canonical_order, extract
from .ledger import FactLedger
from .models import Event, StrategyDecision
from .tokens import count_tokens


class Strategy:
    WORKING_CONTEXT_TOKENS = 6_000
    MAX_RECALLS = 2
    RECALL_TOKENS = 1_500

    def __init__(self) -> None:
        self.ledger = FactLedger()
        self.archive = Archive()
        self._seen = 0

    def build_context(self, events: list[Event], question: str) -> StrategyDecision:
        for e in events[self._seen:]:
            for f in extract(e):
                self.ledger.apply(f)
            self.archive.add(f"[{e.step}] {e.source}: {e.text}")
        self._seen = max(self._seen, len(events))

        asked = self._entities(question)
        known = [a for a in asked if a in self.ledger.entities()]
        lines = ["FACTS:"] + [self.ledger.render(f) for a in known for f in self.ledger.facts_for(a)]
        lines.append("RECENT EVENTS:")
        recent, used = [], count_tokens("\n".join(lines))
        for e in reversed(events):
            line = f"[{e.step}] {e.source}: {e.text}"
            if used + count_tokens(line) > self.WORKING_CONTEXT_TOKENS:
                break
            recent.append(line)
            used += count_tokens(line)
        context = "\n".join(lines + recent[::-1])
        recalled = self.archive.search(question)

        confidence = 0.8 if known else 0.3
        return StrategyDecision(context, recalled, escalate=confidence > 0.5, confidence=confidence,
                                reason="ledger + recent events")

    def _entities(self, question: str) -> list[str]:
        found = [f"SKU-{m}" for m in SKU.findall(question)] + canonical_order(question)
        found += [f"Zone {z}" for z in ZONE.findall(question)]
        found += [e for e in self.ledger.entities() if re.search(rf"\b{re.escape(e)}\b", question)]
        return list(dict.fromkeys(found))
