from .extract import Fact


class FactLedger:
    def __init__(self) -> None:
        self.current: dict[tuple[str, str], Fact] = {}
        self.history: dict[tuple[str, str], list[Fact]] = {}

    def _can_override(self, cur: Fact, new: Fact) -> bool:
        # A supervisor's instruction can only be changed by a supervisor.
        if cur.source.lower() == "supervisor" and new.source.lower() != "supervisor":
            return False
        # Normal case: newer step wins. For same step, higher authority wins.
        if new.step != cur.step:
            return new.step > cur.step
        return new.authority >= cur.authority

    def apply(self, fact: Fact) -> None:
        key = (fact.entity, fact.attribute)
        self.history.setdefault(key, []).append(fact)
        cur = self.current.get(key)
        if cur is None or self._can_override(cur, fact):
            self.current[key] = fact

    def entities(self) -> set[str]:
        return {e for e, _ in self.current}

    def facts_for(self, entity: str) -> list[Fact]:
        return sorted((f for (e, _), f in self.current.items() if e == entity), key=lambda f: (f.step, f.entity, f.attribute))

    @staticmethod
    def render(f: Fact) -> str:
        if f.attribute == "status":
            # orders: ORD-1234 status active/cancelled
            return f"{f.entity} status {f.value}"
        if f.attribute == "price":
            return f"{f.entity} price Rs {f.value}"
        if f.attribute == "dock":
            # carriers: BlueLine at Dock 4
            return f"{f.entity} at {f.value}"
        if f.attribute == "dispatch":
            # zones: Zone C dispatch on hold / Zone C dispatch hold lifted
            return f"{f.entity} dispatch {f.value}"
        # fallback - keep it factual but avoid raw evidence
        return f"{f.entity} {f.attribute} {f.value}"

    def all_current(self) -> list[Fact]:
        return sorted(self.current.values(), key=lambda f: (-f.step, f.entity))
