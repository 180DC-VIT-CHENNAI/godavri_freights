import difflib


class Archive:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def add(self, line: str) -> None:
        self.lines.append(line)

    def search(self, query: str, limit: int = 5) -> list[str]:
        scored = [(difflib.SequenceMatcher(None, query.lower(), line.lower()).ratio(), line) for line in self.lines]
        scored.sort(reverse=True)
        return [line for _, line in scored[:limit]]
