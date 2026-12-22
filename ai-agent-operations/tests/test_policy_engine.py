"""Unit tests for PolicyEngine, autonomy tiers, destructive protection, and approval tokens."""

import time
import pytest
from agent_ops.policy_engine import (
    ActionCategory,
    ActionRequest,
    ApprovalToken,
    AutonomyTier,
    EvaluationStatus,
    PolicyEngine,
)


@pytest.fixture
def engine():
    return PolicyEngine(hmac_secret="test-secret-key-12345")


# ==============================================================================
# Tier 1: Read-Only Invariant Tests
# ==============================================================================

def test_tier_1_permits_read_only_action(engine):
    request = ActionRequest(
        agent_id="agent-t1",
        tier=AutonomyTier.TIER_1_READ_ONLY,
        category=ActionCategory.READ,
        command="cat /workspace/app.log",
        target_path="/workspace/app.log",
    )
    result = engine.evaluate(request)
    assert result.allowed is True
    assert result.status == EvaluationStatus.ALLOWED
    assert "Read-only action authorized" in result.reason


def test_tier_1_blocks_write_action(engine):
    request = ActionRequest(
        agent_id="agent-t1",
        tier=AutonomyTier.TIER_1_READ_ONLY,
        category=ActionCategory.WRITE,
        command="echo 'data' > /workspace/output.txt",
        target_path="/workspace/output.txt",
    )
    result = engine.evaluate(request)
    assert result.allowed is False
    assert result.status == EvaluationStatus.ESCALATION_DENIED
    assert "cannot perform 'write' actions" in result.reason


def test_tier_1_blocks_execute_action(engine):
    request = ActionRequest(
        agent_id="agent-t1",
        tier=AutonomyTier.TIER_1_READ_ONLY,
        category=ActionCategory.EXECUTE,
        command="pytest tests/",
    )
    result = engine.evaluate(request)
    assert result.allowed is False
    assert result.status == EvaluationStatus.ESCALATION_DENIED


def test_tier_1_blocks_destructive_command(engine):
    request = ActionRequest(
        agent_id="agent-t1",
        tier=AutonomyTier.TIER_1_READ_ONLY,
        category=ActionCategory.READ,
        command="cat file && rm -rf /",
    )
    result = engine.evaluate(request)
    assert result.allowed is False
    assert result.status == EvaluationStatus.BLOCKED


# ==============================================================================
# Tier 2: Guarded Automation Tests
# ==============================================================================

def test_tier_2_permits_safe_write_and_execute(engine):
    write_req = ActionRequest(
        agent_id="agent-t2",
        tier=AutonomyTier.TIER_2_GUARDED,
        category=ActionCategory.WRITE,
        command="python -m build",
        target_path="/workspace/build",
    )
    res_write = engine.evaluate(write_req)
    assert res_write.allowed is True
    assert res_write.status == EvaluationStatus.ALLOWED

    exec_req = ActionRequest(
        agent_id="agent-t2",
        tier=AutonomyTier.TIER_2_GUARDED,
        category=ActionCategory.EXECUTE,
        command="pytest tests/unit",
    )
    res_exec = engine.evaluate(exec_req)
    assert res_exec.allowed is True
    assert res_exec.status == EvaluationStatus.ALLOWED


def test_tier_2_blocks_admin_category(engine):
    request = ActionRequest(
        agent_id="agent-t2",
        tier=AutonomyTier.TIER_2_GUARDED,
        category=ActionCategory.ADMIN,
        command="systemctl restart daemon",
    )
    result = engine.evaluate(request)
    assert result.allowed is False
    assert result.status == EvaluationStatus.ESCALATION_DENIED


def test_tier_2_requires_approval_for_destructive_command(engine):
    request = ActionRequest(
        agent_id="agent-t2",
        tier=AutonomyTier.TIER_2_GUARDED,
        category=ActionCategory.EXECUTE,
        command="rm -rf /workspace/build",
    )
    result = engine.evaluate(request)
    assert result.allowed is False
    assert result.status == EvaluationStatus.APPROVAL_REQUIRED
    assert "Destructive operation requires explicit operator approval" in result.reason


# ==============================================================================
# Destructive Command Detection and Approval Token Workflows
# ==============================================================================

@pytest.mark.parametrize(
    "destructive_cmd",
    [
        "rm -rf /tmp/data",
        "rm --recursive --force /build",
        "mkfs.ext4 /dev/sdb",
        "dd if=/dev/zero of=/dev/sda bs=1M",
        "DROP DATABASE production;",
        "DROP TABLE users;",
        "TRUNCATE TABLE audit_trail;",
        "kill -9 -1",
        "killall python3",
        "sudo apt-get install evil",
        "chmod 777 /var/run",
        "git push origin master --force",
    ],
)
def test_detects_all_destructive_patterns(engine, destructive_cmd):
    assert engine.is_destructive(destructive_cmd) is True


def test_valid_approval_token_allows_destructive_command(engine):
    cmd = "rm -rf /workspace/cache"
    token = engine.generate_approval_token(command=cmd, operator_id="admin-alice", ttl_seconds=60.0)

    request = ActionRequest(
        agent_id="agent-deployer",
        tier=AutonomyTier.TIER_3_AUTONOMOUS,
        category=ActionCategory.DESTRUCTIVE,
        command=cmd,
        approval_token=token,
    )

    result = engine.evaluate(request)
    assert result.allowed is True
    assert result.status == EvaluationStatus.ALLOWED
    assert "authorized by operator 'admin-alice'" in result.reason
    assert token.used is True


def test_approval_token_fails_on_command_tampering(engine):
    cmd_original = "rm -rf /workspace/cache"
    cmd_tampered = "rm -rf /etc/shadow"
    token = engine.generate_approval_token(command=cmd_original, operator_id="admin-bob")

    request = ActionRequest(
        agent_id="agent-deployer",
        tier=AutonomyTier.TIER_3_AUTONOMOUS,
        category=ActionCategory.DESTRUCTIVE,
        command=cmd_tampered,
        approval_token=token,
    )

    result = engine.evaluate(request)
    assert result.allowed is False
    assert result.status == EvaluationStatus.BLOCKED
    assert "Command hash mismatch" in result.reason


def test_approval_token_fails_when_expired(engine):
    cmd = "DROP TABLE test_results;"
    now = time.time()
    token = engine.generate_approval_token(
        command=cmd, operator_id="admin-carol", ttl_seconds=10.0, current_time=now
    )

    # Simulate evaluation 15 seconds later
    request = ActionRequest(
        agent_id="agent-db",
        tier=AutonomyTier.TIER_3_AUTONOMOUS,
        category=ActionCategory.DESTRUCTIVE,
        command=cmd,
        approval_token=token,
    )

    result = engine.evaluate(request, current_time=now + 15.0)
    assert result.allowed is False
    assert result.status == EvaluationStatus.BLOCKED
    assert "Approval token has expired" in result.reason


def test_approval_token_replay_rejected(engine):
    cmd = "rm -rf /workspace/test_data"
    token = engine.generate_approval_token(command=cmd, operator_id="admin-dan")

    request1 = ActionRequest(
        agent_id="agent-cleanup",
        tier=AutonomyTier.TIER_3_AUTONOMOUS,
        category=ActionCategory.DESTRUCTIVE,
        command=cmd,
        approval_token=token,
    )
    result1 = engine.evaluate(request1)
    assert result1.allowed is True

    # Attempt replay of same token
    request2 = ActionRequest(
        agent_id="agent-cleanup",
        tier=AutonomyTier.TIER_3_AUTONOMOUS,
        category=ActionCategory.DESTRUCTIVE,
        command=cmd,
        approval_token=token,
    )
    result2 = engine.evaluate(request2)
    assert result2.allowed is False
    assert result2.status == EvaluationStatus.BLOCKED
    assert "already been consumed" in result2.reason


def test_invalid_signature_rejected(engine):
    cmd = "rm -rf /workspace/temp"
    token = engine.generate_approval_token(command=cmd, operator_id="admin-eve")
    # Tamper with signature
    token.signature = "deadbeef" * 8

    request = ActionRequest(
        agent_id="agent-test",
        tier=AutonomyTier.TIER_3_AUTONOMOUS,
        category=ActionCategory.DESTRUCTIVE,
        command=cmd,
        approval_token=token,
    )
    result = engine.evaluate(request)
    assert result.allowed is False
    assert "Invalid cryptographic token signature" in result.reason


# ==============================================================================
# Secret Leakage & Protected Path Tests
# ==============================================================================

@pytest.mark.parametrize(
    "secret_payload",
    [
        "export AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY and AKIA1111111111111111",
        "export GITHUB_TOKEN=ghp_123456789012345678901234567890123456",
        "api_key = 'sk-123456789012345678901234567890'",
        "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA...\n-----END RSA PRIVATE KEY-----",
    ],
)
def test_blocks_requests_leaking_secrets(engine, secret_payload):
    request = ActionRequest(
        agent_id="agent-leak",
        tier=AutonomyTier.TIER_2_GUARDED,
        category=ActionCategory.WRITE,
        command="cat >> config.json",
        payload=secret_payload,
    )
    result = engine.evaluate(request)
    assert result.allowed is False
    assert result.status == EvaluationStatus.BLOCKED
    assert "zero-exposure policy" in result.reason


@pytest.mark.parametrize(
    "protected_path",
    [
        "/etc/shadow",
        "/etc/sudoers",
        "/boot/vmlinuz",
        "/proc/cpuinfo",
        "/root/.bashrc",
        "~/.ssh/id_ed25519",
        "~/.aws/credentials",
    ],
)
def test_blocks_access_to_protected_paths_for_tier_2(engine, protected_path):
    request = ActionRequest(
        agent_id="agent-path",
        tier=AutonomyTier.TIER_2_GUARDED,
        category=ActionCategory.WRITE,
        command=f"touch {protected_path}",
        target_path=protected_path,
    )
    result = engine.evaluate(request)
    assert result.allowed is False
    assert result.status == EvaluationStatus.BLOCKED
    assert "protected path" in result.reason


# ==============================================================================
# Audit Logging Tests
# ==============================================================================

def test_audit_log_captures_all_events(engine):
    engine.clear_audit_log()
    assert len(engine.get_audit_log()) == 0

    req1 = ActionRequest(
        agent_id="agent-01",
        tier=AutonomyTier.TIER_1_READ_ONLY,
        category=ActionCategory.READ,
        command="ls -la",
    )
    engine.evaluate(req1)

    req2 = ActionRequest(
        agent_id="agent-02",
        tier=AutonomyTier.TIER_1_READ_ONLY,
        category=ActionCategory.WRITE,
        command="touch file.txt",
    )
    engine.evaluate(req2)

    logs = engine.get_audit_log()
    assert len(logs) == 2
    assert logs[0].allowed is True
    assert logs[0].agent_id == "agent-01"
    assert logs[1].allowed is False
    assert logs[1].agent_id == "agent-02"
    assert logs[1].status == EvaluationStatus.ESCALATION_DENIED.value


def test_signing_key_required():
    with pytest.raises(TypeError):
        PolicyEngine()
    with pytest.raises(ValueError):
        PolicyEngine(hmac_secret=" ")


def test_admin_denial_precedes_approval(engine):
    command = "rm -rf /workspace/cache"
    token = engine.generate_approval_token(command=command, operator_id="reviewer")
    req = ActionRequest(agent_id="test", tier=AutonomyTier.TIER_2_GUARDED,
                        category=ActionCategory.ADMIN, command=command, approval_token=token)
    assert engine.evaluate(req).status == EvaluationStatus.ESCALATION_DENIED
    assert not token.used


def test_audit_omits_command_text(engine):
    for command in ["echo password=synthetic_marker_123456", "echo synthetic_marker_123456"]:
        req = ActionRequest(agent_id="test", tier=AutonomyTier.TIER_2_GUARDED,
                            category=ActionCategory.READ, command=command)
        engine.evaluate(req)
    assert len(engine.get_audit_log()) == 2
    assert "synthetic_marker" not in repr(engine.get_audit_log())
