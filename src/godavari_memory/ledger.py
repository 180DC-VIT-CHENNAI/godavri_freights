from .extract import Fact


class FactLedger:
    def __init__(self) -> None:
        self.current: dict[tuple[str, str], Fact] = {}
        self.history: dict[tuple[str, str], list[Fact]] = {}

    def apply(self, fact: Fact) -> None:
        key = (fact.entity, fact.attribute)
        self.history.setdefault(key, []).append(fact)
        cur = self.current.get(key)
        if cur is None or str(fact.step) >= str(cur.step):
            self.current[key] = fact

    def entities(self) -> set[str]:
        return {e for e, _ in self.current}

    def facts_for(self, entity: str) -> list[Fact]:
        return sorted((f for (e, _), f in self.current.items() if e == entity), key=lambda f: f.step)

    @staticmethod
    def render(f: Fact) -> str:
        return f.evidence

    def all_current(self) -> list[Fact]:
        return sorted(self.current.values(), key=lambda f: -f.step)
