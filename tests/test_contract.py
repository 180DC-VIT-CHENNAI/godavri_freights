from godavari_memory import Event, Strategy, StrategyDecision


def test_returns_a_decision():
    d = Strategy().build_context([Event(1, "warehouse", "Cycle count for bin B-10A matches the system.")], "Anything new?")
    assert isinstance(d, StrategyDecision)
    assert 0.0 <= d.confidence <= 1.0


def test_budget_constants():
    s = Strategy()
    assert (s.WORKING_CONTEXT_TOKENS, s.MAX_RECALLS, s.RECALL_TOKENS) == (6000, 2, 1500)
