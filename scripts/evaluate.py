"""Quick local evaluation on practice shifts.

Compares Strategy vs FullHistory vs SlidingWindow on the bundled shifts.
Metrics are heuristic (string checks against gold answers) but useful for iteration.
"""
import json
import re
import time
from pathlib import Path

from godavari_memory import Event, Strategy
from godavari_memory.baselines import FullHistory, SlidingWindow
from godavari_memory.tokens import count_tokens

ROOT = Path(__file__).resolve().parents[1]
SHIFTS = sorted((ROOT / "data" / "shifts").glob("shift_*.json"))


def load_shift(path: Path):
    data = json.loads(path.read_text())
    events = [Event(**e) for e in data["events"]]
    return data, events


def answer_ok(decision, q):
    ans = q["answer"].lower()
    ctx = (decision.context or "").lower()
    recalled = "\n".join(decision.recalled).lower()
    blob = ctx + "\n" + recalled

    # Escalation cases
    if "no record" in ans or "not known" in ans or "escalate" in ans:
        return decision.escalate is True and decision.confidence < 0.5

    # Must not escalate when answer is known
    if decision.escalate:
        return False

    # Price
    m = re.search(r"rs\s*([0-9]+)", ans)
    if "rs" in ans and m:
        return f"rs {m.group(1)}" in blob

    # Cancelled
    if "cancelled" in ans:
        return "status cancelled" in blob

    # Active
    if "active" in ans:
        return "status active" in blob

    # Dock
    m = re.search(r"dock\s*(\d+)", ans)
    if "dock" in ans and m:
        return f"dock {m.group(1)}" in blob

    # Zone hold/lift
    if "hold" in ans and "lifted" not in ans:
        return "dispatch on hold" in blob
    if "lifted" in ans or "allowed" in ans:
        return "dispatch hold lifted" in blob

    return True


def superseded_fact_used(decision, q):
    # Heuristic: if answer expects a new price/cancelled/lifted but old marker appears.
    # For this simple check, flag obvious contradictions.
    ctx = decision.context.lower()
    ans = q["answer"].lower()
    # old price appears but new price also expected (hard to know old; skip)
    # cancelled expected but active present for same order
    m = re.search(r"(ord-\d+)", ans)
    if m and "cancelled" in ans:
        ord_id = m.group(1)
        if f"{ord_id} status active" in ctx and f"{ord_id} status cancelled" in ctx:
            return True
    return False


def eval_strategy(name, make_strategy):
    total = correct = escalations = bad_escalations = 0
    superseded = 0
    latencies = []
    ctx_tokens = []
    by_stage = {"early": [0, 0], "mid": [0, 0], "late": [0, 0]}

    for path in SHIFTS:
        data, events = load_shift(path)
        questions = data["questions"]
        max_step = max(e["step"] for e in data["events"])
        for q in questions:
            step = q["step"]
            ev = [e for e in events if e.step <= step]
            strat = make_strategy()
            t0 = time.perf_counter()
            d = strat.build_context(ev, q["question"])
            latencies.append(time.perf_counter() - t0)
            ctx_tokens.append(count_tokens(d.context))
            total += 1
            ok = answer_ok(d, q)
            correct += int(ok)
            if d.escalate:
                escalations += 1
                ans = q["answer"].lower()
                if not ("no record" in ans or "not known" in ans or "escalate" in ans):
                    bad_escalations += 1
            if superseded_fact_used(d, q):
                superseded += 1

            ratio = step / max_step
            stage = "early" if ratio <= 0.34 else "mid" if ratio <= 0.67 else "late"
            by_stage[stage][1] += 1
            by_stage[stage][0] += int(ok)

    return {
        "strategy": name,
        "accuracy": correct / total if total else 0,
        "total": total,
        "correct": correct,
        "escalations": escalations,
        "bad_escalations": bad_escalations,
        "superseded_fact_uses": superseded,
        "avg_context_tokens": sum(ctx_tokens) / len(ctx_tokens) if ctx_tokens else 0,
        "max_context_tokens": max(ctx_tokens) if ctx_tokens else 0,
        "avg_latency_s": sum(latencies) / len(latencies) if latencies else 0,
        "max_latency_s": max(latencies) if latencies else 0,
        "stages": {k: (v[0], v[1], (v[0] / v[1] if v[1] else 0)) for k, v in by_stage.items()},
    }


def main():
    results = [
        eval_strategy("Strategy (ours)", lambda: Strategy()),
        eval_strategy("FullHistory baseline", lambda: FullHistory()),
        eval_strategy("SlidingWindow baseline", lambda: SlidingWindow()),
    ]
    for r in results:
        print(f"\n== {r['strategy']}")
        print(f"accuracy: {r['correct']}/{r['total']} = {r['accuracy']:.2%}")
        print(f"stages (correct/total/acc): {r['stages']}")
        print(f"escalations: {r['escalations']} (bad: {r['bad_escalations']})")
        print(f"superseded-fact uses: {r['superseded_fact_uses']}")
        print(f"context tokens avg/max: {r['avg_context_tokens']:.1f}/{r['max_context_tokens']}")
        print(f"latency avg/max (s): {r['avg_latency_s']:.4f}/{r['max_latency_s']:.4f}")


if __name__ == "__main__":
    main()
