"""Token Usage Governor and Sliding-Window Rate Limiter for Autonomous Agents.

Monitors real-time token consumption across sliding minute and hour windows,
enforces daily circuit-breakers, normalizes usage by model pricing tiers,
and calculates exponential backoff penalties upon quota breaches.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple


class ModelTier(str, Enum):
    """Model categorization with cost weighting multipliers."""
    STANDARD = "standard"    # e.g., gpt-4o-mini, haiku (1.0x)
    ADVANCED = "advanced"    # e.g., gpt-4o, sonnet-3.5 (5.0x)
    REASONING = "reasoning"  # e.g., o1, o3-mini, opus (15.0x)


MODEL_TIER_MULTIPLIERS: Dict[str, float] = {
    ModelTier.STANDARD.value: 1.0,
    ModelTier.ADVANCED.value: 5.0,
    ModelTier.REASONING.value: 15.0,
    # Common model aliases
    "gpt-4o-mini": 1.0,
    "claude-3-haiku": 1.0,
    "gpt-4o": 5.0,
    "claude-3-5-sonnet": 5.0,
    "claude-3-7-sonnet": 5.0,
    "o1": 15.0,
    "o3-mini": 15.0,
    "claude-3-opus": 15.0,
}


class RateLimitStatus(str, Enum):
    """Rate limit status states."""
    OK = "OK"
    THROTTLED = "THROTTLED"
    CIRCUIT_BROKEN = "CIRCUIT_BROKEN"


@dataclass
class TokenUsageEvent:
    """Record of individual token consumption."""
    timestamp: float
    raw_tokens: int
    billed_tokens: int
    model_id: str


@dataclass
class AgentUsageState:
    """Tracks consumption and penalty states for a single agent."""
    history: List[TokenUsageEvent] = field(default_factory=list)
    consecutive_breaches: int = 0
    throttled_until: float = 0.0
    circuit_broken: bool = False
    total_daily_billed: int = 0
    day_start_timestamp: float = 0.0


class TokenGovernor:
    """Controls token expenditure using multi-tiered sliding windows."""

    def __init__(
        self,
        max_tokens_per_minute: int = 60_000,
        max_tokens_per_hour: int = 500_000,
        daily_hard_cap: int = 2_000_000,
        base_backoff_seconds: float = 5.0,
        backoff_factor: float = 2.0,
        max_backoff_seconds: float = 300.0,
        custom_multipliers: Optional[Dict[str, float]] = None,
    ):
        self.per_minute_quota = max_tokens_per_minute
        self.per_hour_quota = max_tokens_per_hour
        self.daily_hard_cap = daily_hard_cap
        self.base_backoff_seconds = base_backoff_seconds
        self.backoff_factor = backoff_factor
        self.max_backoff_seconds = max_backoff_seconds

        self.multipliers = dict(MODEL_TIER_MULTIPLIERS)
        if custom_multipliers:
            self.multipliers.update(custom_multipliers)

        self._agents: Dict[str, AgentUsageState] = {}

    def get_multiplier(self, model_id: str) -> float:
        """Resolves token multiplier for a model ID or tier name."""
        lowered = model_id.lower().strip()
        if lowered in self.multipliers:
            return self.multipliers[lowered]
        for key, val in self.multipliers.items():
            if key in lowered:
                return val
        return 1.0

    def _get_agent_state(self, agent_id: str, current_time: float) -> AgentUsageState:
        if agent_id not in self._agents:
            self._agents[agent_id] = AgentUsageState(day_start_timestamp=current_time)
        state = self._agents[agent_id]

        # Reset daily counters if 24 hours (86400s) elapsed since day start
        if current_time - state.day_start_timestamp >= 86400:
            state.total_daily_billed = 0
            state.circuit_broken = False
            state.day_start_timestamp = current_time

        return state

    def _prune_history(self, state: AgentUsageState, current_time: float) -> None:
        """Removes usage events older than 1 hour (3600 seconds)."""
        cutoff = current_time - 3600.0
        state.history = [evt for evt in state.history if evt.timestamp >= cutoff]

    def _calculate_window_usage(
        self, state: AgentUsageState, window_seconds: float, current_time: float
    ) -> int:
        cutoff = current_time - window_seconds
        return sum(evt.billed_tokens for evt in state.history if evt.timestamp >= cutoff)

    def calculate_backoff(self, breach_count: int) -> float:
        """Computes exponential backoff seconds based on breach count."""
        backoff = self.base_backoff_seconds * (self.backoff_factor ** (breach_count - 1))
        return min(backoff, self.max_backoff_seconds)

    def check_rate_limit(
        self,
        agent_id: str,
        token_count: int,
        model_id: str = "standard",
        current_time: Optional[float] = None,
    ) -> Tuple[bool, RateLimitStatus, Dict]:
        """Pre-evaluates whether requested token consumption would breach quotas."""
        now = time.time() if current_time is None else current_time
        state = self._get_agent_state(agent_id, now)
        self._prune_history(state, now)

        multiplier = self.get_multiplier(model_id)
        billed_tokens = int(token_count * multiplier)

        # 1. Check Circuit Breaker (Daily Hard Cap)
        if state.circuit_broken:
            return False, RateLimitStatus.CIRCUIT_BROKEN, {
                "agent_id": agent_id,
                "reason": "Daily hard cap breached. Circuit breaker activated.",
                "retry_after": 86400.0 - (now - state.day_start_timestamp),
                "billed_tokens": billed_tokens,
                "total_daily_billed": state.total_daily_billed,
                "daily_hard_cap": self.daily_hard_cap,
            }

        if state.total_daily_billed + billed_tokens > self.daily_hard_cap:
            return False, RateLimitStatus.CIRCUIT_BROKEN, {
                "agent_id": agent_id,
                "reason": "Action exceeds daily hard cap limit.",
                "retry_after": 86400.0 - (now - state.day_start_timestamp),
                "billed_tokens": billed_tokens,
                "total_daily_billed": state.total_daily_billed,
                "daily_hard_cap": self.daily_hard_cap,
            }

        # 2. Check Throttled Window
        if now < state.throttled_until:
            wait_time = state.throttled_until - now
            return False, RateLimitStatus.THROTTLED, {
                "agent_id": agent_id,
                "reason": f"Agent is throttled due to quota breach.",
                "retry_after": round(wait_time, 2),
                "consecutive_breaches": state.consecutive_breaches,
            }

        # 3. Check Minute Quota
        minute_usage = self._calculate_window_usage(state, 60.0, now)
        if minute_usage + billed_tokens > self.per_minute_quota:
            return False, RateLimitStatus.THROTTLED, {
                "agent_id": agent_id,
                "reason": f"Exceeded per-minute quota ({minute_usage + billed_tokens} > {self.per_minute_quota})",
                "current_minute_usage": minute_usage,
                "requested_tokens": billed_tokens,
                "quota": self.per_minute_quota,
            }

        # 4. Check Hour Quota
        hour_usage = self._calculate_window_usage(state, 3600.0, now)
        if hour_usage + billed_tokens > self.per_hour_quota:
            return False, RateLimitStatus.THROTTLED, {
                "agent_id": agent_id,
                "reason": f"Exceeded per-hour quota ({hour_usage + billed_tokens} > {self.per_hour_quota})",
                "current_hour_usage": hour_usage,
                "requested_tokens": billed_tokens,
                "quota": self.per_hour_quota,
            }

        return True, RateLimitStatus.OK, {
            "agent_id": agent_id,
            "billed_tokens": billed_tokens,
            "remaining_minute": self.per_minute_quota - (minute_usage + billed_tokens),
            "remaining_hour": self.per_hour_quota - (hour_usage + billed_tokens),
            "remaining_daily": self.daily_hard_cap - (state.total_daily_billed + billed_tokens),
        }

    def consume(
        self,
        agent_id: str,
        token_count: int,
        model_id: str = "standard",
        current_time: Optional[float] = None,
    ) -> Tuple[bool, RateLimitStatus, Dict]:
        """Consumes tokens or records quota breach with exponential backoff."""
        now = time.time() if current_time is None else current_time
        allowed, status, info = self.check_rate_limit(agent_id, token_count, model_id, now)

        state = self._get_agent_state(agent_id, now)
        multiplier = self.get_multiplier(model_id)
        billed_tokens = int(token_count * multiplier)

        if not allowed:
            if status == RateLimitStatus.CIRCUIT_BROKEN:
                state.circuit_broken = True
                return False, status, info

            # Increment breach count and apply exponential backoff
            state.consecutive_breaches += 1
            backoff = self.calculate_backoff(state.consecutive_breaches)
            state.throttled_until = now + backoff

            info["retry_after"] = round(backoff, 2)
            info["consecutive_breaches"] = state.consecutive_breaches
            return False, status, info

        # Allowed: record event and reset breach counter gradually
        event = TokenUsageEvent(
            timestamp=now,
            raw_tokens=token_count,
            billed_tokens=billed_tokens,
            model_id=model_id,
        )
        state.history.append(event)
        state.total_daily_billed += billed_tokens

        # Reset breach counter if agent was operating cleanly
        if state.consecutive_breaches > 0 and now > state.throttled_until:
            state.consecutive_breaches = 0

        info["billed_tokens"] = billed_tokens
        info["multiplier"] = multiplier
        return True, RateLimitStatus.OK, info

    def get_agent_usage(self, agent_id: str, current_time: Optional[float] = None) -> Dict:
        """Retrieves comprehensive token usage metrics for an agent."""
        now = time.time() if current_time is None else current_time
        state = self._get_agent_state(agent_id, now)
        self._prune_history(state, now)

        minute_usage = self._calculate_window_usage(state, 60.0, now)
        hour_usage = self._calculate_window_usage(state, 3600.0, now)

        return {
            "agent_id": agent_id,
            "minute_usage": minute_usage,
            "minute_remaining": max(0, self.per_minute_quota - minute_usage),
            "hour_usage": hour_usage,
            "hour_remaining": max(0, self.per_hour_quota - hour_usage),
            "daily_total_billed": state.total_daily_billed,
            "daily_remaining": max(0, self.daily_hard_cap - state.total_daily_billed),
            "is_throttled": now < state.throttled_until,
            "throttled_until": state.throttled_until,
            "consecutive_breaches": state.consecutive_breaches,
            "circuit_broken": state.circuit_broken,
        }

    def reset_agent(self, agent_id: str) -> None:
        """Administrative reset of an agent's rate limits and circuit breaker."""
        if agent_id in self._agents:
            del self._agents[agent_id]
