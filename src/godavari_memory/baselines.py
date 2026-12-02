from .models import Event, StrategyDecision
from .tokens import count_tokens


def _line(e: Event) -> str:
    return f"[{e.step}] {e.source}: {e.text}"


class FullHistory:
    WORKING_CONTEXT_TOKENS = 6_000

    def build_context(self, events: list[Event], question: str) -> StrategyDecision:
        return StrategyDecision("\n".join(_line(e) for e in events), confidence=0.5, reason="full history")


class SlidingWindow:
    WORKING_CONTEXT_TOKENS = 6_000

    def build_context(self, events: list[Event], question: str) -> StrategyDecision:
        lines, used = [], 0
        for e in reversed(events):
            c = count_tokens(_line(e) + "\n")
            if used + c > self.WORKING_CONTEXT_TOKENS:
                break
            lines.append(_line(e))
            used += c
        return StrategyDecision("\n".join(reversed(lines)), confidence=0.5, reason="sliding window")
