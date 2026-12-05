import argparse
import json
from pathlib import Path

from .models import Event
from .strategy import Strategy
from .voice import narrate


def build_handover_text(events: list[Event], question: str = "Give end-of-shift handover summary") -> str:
    # Build a compact briefing from current canonical facts.
    strategy = Strategy()
    decision = strategy.build_context(events, question)
    lines = [line for line in decision.context.splitlines() if line.strip()]
    facts = [l for l in lines if l != "CURRENT FACTS:"]
    if not facts:
        return "ShiftMate handover: no active facts recorded for this shift."
    # Keep it short and spoken-friendly.
    top = facts[:20]
    return "ShiftMate end of shift handover. Current facts. " + ". ".join(top) + "."


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a spoken ShiftMate handover briefing.")
    parser.add_argument("--shift", required=True, help="Path to shift JSON file")
    parser.add_argument("--out", default="handover.mp3", help="Output MP3 path")
    parser.add_argument("--text-only", action="store_true", help="Print briefing text without calling ElevenLabs")
    args = parser.parse_args()

    data = json.loads(Path(args.shift).read_text())
    events = [Event(**e) for e in data["events"]]
    text = build_handover_text(events)
    print(text)
    if args.text_only:
        return
    audio = narrate(text)
    Path(args.out).write_bytes(audio)
    print(f"Wrote {args.out} ({len(audio)} bytes)")


if __name__ == "__main__":
    main()
