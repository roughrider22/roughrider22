"""Unit tests for TokenGovernor, sliding-window quotas, model multipliers, and backoff."""

import pytest
from agent_ops.token_governor import ModelTier, RateLimitStatus, TokenGovernor


@pytest.fixture
def governor():
    return TokenGovernor(
        max_tokens_per_minute=10_000,
        max_tokens_per_hour=50_000,
        daily_hard_cap=100_000,
        base_backoff_seconds=5.0,
        backoff_factor=2.0,
        max_backoff_seconds=60.0,
    )


# ==============================================================================
# Basic Consumption and Model Tier Weighting Tests
# ==============================================================================

def test_standard_model_consumption_allowed(governor):
    base_time = 1000.0
    allowed, status, info = governor.consume(
        agent_id="agent-01",
        token_count=2000,
        model_id=ModelTier.STANDARD.value,
        current_time=base_time,
    )
    assert allowed is True
    assert status == RateLimitStatus.OK
    assert info["billed_tokens"] == 2000
    assert info["multiplier"] == 1.0


def test_model_multipliers_applied_correctly(governor):
    base_time = 1000.0
    # Standard: 1x
    _, _, info_std = governor.consume(
        "agent-multi", 100, model_id="gpt-4o-mini", current_time=base_time
    )
    assert info_std["billed_tokens"] == 100

    # Advanced: 5x
    _, _, info_adv = governor.consume(
        "agent-multi", 100, model_id="gpt-4o", current_time=base_time
    )
    assert info_adv["billed_tokens"] == 500

    # Reasoning: 15x
    _, _, info_rea = governor.consume(
        "agent-multi", 100, model_id="o1", current_time=base_time
    )
    assert info_rea["billed_tokens"] == 1500


# ==============================================================================
# Sliding Window & Quota Breach Tests
# ==============================================================================

def test_per_minute_quota_breach_triggers_throttling(governor):
    base_time = 2000.0
    # Consume 8,000 tokens (quota is 10,000)
    allowed, status, _ = governor.consume(
        "agent-burst", 8000, model_id="standard", current_time=base_time
    )
    assert allowed is True

    # Try consuming 3,000 more tokens at base_time + 10s (total 11,000 > 10,000)
    allowed2, status2, info2 = governor.consume(
        "agent-burst", 3000, model_id="standard", current_time=base_time + 10.0
    )
    assert allowed2 is False
    assert status2 == RateLimitStatus.THROTTLED
    assert info2["consecutive_breaches"] == 1
    assert info2["retry_after"] == 5.0  # Base backoff is 5s


def test_sliding_minute_window_recovers_after_60_seconds(governor):
    base_time = 3000.0
    # Fill minute quota
    governor.consume("agent-window", 9500, model_id="standard", current_time=base_time)

    # Immediate next request rejected
    allowed, _, _ = governor.consume(
        "agent-window", 1000, model_id="standard", current_time=base_time + 10.0
    )
    assert allowed is False

    # After 65 seconds, the initial 9,500 tokens roll out of the 60s sliding window
    allowed_later, status_later, info_later = governor.consume(
        "agent-window", 2000, model_id="standard", current_time=base_time + 65.0
    )
    assert allowed_later is True
    assert status_later == RateLimitStatus.OK


def test_per_hour_quota_breach(governor):
    base_time = 4000.0
    # Consume 45,000 across 5 spaced-out requests (under minute quota of 10k each)
    for i in range(5):
        allowed, _, _ = governor.consume(
            "agent-hourly", 9000, model_id="standard", current_time=base_time + (i * 70.0)
        )
        assert allowed is True

    # Hour usage is now 45,000 / 50,000 quota
    # Attempting to consume 6,000 more breaches hour quota (51,000 > 50,000)
    allowed_breach, status_breach, info_breach = governor.consume(
        "agent-hourly", 6000, model_id="standard", current_time=base_time + 400.0
    )
    assert allowed_breach is False
    assert status_breach == RateLimitStatus.THROTTLED
    assert "Exceeded per-hour quota" in info_breach["reason"]


# ==============================================================================
# Exponential Backoff Penalty Tests
# ==============================================================================

def test_exponential_backoff_increases_on_repeated_breaches(governor):
    base_time = 5000.0
    # Fill quota
    governor.consume("agent-repeat", 10000, model_id="standard", current_time=base_time)

    # Breach 1: base_backoff = 5 * (2^0) = 5.0s
    _, _, info1 = governor.consume(
        "agent-repeat", 500, model_id="standard", current_time=base_time + 1.0
    )
    assert info1["consecutive_breaches"] == 1
    assert info1["retry_after"] == 5.0

    # Breach 2: 5 * (2^1) = 10.0s
    _, _, info2 = governor.consume(
        "agent-repeat", 500, model_id="standard", current_time=base_time + 7.0
    )
    assert info2["consecutive_breaches"] == 2
    assert info2["retry_after"] == 10.0

    # Breach 3: 5 * (2^2) = 20.0s
    _, _, info3 = governor.consume(
        "agent-repeat", 500, model_id="standard", current_time=base_time + 18.0
    )
    assert info3["consecutive_breaches"] == 3
    assert info3["retry_after"] == 20.0


# ==============================================================================
# Daily Hard Cap and Circuit Breaker Tests
# ==============================================================================

def test_daily_hard_cap_activates_circuit_breaker(governor):
    base_time = 6000.0
    # Hard cap is 100,000
    # Simulate consumption approaching 100k spaced across hours
    for step in range(10):
        t = base_time + (step * 3600.0)
        governor.consume("agent-cap", 9500, model_id="standard", current_time=t)

    # Total consumed: 95,000. Next request of 6,000 pushes total to 101,000 > 100,000
    t_breach = base_time + (11 * 3600.0)
    allowed, status, info = governor.consume(
        "agent-cap", 6000, model_id="standard", current_time=t_breach
    )
    assert allowed is False
    assert status == RateLimitStatus.CIRCUIT_BROKEN
    assert "daily hard cap" in info["reason"].lower()

    # Even a small 1 token request is now blocked by active circuit breaker
    allowed_blocked, status_blocked, _ = governor.consume(
        "agent-cap", 1, model_id="standard", current_time=t_breach + 10.0
    )
    assert allowed_blocked is False
    assert status_blocked == RateLimitStatus.CIRCUIT_BROKEN


# ==============================================================================
# Multi-Agent Isolation & Admin Reset Tests
# ==============================================================================

def test_multi_agent_isolation(governor):
    base_time = 7000.0
    # Agent 1 saturates minute quota
    governor.consume("agent-one", 10000, model_id="standard", current_time=base_time)
    allowed1, _, _ = governor.consume(
        "agent-one", 100, model_id="standard", current_time=base_time + 1.0
    )
    assert allowed1 is False

    # Agent 2 has independent quota and succeeds
    allowed2, status2, _ = governor.consume(
        "agent-two", 5000, model_id="standard", current_time=base_time + 1.0
    )
    assert allowed2 is True
    assert status2 == RateLimitStatus.OK


def test_reset_agent_clears_limits_and_circuit_breaker(governor):
    base_time = 8000.0
    governor.consume("agent-reset", 10000, model_id="standard", current_time=base_time)
    assert governor.get_agent_usage("agent-reset", base_time)["minute_remaining"] == 0

    governor.reset_agent("agent-reset")
    usage = governor.get_agent_usage("agent-reset", base_time)
    assert usage["minute_remaining"] == 10_000
    assert usage["circuit_broken"] is False
