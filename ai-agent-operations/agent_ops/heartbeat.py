"""Agent Liveliness and Watchdog Health Monitoring Module.

Tracks periodic agent heartbeats, detects unresponsive, dead, or stuck runaway
processes, and surfaces operational telemetry for supervisor daemons.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional


class AgentStatus(str, Enum):
    """Liveliness operational state."""
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    DEAD = "DEAD"
    RUNAWAY = "RUNAWAY"
    TERMINATED = "TERMINATED"


@dataclass
class HeartbeatPacket:
    """Payload emitted by an active agent process."""
    agent_id: str
    pid: int
    current_task: str
    step_index: int
    memory_mb: float = 0.0
    timestamp: float = field(default_factory=time.time)
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class AgentHealth:
    """Comprehensive health assessment of an agent."""
    agent_id: str
    status: AgentStatus
    last_seen: float
    seconds_since_heartbeat: float
    uptime: float
    current_task: str
    step_index: int
    memory_mb: float
    pid: int
    reason: str


@dataclass
class _AgentInternalRecord:
    first_seen: float
    last_packet: HeartbeatPacket
    last_step_advanced_time: float
    last_step_index: int
    terminated: bool = False


class HeartbeatMonitor:
    """Supervises agent heartbeats and evaluates operational health."""

    def __init__(
        self,
        warn_threshold_seconds: float = 10.0,
        dead_threshold_seconds: float = 30.0,
        stuck_threshold_seconds: float = 60.0,
        max_execution_seconds: Optional[float] = 3600.0,
    ):
        self.warn_threshold = warn_threshold_seconds
        self.dead_threshold = dead_threshold_seconds
        self.stuck_threshold = stuck_threshold_seconds
        self.max_execution = max_execution_seconds

        self._records: Dict[str, _AgentInternalRecord] = {}
        self._alert_hooks: List[Callable[[AgentHealth], None]] = []

    def register_alert_hook(self, hook: Callable[[AgentHealth], None]) -> None:
        """Adds a callback listener invoked whenever an agent enters an unhealthy state."""
        self._alert_hooks.append(hook)

    def _trigger_alerts(self, health: AgentHealth) -> None:
        if health.status in (AgentStatus.DEGRADED, AgentStatus.DEAD, AgentStatus.RUNAWAY):
            for hook in self._alert_hooks:
                try:
                    hook(health)
                except Exception:
                    pass  # Hooks must never compromise monitor integrity

    def record_heartbeat(
        self, packet: HeartbeatPacket, current_time: Optional[float] = None
    ) -> AgentHealth:
        """Records a heartbeat from an agent and evaluates immediate health."""
        now = time.time() if current_time is None else current_time
        # Normalize packet timestamp if not explicitly set
        if not packet.timestamp:
            packet.timestamp = now

        if packet.agent_id not in self._records:
            self._records[packet.agent_id] = _AgentInternalRecord(
                first_seen=now,
                last_packet=packet,
                last_step_advanced_time=now,
                last_step_index=packet.step_index,
                terminated=False,
            )
        else:
            record = self._records[packet.agent_id]
            record.terminated = False
            # Check if step has progressed
            if packet.step_index > record.last_step_index:
                record.last_step_advanced_time = now
                record.last_step_index = packet.step_index
            record.last_packet = packet

        return self.check_health(packet.agent_id, current_time=now)

    def deregister_agent(self, agent_id: str, mark_terminated: bool = True) -> Optional[AgentHealth]:
        """Marks an agent as gracefully terminated or removes it."""
        if agent_id not in self._records:
            return None

        record = self._records[agent_id]
        if mark_terminated:
            record.terminated = True
            health = AgentHealth(
                agent_id=agent_id,
                status=AgentStatus.TERMINATED,
                last_seen=record.last_packet.timestamp,
                seconds_since_heartbeat=0.0,
                uptime=record.last_packet.timestamp - record.first_seen,
                current_task=record.last_packet.current_task,
                step_index=record.last_packet.step_index,
                memory_mb=record.last_packet.memory_mb,
                pid=record.last_packet.pid,
                reason="Agent gracefully deregistered.",
            )
            return health
        else:
            del self._records[agent_id]
            return None

    def check_health(
        self, agent_id: str, current_time: Optional[float] = None
    ) -> AgentHealth:
        """Inspects single agent state against time thresholds."""
        now = time.time() if current_time is None else current_time

        if agent_id not in self._records:
            return AgentHealth(
                agent_id=agent_id,
                status=AgentStatus.DEAD,
                last_seen=0.0,
                seconds_since_heartbeat=float("inf"),
                uptime=0.0,
                current_task="unknown",
                step_index=0,
                memory_mb=0.0,
                pid=0,
                reason="Agent never registered with monitor.",
            )

        record = self._records[agent_id]
        packet = record.last_packet

        if record.terminated:
            return AgentHealth(
                agent_id=agent_id,
                status=AgentStatus.TERMINATED,
                last_seen=packet.timestamp,
                seconds_since_heartbeat=now - packet.timestamp,
                uptime=packet.timestamp - record.first_seen,
                current_task=packet.current_task,
                step_index=packet.step_index,
                memory_mb=packet.memory_mb,
                pid=packet.pid,
                reason="Agent marked terminated.",
            )

        since_heartbeat = max(0.0, now - packet.timestamp)
        uptime = max(0.0, now - record.first_seen)
        since_step_advanced = max(0.0, now - record.last_step_advanced_time)

        # 1. Check Dead threshold
        if since_heartbeat >= self.dead_threshold:
            health = AgentHealth(
                agent_id=agent_id,
                status=AgentStatus.DEAD,
                last_seen=packet.timestamp,
                seconds_since_heartbeat=since_heartbeat,
                uptime=uptime,
                current_task=packet.current_task,
                step_index=packet.step_index,
                memory_mb=packet.memory_mb,
                pid=packet.pid,
                reason=f"No heartbeat for {since_heartbeat:.1f}s (dead threshold: {self.dead_threshold}s)",
            )
            self._trigger_alerts(health)
            return health

        # 2. Check Runaway / Stuck Progress
        if since_step_advanced >= self.stuck_threshold:
            health = AgentHealth(
                agent_id=agent_id,
                status=AgentStatus.RUNAWAY,
                last_seen=packet.timestamp,
                seconds_since_heartbeat=since_heartbeat,
                uptime=uptime,
                current_task=packet.current_task,
                step_index=packet.step_index,
                memory_mb=packet.memory_mb,
                pid=packet.pid,
                reason=f"Step progress stalled at index {packet.step_index} for {since_step_advanced:.1f}s",
            )
            self._trigger_alerts(health)
            return health

        # 3. Check Max Execution Timeout
        if self.max_execution and uptime >= self.max_execution:
            health = AgentHealth(
                agent_id=agent_id,
                status=AgentStatus.RUNAWAY,
                last_seen=packet.timestamp,
                seconds_since_heartbeat=since_heartbeat,
                uptime=uptime,
                current_task=packet.current_task,
                step_index=packet.step_index,
                memory_mb=packet.memory_mb,
                pid=packet.pid,
                reason=f"Total agent execution duration exceeded budget ({uptime:.1f}s > {self.max_execution}s)",
            )
            self._trigger_alerts(health)
            return health

        # 4. Check Warn / Degraded threshold
        if since_heartbeat >= self.warn_threshold:
            health = AgentHealth(
                agent_id=agent_id,
                status=AgentStatus.DEGRADED,
                last_seen=packet.timestamp,
                seconds_since_heartbeat=since_heartbeat,
                uptime=uptime,
                current_task=packet.current_task,
                step_index=packet.step_index,
                memory_mb=packet.memory_mb,
                pid=packet.pid,
                reason=f"Missed expected cadence ({since_heartbeat:.1f}s >= warn threshold {self.warn_threshold}s)",
            )
            self._trigger_alerts(health)
            return health

        # 5. Healthy
        return AgentHealth(
            agent_id=agent_id,
            status=AgentStatus.HEALTHY,
            last_seen=packet.timestamp,
            seconds_since_heartbeat=since_heartbeat,
            uptime=uptime,
            current_task=packet.current_task,
            step_index=packet.step_index,
            memory_mb=packet.memory_mb,
            pid=packet.pid,
            reason="Heartbeat active within normal boundaries.",
        )

    def get_all_statuses(self, current_time: Optional[float] = None) -> Dict[str, AgentHealth]:
        """Returns health status report for all registered agents."""
        now = time.time() if current_time is None else current_time
        return {agent_id: self.check_health(agent_id, now) for agent_id in self._records}
