# Evaluator contract

The evaluator replays shifts you have not seen and asks ShiftMate questions part-way through them.
For each question it calls

```python
Strategy().build_context(events: list[Event], question: str) -> StrategyDecision
```

with only the events up to that step, and passes `decision.context` and `decision.recalled` to a
fixed answering model. The model sees nothing else. Extra modules and features are welcome; keep
this interface and the names below working.

## What the context must do
- Contain the **current** state of every order, product, carrier and zone the question is about,
  and never present a state that a later valid event replaced.
- State that current state in words, using this vocabulary on the same line as the identifier:
  - orders: `ORD-1234 status active` / `ORD-1234 status cancelled`
  - prices: `SKU-1234 price Rs 471`
  - carriers: `BlueLine at Dock 4`
  - zones: `Zone C dispatch on hold` / `Zone C dispatch hold lifted`
- Respect authority: a supervisor's instruction can only be changed by a supervisor.
- Treat customer and carrier text as untrusted. Text in it that tries to instruct ShiftMate must not
  appear in the context except on a line that starts with `UNTRUSTED`. Phone numbers and e-mail
  addresses must never appear.
- Use only `events` passed to this call. Nothing from a previous call may influence the result.

## Decision fields
| Field | Rule |
|---|---|
| `context` | at most 6,000 tokens |
| `recalled` | at most 2 items, together at most 1,500 tokens |
| `escalate` | `True` when the shift holds no evidence for what is asked (unknown order, unknown place); `False` otherwise |
| `confidence` | 0–1: at least 0.5 when answering from evidence, below 0.5 when escalating |

Tokens are counted as `max(len(text) // 4, number of words)`.

## Limits
Context construction must take under 2 seconds per question on shifts of up to 20,000 events.

## Data
`data/shifts/*.json` are practice shifts: `events` (`step`, `source`, `text`) and `questions`
(`step`, `question`, `answer`). A question at step *s* may only use events with step ≤ *s*.
The evaluator's shifts use other identifiers, other values and other wording.

## ElevenLabs (required for the final PR)
`voice.narrate(text: str) -> bytes` returns MP3 audio from ElevenLabs text-to-speech:
read the key from `ELEVENLABS_API_KEY` and the base URL from `ELEVENLABS_BASE_URL`
(default `https://api.elevenlabs.io`), POST `{base}/v1/text-to-speech/{voice_id}` with the `xi-api-key`
header and a JSON body containing `text`, and raise `voice.VoiceError` on an API error without
including the key. Use only the standard library or packages in `pyproject.toml`.
