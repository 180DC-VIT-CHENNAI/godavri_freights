import re
from collections import Counter


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class Archive:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def add(self, line: str) -> None:
        self.lines.append(line)

    def search(self, query: str, limit: int = 5, entities: list[str] | None = None) -> list[str]:
        entities = entities or []
        q_tokens = _tokens(query)
        if not q_tokens and not entities:
            return self.lines[-limit:]
        q_counts = Counter(q_tokens)
        q_set = set(q_tokens)
        scored: list[tuple[float, int, str]] = []
        for idx, line in enumerate(self.lines):
            low = line.lower()
            l_tokens = _tokens(low)
            if not l_tokens:
                continue
            l_set = set(l_tokens)
            overlap = sum(min(q_counts[t], 1) for t in l_set & q_set)
            # bonus for exact entity mention
            entity_bonus = 0.0
            for ent in entities:
                if ent.lower() in low:
                    entity_bonus += 3.0
            # small bonus for ID-like tokens (ORD/SKU/Zone/Dock numbers)
            id_bonus = 0.0
            for t in q_set:
                if t.isdigit() and t in l_set:
                    id_bonus += 1.5
            score = overlap + entity_bonus + id_bonus
            if score > 0:
                scored.append((score, idx, line))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        return [line for _, _, line in scored[:limit]]
