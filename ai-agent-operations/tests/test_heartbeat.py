"""Unit tests for HeartbeatMonitor, agent liveliness, stuck detection, and status reporting."""

import pytest
from agent_ops.heartbeat import (
    AgentHealth,
    AgentStatus,
    HeartbeatMonitor,
    HeartbeatPacket,
)


@pytest.fixture
def monitor():
    return HeartbeatMonitor(
        warn_threshold_seconds=10.0,
        dead_threshold_seconds=30.0,
        stuck_threshold_seconds=60.0,
        max_execution_seconds=300.0,
    )


# ==============================================================================
# Heartbeat Registration & Health Status Tests
# ==============================================================================

def test_heartbeat_registration_and_healthy_status(monitor):
    base_time = 1000.0
    packet = HeartbeatPacket(
        agent_id="agent-worker-1",
        pid=12345,
        current_task="indexing_files",
        step_index=1,
        memory_mb=128.5,
        timestamp=base_time,
    )

    health = monitor.record_heartbeat(packet, current_time=base_time)
    assert health.status == AgentStatus.HEALTHY
    assert health.agent_id == "agent-worker-1"
    assert health.pid == 12345
    assert health.current_task == "indexing_files"
    assert health.step_index == 1
    assert health.memory_mb == 128.5
    assert health.seconds_since_heartbeat == 0.0


def test_agent_degraded_when_warn_threshold_breached(monitor):
    base_time = 2000.0
    packet = HeartbeatPacket(
        agent_id="agent-worker-2",
        pid=12346,
        current_task="training_epoch",
        step_index=2,
        timestamp=base_time,
    )
    monitor.record_heartbeat(packet, current_time=base_time)

    # At base_time + 12s (> 10s warn threshold, < 30s dead threshold)
    health = monitor.check_health("agent-worker-2", current_time=base_time + 12.0)
    assert health.status == AgentStatus.DEGRADED
    assert "warn threshold" in health.reason
    assert health.seconds_since_heartbeat == 12.0


def test_agent_dead_when_dead_threshold_breached(monitor):
    base_time = 3000.0
    packet = HeartbeatPacket(
        agent_id="agent-worker-3",
        pid=12347,
        current_task="syncing_db",
        step_index=3,
        timestamp=base_time,
    )
    monitor.record_heartbeat(packet, current_time=base_time)

    # At base_time + 35s (> 30s dead threshold)
    health = monitor.check_health("agent-worker-3", current_time=base_time + 35.0)
    assert health.status == AgentStatus.DEAD
    assert "dead threshold" in health.reason
    assert health.seconds_since_heartbeat == 35.0


def test_unregistered_agent_returns_dead(monitor):
    health = monitor.check_health("nonexistent-agent", current_time=1000.0)
    assert health.status == AgentStatus.DEAD
    assert "never registered" in health.reason


# ==============================================================================
# Stuck & Runaway Agent Detection Tests
# ==============================================================================

def test_stuck_agent_flagged_as_runaway(monitor):
    base_time = 4000.0
    # Step index 5 registered at base_time
    packet1 = HeartbeatPacket(
        agent_id="agent-stuck",
        pid=9999,
        current_task="compiling_binary",
        step_index=5,
        timestamp=base_time,
    )
    monitor.record_heartbeat(packet1, current_time=base_time)

    # 65 seconds later, agent pulses heartbeat but step index is STILL 5
    # (heartbeat is fresh, but progress is stuck > 60s)
    packet2 = HeartbeatPacket(
        agent_id="agent-stuck",
        pid=9999,
        current_task="compiling_binary",
        step_index=5,
        timestamp=base_time + 65.0,
    )
    health = monitor.record_heartbeat(packet2, current_time=base_time + 65.0)

    assert health.status == AgentStatus.RUNAWAY
    assert "stalled at index 5" in health.reason


def test_advancing_step_index_maintains_healthy_status(monitor):
    base_time = 5000.0
    # Pulse heartbeats every 20 seconds, advancing step each time
    for step in range(1, 6):
        t = base_time + (step * 20.0)
        packet = HeartbeatPacket(
            agent_id="agent-progressing",
            pid=8888,
            current_task="processing_batches",
            step_index=step,
            timestamp=t,
        )
        health = monitor.record_heartbeat(packet, current_time=t)
        assert health.status == AgentStatus.HEALTHY


def test_max_execution_timeout_triggers_runaway(monitor):
    base_time = 6000.0
    # Max execution is 300 seconds
    packet_init = HeartbeatPacket(
        agent_id="agent-longrun",
        pid=7777,
        current_task="infinite_search",
        step_index=1,
        timestamp=base_time,
    )
    monitor.record_heartbeat(packet_init, current_time=base_time)

    # At base_time + 350s (even if step advanced to 50, execution exceeded 300s)
    packet_later = HeartbeatPacket(
        agent_id="agent-longrun",
        pid=7777,
        current_task="infinite_search",
        step_index=50,
        timestamp=base_time + 350.0,
    )
    health = monitor.record_heartbeat(packet_later, current_time=base_time + 350.0)
    assert health.status == AgentStatus.RUNAWAY
    assert "exceeded budget" in health.reason


# ==============================================================================
# Deregistration, Status Reporting & Alert Hooks Tests
# ==============================================================================

def test_deregister_agent_marks_terminated(monitor):
    base_time = 7000.0
    packet = HeartbeatPacket(
        agent_id="agent-term",
        pid=5555,
        current_task="task_done",
        step_index=10,
        timestamp=base_time,
    )
    monitor.record_heartbeat(packet, current_time=base_time)

    dereg_health = monitor.deregister_agent("agent-term", mark_terminated=True)
    assert dereg_health is not None
    assert dereg_health.status == AgentStatus.TERMINATED

    # Checking health afterwards continues to report TERMINATED
    current_health = monitor.check_health("agent-term", current_time=base_time + 10.0)
    assert current_health.status == AgentStatus.TERMINATED


def test_get_all_statuses(monitor):
    t = 8000.0
    p1 = HeartbeatPacket(agent_id="ag-1", pid=101, current_task="t1", step_index=1, timestamp=t)
    p2 = HeartbeatPacket(agent_id="ag-2", pid=102, current_task="t2", step_index=1, timestamp=t)
    monitor.record_heartbeat(p1, current_time=t)
    monitor.record_heartbeat(p2, current_time=t)

    statuses = monitor.get_all_statuses(current_time=t)
    assert len(statuses) == 2
    assert "ag-1" in statuses
    assert "ag-2" in statuses
    assert statuses["ag-1"].status == AgentStatus.HEALTHY
    assert statuses["ag-2"].status == AgentStatus.HEALTHY


def test_alert_hooks_invoked_on_failure(monitor):
    alerts = []

    def hook(health: AgentHealth):
        alerts.append(health)

    monitor.register_alert_hook(hook)

    base_time = 9000.0
    packet = HeartbeatPacket(
        agent_id="agent-alert",
        pid=4444,
        current_task="flaky_job",
        step_index=1,
        timestamp=base_time,
    )
    monitor.record_heartbeat(packet, current_time=base_time)

    # Force dead evaluation
    monitor.check_health("agent-alert", current_time=base_time + 35.0)
    assert len(alerts) == 1
    assert alerts[0].status == AgentStatus.DEAD
    assert alerts[0].agent_id == "agent-alert"
