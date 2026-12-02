# Challenge brief

## Situation

Godavari Freight operates multiple warehouses and relies on an AI assistant called ShiftMate during night shifts. ShiftMate reads warehouse-system updates, supervisor messages, carrier notices, and customer amendments. It answers staff questions and helps prepare dispatch lists.

A typical shift contains 120 or more events across ten hours. As the shift progresses, old and new versions of the same fact can remain side by side. ShiftMate may then treat a cancelled order as active, use an old product price, or follow an instruction that has been replaced.

## Your task

Build an improved context and memory strategy for ShiftMate. For each question, decide what belongs in working context, what should be compressed or moved into searchable memory, and what should no longer be treated as current.

Your strategy should:

- Select relevant information from the event stream.
- Resolve updates so newer valid facts supersede older facts.
- Optionally search older memory when the current context is insufficient.
- Compare with full-history and recent sliding-window baselines.
- Measure accuracy at different stages and superseded-fact usage.
- Escalate when information is unclear or confidence is insufficient.
- Construct context within 2 seconds on the reference laptop, excluding model time.

## Operating constraints

- The answering model and system prompt are fixed.
- Working context: at most 6,000 tokens.
- Recall: at most twice per question, with a separate 1,500-token budget.
- Only events available up to the current step may be used.
- Supervisor escalation is allowed, but unnecessary escalations have a cost.

## Evaluation concepts

The evaluator will score answer correctness, freshness, unsupported certainty, escalation quality, latency, and token usage. It will also inspect whether an answer used a fact that the event stream had already superseded.

Do not optimize by leaking future events into state, bypassing the fixed answering model, or treating every historical event as current.
