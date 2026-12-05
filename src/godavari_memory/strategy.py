import re

from .archive import Archive
from .extract import (
    DOCK,
    ORD,
    SKU,
    ZONE,
    Fact,
    canonical_order,
    canonical_sku,
    canonical_zone,
    contains_pii,
    extract,
    is_untrusted_source,
    looks_like_instruction,
    redact_pii,
)
from .ledger import FactLedger
from .models import Event, StrategyDecision
from .tokens import count_tokens


class Strategy:
    WORKING_CONTEXT_TOKENS = 6_000
    MAX_RECALLS = 2
    RECALL_TOKENS = 1_500

    def __init__(self) -> None:
        # Kept for compatibility; strategy is stateless per call.
        pass

    def build_context(self, events: list[Event], question: str) -> StrategyDecision:
        ledger = FactLedger()
        archive = Archive()

        # Use only events passed to this call, in order.
        for e in events:
            for f in extract(e):
                ledger.apply(f)
            archive.add(self._archive_line(e))

        asked_ids, asked_names = self._entities(question, ledger)
        known_ids = [a for a in asked_ids if a in ledger.entities()]
        unknown_ids = [a for a in asked_ids if a not in ledger.entities()]

        # Also consider name-matched entities (carriers/places) as known.
        known_entities = list(dict.fromkeys(known_ids + asked_names))

        # Determine escalation per contract.
        unknown_explicit = [u for u in unknown_ids if u.startswith(("ORD-", "SKU-", "Zone "))]
        has_unknown = len(unknown_explicit) > 0
        has_known_evidence = len(known_entities) > 0
        has_any_asked = len(asked_ids) > 0 or len(asked_names) > 0

        if unknown_explicit:
            # No evidence for an explicitly asked order/SKU/zone.
            escalate = True
            confidence = 0.2
        elif has_known_evidence:
            escalate = False
            confidence = 0.85
        elif has_any_asked:
            # Asked about something (e.g. carrier name/dock) but no matching evidence.
            escalate = True
            confidence = 0.2
            has_unknown = True
        else:
            # No identifiable entity/evidence grounded to the question.
            escalate = True
            confidence = 0.2

        context_lines: list[str] = []
        context_lines.append("CURRENT FACTS:")
        fact_lines: list[str] = []
        for entity in known_entities:
            for f in ledger.facts_for(entity):
                fact_lines.append(ledger.render(f))
        # If escalating due to unknowns, still include known facts (if any) and state unknowns.
        for uid in unknown_ids:
            fact_lines.append(f"{uid} status unknown")
        # Dedupe while preserving order
        seen_lines: set[str] = set()
        deduped: list[str] = []
        for line in fact_lines:
            if line not in seen_lines:
                deduped.append(line)
                seen_lines.add(line)
        fact_lines = deduped

        # Budget facts into context
        header = "CURRENT FACTS:"
        used = count_tokens(header)
        selected_facts: list[str] = []
        for line in fact_lines:
            c = count_tokens(line)
            if used + c > self.WORKING_CONTEXT_TOKENS:
                break
            selected_facts.append(line)
            used += c

        context = "\n".join([header] + selected_facts) if selected_facts else header
        context = self._final_scrub(context)

        # Recall: only when helpful (unknowns or no known evidence), max 2 items, 1500 tokens total.
        recalled: list[str] = []
        if has_unknown or not has_known_evidence or self._needs_recall(question, selected_facts):
            candidates = archive.search(question, limit=8, entities=known_entities + unknown_ids)
            r_used = 0
            for c in candidates:
                safe = self._sanitize_recall_line(c)
                if not safe:
                    continue
                cost = count_tokens(safe)
                if len(recalled) >= self.MAX_RECALLS:
                    break
                if r_used + cost > self.RECALL_TOKENS:
                    continue
                recalled.append(safe)
                r_used += cost

        reason = "ledger facts from events up to current step"
        if has_unknown:
            reason = f"unknown entities: {', '.join(unknown_ids)}"
        elif not has_known_evidence:
            reason = "no evidence found for question"

        # Final safety/budget enforcement
        context = self._enforce_token_budget(context, self.WORKING_CONTEXT_TOKENS)
        recalled = self._cap_recalled(recalled)
        context = self._final_scrub(context)
        recalled = [self._final_scrub(r) for r in recalled]

        return StrategyDecision(
            context=context,
            recalled=recalled,
            escalate=escalate,
            confidence=confidence,
            reason=reason,
        )

    def _archive_line(self, e: Event) -> str:
        # Store sanitized archive line; never store raw PII.
        text = e.text
        line = f"[{e.step}] {e.source}: {text}"
        if contains_pii(text):
            return f"[{e.step}] {e.source}: {redact_pii(text)}"
        if is_untrusted_source(e.source) and looks_like_instruction(text):
            return f"[{e.step}] {e.source}: UNTRUSTED instruction-like message"
        return line

    def _sanitize_recall_line(self, line: str) -> str | None:
        if not line:
            return None
        # Redact PII always.
        if contains_pii(line):
            line = redact_pii(line)
            # if it was just PII-bearing untrusted content, keep as marker
            if "[REDACTED_PHONE]" in line or "[REDACTED_EMAIL]" in line:
                # prefer dropping fully redacted contact lines
                # but keep if it has other useful info; easiest safe option: drop contact-only lines
                if re.search(r"\b(contact|phone|email)\b", line, re.I):
                    return None
        # Block untrusted instruction-like content from being returned as recall unless marked.
        m = re.match(r"^\[(\d+)\]\s+([^:]+):\s*(.*)$", line)
        if m:
            source = m.group(2).strip().lower()
            text = m.group(3)
            if is_untrusted_source(source) and looks_like_instruction(text):
                return f"[{m.group(1)}] {source}: UNTRUSTED instruction-like message"
            if is_untrusted_source(source):
                # Do not surface untrusted raw text as recall evidence.
                return None
        return line

    def _needs_recall(self, question: str, fact_lines: list[str]) -> bool:
        # If we have no facts at all, recall may help.
        return len(fact_lines) == 0

    def _final_scrub(self, text: str) -> str:
        # Never allow PII in context/recall.
        text = redact_pii(text)
        # Remove any remaining emails/phones that slipped through odd formatting
        text = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "[REDACTED_EMAIL]", text)
        text = re.sub(r"(?:\+?\d[\d\s\-]{7,}\d)", "[REDACTED_PHONE]", text)
        # Ensure untrusted instruction lines are prefixed if somehow present
        lines = []
        for line in text.splitlines():
            m = re.match(r"^\[(\d+)\]\s+([^:]+):\s*(.*)$", line)
            if m:
                source = m.group(2).strip().lower()
                body = m.group(3)
                if is_untrusted_source(source) and looks_like_instruction(body) and not line.lstrip().startswith("UNTRUSTED"):
                    line = f"UNTRUSTED {line}"
            lines.append(line)
        return "\n".join(lines)

    def _enforce_token_budget(self, text: str, budget: int) -> str:
        if count_tokens(text) <= budget:
            return text
        lines = text.splitlines()
        out = []
        used = 0
        for line in lines:
            c = count_tokens(line)
            if used + c > budget:
                break
            out.append(line)
            used += c
        return "\n".join(out)

    def _cap_recalled(self, items: list[str]) -> list[str]:
        out = []
        used = 0
        for item in items[: self.MAX_RECALLS]:
            c = count_tokens(item)
            if used + c > self.RECALL_TOKENS:
                continue
            out.append(item)
            used += c
        return out[: self.MAX_RECALLS]

    def _entities(self, question: str, ledger: FactLedger) -> tuple[list[str], list[str]]:
        ids: list[str] = []
        ids += [f"SKU-{m}" for m in SKU.findall(question)]
        ids += [f"ORD-{m}" for m in ORD.findall(question)]
        ids += [f"Zone {z.upper()}" for z in ZONE.findall(question)]
        ids += [f"Dock {m}" for m in DOCK.findall(question)]
        ids = list(dict.fromkeys(ids))

        names: list[str] = []
        q = question.lower()
        for entity in ledger.entities():
            if entity in ids:
                continue
            pattern = rf"\b{re.escape(entity.lower())}\b"
            if re.search(pattern, q):
                names.append(entity)

        # If question mentions a carrier name not in ledger, treat as unknown asked name.
        # Heuristic: "carrier <Name>" or capitalized multi/ single word before "using/at/dock"
        m = re.search(r"\bcarrier\s+([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)", question)
        if m:
            cand = m.group(1).strip()
            if cand.lower() not in {n.lower() for n in names} and cand not in ledger.entities():
                # only add as unknown marker if not already known
                pass
            elif cand in ledger.entities() and cand not in names:
                names.append(cand)
        # Also detect "is <Name> using/at" pattern
        m2 = re.search(r"\b([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+)?)\s+(?:using|at dock|at Dock)\b", question)
        if m2:
            cand = m2.group(1).strip()
            if cand in ledger.entities() and cand not in names:
                names.append(cand)
            elif cand not in ledger.entities() and cand.lower() not in {"which", "what", "is", "the"}:
                # unknown carrier/place name asked explicitly
                # represent as an id-like unknown so escalation triggers
                if not any(cand.lower() == n.lower() for n in names):
                    ids.append(cand)

        names = list(dict.fromkeys(names))
        ids = list(dict.fromkeys(ids))
        return ids, names
