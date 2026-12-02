# Participant guide

1. Read the [evaluator contract](contract.md).
2. Build an evaluation of your own on `data/shifts/`: accuracy at early, middle and late steps,
   how often a replaced fact reaches the context, escalation precision and recall, context tokens
   and latency, for your strategy and both baselines.
3. Improve `Strategy` until it holds up on shifts with wording and identifiers you have not seen.
4. Implement `voice.narrate` with ElevenLabs.

Report your measurements, design decisions and known failure modes in the pull request.
