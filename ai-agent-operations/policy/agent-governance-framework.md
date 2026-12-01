# Enterprise AI Agent Governance Framework

## 1. Executive Summary and Purpose
This document defines the operational governance policy, reliability standards, and safety boundaries for autonomous AI agents deployed across enterprise infrastructure. Autonomous agents operating without runtime controls pose risks including unauthorized privilege escalation, non-deterministic system state modification, runaway resource exhaustion, and secret exfiltration. 

This framework establishes enforceable policies implemented by deterministic software governors (`agent_ops`).

---

## 2. Autonomy Classification Tiers

Agents are categorized into three hierarchical autonomy tiers based on operational impact and risk profile:

| Tier | Name | Permissions & Scope | Human-in-the-Loop (HITL) Requirement |
| :--- | :--- | :--- | :--- |
| **Tier 1** | **Read-Only Inspection** | Telemetry reading, static analysis, log queries, GET web requests. No filesystem writes, no process spawning, no network mutation. | Fully autonomous within read scope. Mutation attempts hard-blocked. |
| **Tier 2** | **Guarded Automation** | Scoped filesystem reads/writes in designated working directories (`/workspace`, `./tmp`), approved linter/test execution, non-destructive CLI commands. | Autonomous for pre-approved tool signatures. Guardrails enforce boundaries. |
| **Tier 3** | **Autonomous Execution** | Infrastructure provisioning, database migrations, CI/CD pipeline triggers, container lifecycle management, production code deployment. | Pre-execution cryptographically signed approval token required for destructive operations. |

### Tier Boundary Invariants
1. **No Implicit Promotion:** An agent session cannot elevate its autonomy tier at runtime.
2. **Explicit Action Categorization:** Every tool invocation is classified by the policy engine into `READ`, `WRITE`, `EXECUTE`, `DESTRUCTIVE`, `NETWORK`, or `ADMIN`.
3. **Fail-Closed Default:** If an action's risk profile cannot be definitively resolved, the engine rejects execution.

---

## 3. Human-in-the-Loop (HITL) Triggers

The policy enforcement engine intercepts all agent actions. Execution halts immediately and requests operator sign-off upon detecting any of the following triggers:

### 3.1 Destructive Command Signatures
Any command or tool call matching high-impact operational patterns requires explicit operator authorization:
- Filesystem destruction: `rm -rf`, `mkfs`, `dd if=`, raw partition writes.
- Database alteration: `DROP DATABASE`, `DROP TABLE`, `TRUNCATE`, unindexed bulk `DELETE`.
- Process termination: `kill -9 -1`, `killall`, host shutdown/reboot sequences.
- Privilege tampering: `sudo`, `su`, `chmod 777`, `chown root`, PAM/sudoers modifications.
- Network and security controls: `iptables`, `ufw`, modifying `/etc/hosts` or DNS configurations.
- Version control rewriting: `git push --force`, deleting protected branch refs.

### 3.2 Approval Workflow Protocol
When an action requires HITL sign-off:
1. The engine generates an `ApprovalRequest` containing a SHA-256 hash of the exact command payload, target resources, agent ID, and timestamp.
2. The operator evaluates the request and signs an `ApprovalToken` with a strictly bounded Time-To-Live (TTL, default: 300 seconds).
3. The token is single-use and invalidates immediately upon consumption or expiration.
4. Tampered commands (where payload SHA-256 differs from token payload) are rejected with a security escalation event.

---

## 4. Token Cost Budgets and Resource Caps

Autonomous loops can rapidly consume model context tokens and cloud budget if unmonitored.

### 4.1 Sliding-Window Limits
Token consumption is tracked in real-time across multiple sliding windows:
- **Per-Minute Window (Burst Control):** Default 60,000 tokens/min. Prevents runaway concurrent requests.
- **Per-Hour Window (Sustained Quota):** Default 500,000 tokens/hour. Enforces pacing for long-running workflows.
- **Daily Hard Cap (Circuit Breaker):** Default 2,000,000 tokens/day. When breached, the agent process is locked until manual administrative reset.

### 4.2 Model Pricing Multipliers
To normalize consumption against financial cost, token usage is weighted:
- Standard Tier (`gpt-4o-mini`, `claude-3-haiku`): Multiplier `1.0x`
- Advanced Tier (`gpt-4o`, `claude-3-5-sonnet`): Multiplier `5.0x`
- Reasoning Tier (`o1`, `o3-mini`, `claude-3-opus`): Multiplier `15.0x`

Effective token charge formula:
$$\text{Tokens}_{\text{billed}} = \text{Tokens}_{\text{raw}} \times \text{Multiplier}_{\text{model}}$$

### 4.3 Throttle & Exponential Backoff Policy
When an agent exceeds per-minute or per-hour thresholds:
1. The `TokenGovernor` transitions agent status to `THROTTLED`.
2. The governor computes a penalty backoff delay:
   $$\text{Backoff Seconds} = T_{\text{base}} \times (\text{Factor})^{\text{breach\_count}}$$
   *(Default: $T_{\text{base}} = 5\text{s}$, $\text{Factor} = 2.0$, capped at 300s).*
3. Downstream agent tool calls are rejected with HTTP 429 / retry-after guidance.

---

## 5. Secret Handling and Data Privacy

1. **Zero Prompt Exposure:** API keys, certificates, database passwords, and personal credentials must never be injected into raw system prompts.
2. **Dynamic Redaction:** The runtime sanitizes both input prompts and agent stdout/stderr using deterministic regex filters matching high-entropy credentials, private keys, and environment variables.
3. **Restricted Environment Access:** Agents cannot read `/proc/*/environ` or arbitrary `.env` files outside authorized sandboxes.
4. **Vault Integration:** Secrets needed for runtime operations are resolved by dedicated sidecar proxies that inject authentication tokens at the transport layer without exposing secret strings to the LLM context.

---

## 6. Liveliness and Watchdog Standards

1. Every active agent process must pulse a heartbeat every $\le 10$ seconds.
2. Heartbeat packets must include current task status, step index, process PID, and memory footprint.
3. If no heartbeat is received within 30 seconds, the agent is marked `DEAD` and flagged for recovery.
4. If an agent emits identical step metrics continuously for $> 60$ seconds, it is flagged as `RUNAWAY`/`STUCK` and suspended by the supervisor.
