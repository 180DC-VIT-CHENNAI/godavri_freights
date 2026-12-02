# Godavari Freight: The Night Shift Forgets

Godavari Freight runs its warehouses at night with an AI assistant called ShiftMate. A shift brings
hundreds of events: warehouse updates, supervisor instructions, carrier notices and customer messages.
Old and new versions of the same fact sit side by side, and ShiftMate has to answer from what is
still true.

Your job is the memory and context strategy behind ShiftMate: `Strategy.build_context` in
`src/godavari_memory/strategy.py` and everything it uses.

- [Challenge brief](docs/challenge.md)
- [Evaluator contract](docs/contract.md): read this first
- [Participant guide](docs/participant-guide.md)

## Run
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

`src/godavari_memory/baselines.py` has the full-history and sliding-window baselines to compare
against. `frontend/` holds a visual demo (`python -m http.server 5173 --directory frontend`).

## ElevenLabs (required for the final PR)
Implement `voice.narrate` (see the contract) and use it in the product, for example a spoken
handover briefing. Never commit a key.

Extra features are welcome. Submit through the pull request template.
