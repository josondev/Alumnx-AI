"""Unit tests for TokenUsage — no I/O, no mocks needed."""
from app.services.token_tracker import TokenUsage


def test_initial_state():
    t = TokenUsage()
    assert t.input_tokens == 0
    assert t.output_tokens == 0
    assert t.total_tokens == 0
    assert t.estimated_cost_usd == 0.0


def test_add_stage_accumulates():
    t = TokenUsage()
    t.add_stage("rag_chat", 400, 100)
    t.add_stage("sentiment", 30, 2)
    assert t.input_tokens == 430
    assert t.output_tokens == 102
    assert t.total_tokens == 532


def test_cost_calculation():
    t = TokenUsage()
    t.add_stage("chat", 1_000_000, 0)   # exactly 1M input tokens
    # cost = (1_000_000 / 1_000_000) * input_cost_per_1m
    from app.core.config import get_settings
    settings = get_settings()
    expected = settings.input_cost_per_1m
    assert abs(t.estimated_cost_usd - expected) < 0.000001


def test_to_dict_has_required_keys():
    t = TokenUsage()
    t.add_stage("rag", 100, 50)
    d = t.to_dict()
    assert "input_tokens" in d
    assert "output_tokens" in d
    assert "total_tokens" in d
    assert "estimated_cost_usd" in d
    assert "stages" in d
    assert "rag" in d["stages"]


def test_stages_recorded_correctly():
    t = TokenUsage()
    t.add_stage("embed", 200, 0)
    assert t.stages["embed"] == {"in": 200, "out": 0}
