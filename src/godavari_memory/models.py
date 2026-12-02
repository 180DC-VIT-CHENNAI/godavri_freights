from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Event:
    """An event observed by ShiftMate, ordered by step in the shift."""

    step: int
    source: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class StrategyDecision:
    context: str
    recalled: list[str] = field(default_factory=list)
    escalate: bool = False
    confidence: float = 0.0
    reason: str = ""
