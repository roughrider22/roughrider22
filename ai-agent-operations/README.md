# AI Agent Operations (`ai-agent-operations`)

Operational governance, policy enforcement, and reliability engineering framework for autonomous AI agent ecosystems.

---

## 1. Overview

Autonomous agents need strict boundaries to prevent data destruction, runaway costs, and security exposure. This repository provides deterministic control software and operational policy standards.

The framework contains three core components:
1. **Policy Enforcement Engine (`agent_ops.policy_engine`)**: Validates action permissions, detects destructive commands, checks secrets, and verifies cryptographic operator approval tokens.
2. **Token Governor (`agent_ops.token_governor`)**: Tracks token consumption across sliding windows, normalizes model costs, enforces rate limits, and applies exponential backoff penalties.
3. **Heartbeat & Watchdog (`agent_ops.heartbeat`, `scripts/agent-watchdog.sh`)**: Tracks agent vitality, detects frozen or runaway execution loops, and restarts crashed processes.

---

## 2. Architecture Diagram

```
+-------------------------------------------------------------------------+
|                         Autonomous AI Agent Loop                        |
+-------------------------------------------------------------------------+
        |                                                 |
        | 1. Action Request                               | 3. Heartbeat Pulse
        v                                                 v
+-----------------------+                         +-----------------------+
|     Policy Engine     |                         |   Heartbeat Monitor   |
| (agent_ops.policy_    |                         |  (agent_ops.heartbeat)|
|        engine)        |                         +-----------------------+
+-----------------------+                                     |
  |  - Autonomy Tiers (1, 2, 3)                               | Liveliness
  |  - Secret Leakage Filter                                  | Telemetry
  |  - Destructive Pattern Check                              v
  |  - Cryptographic Approval Token               +-----------------------+
  |                                               |    Watchdog Script    |
  v Pass / Block                                  | (scripts/agent-       |
+-----------------------+                         |      watchdog.sh)     |
|    Token Governor     |                         +-----------------------+
| (agent_ops.token_     |                                     |
|       governor)       |                                     v
+-----------------------+                         +-----------------------+
  |  - Sliding-Window Limits                      |  Process Supervisor   |
  |  - Model Multipliers                          |  & Auto-Recovery      |
  |  - Daily Hard Cap / Circuit Breaker           +-----------------------+
  |  - Exponential Backoff Delay
  v Authorized
+-------------------------------------------------------------------------+
|                      Target Infrastructure / Tools                      |
+-------------------------------------------------------------------------+
```

---

## 3. Autonomy Tiers Summary

| Tier | Level Name | Permitted Actions | Approval Rule |
| :--- | :--- | :--- | :--- |
| **Tier 1** | Read-Only | File inspection, log analysis, GET requests | Write and execute actions are blocked. |
| **Tier 2** | Guarded Automation | Workdir writes, test runs, non-destructive CLI | Admin actions blocked. Destructive commands need token. |
| **Tier 3** | Autonomous Execution | Provisioning, deployments, container lifecycle | Destructive commands require operator approval token. |

---

## 4. Setup Instructions

### Prerequisites
- Python 3.9 or higher (tested with Python 3.12)
- Bash 4.0 or higher
- `uv` or standard Python `venv`

### Installation

Clone the repository and install dependencies:

```bash
# Clone repository
git clone https://github.com/roughrider22/roughrider22.git
cd roughrider22/ai-agent-operations

# Create virtual environment
uv venv .venv
source .venv/bin/activate

# Install development dependencies
uv pip install -e ".[dev]"
```

Alternatively with standard `pip`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

---

## 5. Running the Test Suite

Execute the full automated test suite using `pytest`:

```bash
# Run tests with verbose output
pytest -v

# Run tests with coverage report
pytest --cov=agent_ops -v
```

The test suite covers:
- Tier boundary enforcement and privilege escalation prevention (`tests/test_policy_engine.py`).
- Cryptographic approval token validation, tampering rejection, and single-use enforcement.
- Sliding-window token tracking, model cost multipliers, and exponential backoff (`tests/test_token_governor.py`).
- Agent vitality, stuck progress detection, and watchdog alerts (`tests/test_heartbeat.py`).

---

## 6. Operational Runbook

### Scenario A: Approving a Destructive Operation

When an agent needs to execute a destructive command (for example, `rm -rf /workspace/cache`), the engine blocks execution with status `APPROVAL_REQUIRED`.

1. Supply a random signing key through your secret manager as `AGENT_HMAC_KEY`. Keep it out of source control. Tier 2 cannot perform administrative actions, even with approval. Audit records omit command text.
```python
import os
from agent_ops import PolicyEngine

engine = PolicyEngine(hmac_secret=os.environ["AGENT_HMAC_KEY"])
token = engine.generate_approval_token(
    command="rm -rf /workspace/cache",
    operator_id="operator-alice",
    ttl_seconds=300.0,
)
```

2. Submit the token inside the agent's `ActionRequest`:
```python
from agent_ops import ActionCategory, ActionRequest, AutonomyTier

request = ActionRequest(
    agent_id="cleanup-agent-01",
    tier=AutonomyTier.TIER_2_GUARDED,
    category=ActionCategory.DESTRUCTIVE,
    command="rm -rf /workspace/cache",
    approval_token=token,
)

result = engine.evaluate(request)
assert result.allowed is True
```

### Scenario B: Managing Token Rate Limits

When an agent consumes tokens too quickly:
1. The `TokenGovernor` flags the request as `THROTTLED`.
2. Inspect remaining quota with `governor.get_agent_usage(agent_id)`.
3. If the daily hard cap is reached, the circuit breaker opens (`CIRCUIT_BROKEN`).
4. To reset an agent after manual review:
```python
governor.reset_agent("agent-id-123")
```

### Scenario C: Supervising Agent Processes with Watchdog

Use the bash watchdog supervisor to launch long-running agent workers:

```bash
# Start agent under watchdog supervision
./scripts/agent-watchdog.sh run python -m agent_ops.worker

# Inspect watchdog status
./scripts/agent-watchdog.sh status

# Monitor watchdog log stream
tail -f /tmp/agent-watchdog.log
```

If the agent process crashes, the watchdog calculates exponential backoff and restarts the process up to `MAX_RETRIES` times.

---

## 7. Security and Secret Handling

- **Zero Exposure**: Raw credentials, private keys, and authorization tokens are blocked by the policy engine filter.
- **Git Security**: Repository includes `.gitleaks.toml` configuration to prevent credential leakage in commits.
- **Fail-Closed**: Unclassified tool actions default to rejected status.

---

## 8. License

This project is licensed under the MIT License. See [LICENSE](../LICENSE) for details.
