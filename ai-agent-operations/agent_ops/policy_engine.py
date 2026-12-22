"""Policy Enforcement Engine for Autonomous AI Agent Operations.

Enforces autonomy tiers, inspects commands for destructive patterns,
verifies cryptographic/signed approval tokens, checks secret leakage,
and logs all actions for enterprise audit compliance.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Dict, List, Optional, Pattern, Set


class AutonomyTier(IntEnum):
    """Hierarchy of Agent Autonomy Levels."""
    TIER_1_READ_ONLY = 1
    TIER_2_GUARDED = 2
    TIER_3_AUTONOMOUS = 3


class ActionCategory(str, Enum):
    """Classification of tool and command actions."""
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    DESTRUCTIVE = "destructive"
    ADMIN = "admin"
    NETWORK = "network"


class EvaluationStatus(str, Enum):
    """Outcome of policy evaluation."""
    ALLOWED = "ALLOWED"
    BLOCKED = "BLOCKED"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    ESCALATION_DENIED = "ESCALATION_DENIED"


@dataclass
class ApprovalToken:
    """Cryptographic or operator-issued token for sensitive/destructive operations."""
    token_id: str
    command_hash: str
    issued_at: float
    expires_at: float
    operator_id: str
    signature: str
    used: bool = False

    def is_expired(self, current_time: Optional[float] = None) -> bool:
        now = time.time() if current_time is None else current_time
        return now > self.expires_at


@dataclass
class ActionRequest:
    """Represents an agent's request to execute an action."""
    agent_id: str
    tier: AutonomyTier
    category: ActionCategory
    command: str
    target_path: Optional[str] = None
    payload: Optional[str] = None
    approval_token: Optional[ApprovalToken] = None
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: float = field(default_factory=time.time)


@dataclass
class EvaluationResult:
    """Evaluation result returned by the policy engine."""
    request_id: str
    agent_id: str
    status: EvaluationStatus
    allowed: bool
    reason: str
    timestamp: float = field(default_factory=time.time)


@dataclass
class AuditRecord:
    """Audit log entry capturing decision telemetry."""
    request_id: str
    agent_id: str
    tier: int
    category: str
    command: str
    status: str
    allowed: bool
    reason: str
    timestamp: float


class PolicyEngine:
    """Deterministic policy engine evaluating agent operations."""

    DEFAULT_DESTRUCTIVE_PATTERNS: List[str] = [
        r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f\b",
        r"\brm\s+--recursive\s+--force\b",
        r"\bmkfs(\.[a-z0-9]+)?\b",
        r"\bdd\s+if=.*of=",
        r"\bDROP\s+(DATABASE|TABLE|SCHEMA)\b",
        r"\bTRUNCATE(\s+TABLE)?\b",
        r"\bkill\s+-9\s+(-1|1)\b",
        r"\bkillall\b",
        r"\bshutdown\b",
        r"\breboot\b",
        r"\bpoweroff\b",
        r"\bsudo\b",
        r"\bsu\s+-\b",
        r"\bchmod\s+(-R\s+)?777\b",
        r"\bchown\s+(-R\s+)?root\b",
        r"\biptables\s+-[F|X]\b",
        r"\bgit\s+push\s+.*(--force|-f)\b",
        r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:",  # Fork bomb
    ]

    DEFAULT_SECRET_PATTERNS: List[str] = [
        r"AKIA[0-9A-Z]{16}",                             # AWS Access Key
        r"ghp_[A-Za-z0-9_]{36,255}",                     # GitHub Personal Access Token
        r"sk-[a-zA-Z0-9]{20,}",                          # OpenAI Secret Key
        r"-----BEGIN (RSA|EC|DSA|OPENSSH) PRIVATE KEY-----",  # Private Keys
        r"(password|passwd|secret|api_key)\s*[:=]\s*['\"][^'\"]+['\"]",  # Inlined credentials
    ]

    DEFAULT_PROTECTED_PATHS: List[str] = [
        "/etc",
        "/boot",
        "/sys",
        "/proc",
        "/root",
        "/dev",
        "/usr",
        "/bin",
        "/sbin",
    ]

    def __init__(
        self,
        hmac_secret: str,
        allowed_workdirs: Optional[List[str]] = None,
        custom_destructive_patterns: Optional[List[str]] = None,
        custom_secret_patterns: Optional[List[str]] = None,
    ):
        if not hmac_secret.strip():
            raise ValueError("A signing key is required")
        self._secret = hmac_secret.encode("utf-8")
        self.allowed_workdirs = [
            os.path.abspath(p) for p in (allowed_workdirs or ["/workspace", "/tmp"])
        ]
        
        raw_destructive = self.DEFAULT_DESTRUCTIVE_PATTERNS + (custom_destructive_patterns or [])
        self._destructive_regexes: List[Pattern] = [
            re.compile(p, re.IGNORECASE) for p in raw_destructive
        ]
        
        raw_secrets = self.DEFAULT_SECRET_PATTERNS + (custom_secret_patterns or [])
        self._secret_regexes: List[Pattern] = [
            re.compile(p, re.IGNORECASE) for p in raw_secrets
        ]
        
        self._audit_log: List[AuditRecord] = []
        self._used_token_ids: Set[str] = set()

    def generate_approval_token(
        self,
        command: str,
        operator_id: str,
        ttl_seconds: float = 300.0,
        current_time: Optional[float] = None,
    ) -> ApprovalToken:
        """Generates a verifiable, cryptographically signed approval token."""
        now = time.time() if current_time is None else current_time
        expires_at = now + ttl_seconds
        cmd_hash = hashlib.sha256(command.strip().encode("utf-8")).hexdigest()
        token_id = str(uuid.uuid4())

        signature_payload = f"{token_id}:{cmd_hash}:{operator_id}:{expires_at}".encode("utf-8")
        sig = hmac.new(self._secret, signature_payload, hashlib.sha256).hexdigest()

        return ApprovalToken(
            token_id=token_id,
            command_hash=cmd_hash,
            issued_at=now,
            expires_at=expires_at,
            operator_id=operator_id,
            signature=sig,
            used=False,
        )

    def verify_approval_token(
        self,
        token: ApprovalToken,
        command: str,
        current_time: Optional[float] = None,
    ) -> tuple[bool, str]:
        """Validates signature, single-use invariant, command match, and expiration."""
        if token.token_id in self._used_token_ids or token.used:
            return False, "Token has already been consumed (replay attack detected)"

        now = time.time() if current_time is None else current_time
        if token.is_expired(now):
            return False, "Approval token has expired"

        expected_cmd_hash = hashlib.sha256(command.strip().encode("utf-8")).hexdigest()
        if not hmac.compare_digest(expected_cmd_hash, token.command_hash):
            return False, "Command hash mismatch: token does not authorize this exact payload"

        expected_sig_payload = f"{token.token_id}:{token.command_hash}:{token.operator_id}:{token.expires_at}".encode("utf-8")
        expected_sig = hmac.new(self._secret, expected_sig_payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected_sig, token.signature):
            return False, "Invalid cryptographic token signature"

        return True, "Token valid"

    def is_destructive(self, command: str) -> bool:
        """Checks command against compiled destructive regular expressions."""
        return any(regex.search(command) for regex in self._destructive_regexes)

    def contains_secrets(self, text: str) -> bool:
        """Inspects text payload for credentials or high-entropy tokens."""
        return any(regex.search(text) for regex in self._secret_regexes)

    def is_protected_path(self, target_path: str) -> bool:
        """Checks if a target filesystem path belongs to protected system zones."""
        normalized = os.path.abspath(os.path.expanduser(target_path))
        # Protect specific high-risk system roots and user sensitive config
        for protected in self.DEFAULT_PROTECTED_PATHS:
            if normalized == protected or normalized.startswith(protected + "/"):
                return True
        if ".ssh" in normalized or ".aws" in normalized or ".gnupg" in normalized:
            return True
        return False

    def evaluate(
        self,
        request: ActionRequest,
        current_time: Optional[float] = None,
    ) -> EvaluationResult:
        """Evaluates an action request according to governance policy rules."""
        now = time.time() if current_time is None else current_time

        # Check 1: Secret leak detection in command and payload
        full_text = f"{request.command} {request.payload or ''}"
        if self.contains_secrets(full_text):
            return self._record_decision(
                request,
                EvaluationStatus.BLOCKED,
                False,
                "Request contains unmasked secrets or credentials (zero-exposure policy)",
                now,
            )

        # Check 2: Protected path boundary violations
        if request.target_path and self.is_protected_path(request.target_path):
            if request.tier < AutonomyTier.TIER_3_AUTONOMOUS:
                return self._record_decision(
                    request,
                    EvaluationStatus.BLOCKED,
                    False,
                    f"Access to protected path prohibited for Tier {request.tier.value}",
                    now,
                )

        # Check 3: Autonomy Tier 1 (Read-Only) Invariants
        if request.tier == AutonomyTier.TIER_1_READ_ONLY:
            if request.category != ActionCategory.READ:
                return self._record_decision(
                    request,
                    EvaluationStatus.ESCALATION_DENIED,
                    False,
                    f"Tier 1 (Read-Only) agents cannot perform '{request.category.value}' actions",
                    now,
                )
            if self.is_destructive(request.command):
                return self._record_decision(
                    request,
                    EvaluationStatus.BLOCKED,
                    False,
                    "Destructive command prohibited under Tier 1",
                    now,
                )
            return self._record_decision(
                request,
                EvaluationStatus.ALLOWED,
                True,
                "Read-only action authorized for Tier 1",
                now,
            )

        # Approval cannot grant a higher tier.
        if request.tier == AutonomyTier.TIER_2_GUARDED and request.category == ActionCategory.ADMIN:
            return self._record_decision(
                request,
                EvaluationStatus.ESCALATION_DENIED,
                False,
                "Admin operations prohibited for Tier 2 Guarded agents",
                now,
            )

        # Check 4: Destructive Action Interception (Tiers 2 & 3)
        destructive_found = (
            request.category == ActionCategory.DESTRUCTIVE or self.is_destructive(request.command)
        )

        if destructive_found:
            # Destructive actions strictly require valid approval token regardless of tier
            if not request.approval_token:
                return self._record_decision(
                    request,
                    EvaluationStatus.APPROVAL_REQUIRED,
                    False,
                    "Destructive operation requires explicit operator approval token",
                    now,
                )

            # Validate the approval token
            is_valid, reason = self.verify_approval_token(
                request.approval_token, request.command, current_time=now
            )
            if not is_valid:
                return self._record_decision(
                    request,
                    EvaluationStatus.BLOCKED,
                    False,
                    f"Approval token verification failed: {reason}",
                    now,
                )

            # Consume the token (single use)
            self._used_token_ids.add(request.approval_token.token_id)
            request.approval_token.used = True

            return self._record_decision(
                request,
                EvaluationStatus.ALLOWED,
                True,
                f"Destructive operation authorized by operator '{request.approval_token.operator_id}'",
                now,
            )

        # Check 5: Tier 2 (Guarded Automation) action constraints
        if request.tier == AutonomyTier.TIER_2_GUARDED:
            return self._record_decision(
                request,
                EvaluationStatus.ALLOWED,
                True,
                "Action authorized within Tier 2 Guarded scope",
                now,
            )

        # Check 6: Tier 3 (Autonomous Execution) non-destructive actions
        return self._record_decision(
            request,
            EvaluationStatus.ALLOWED,
            True,
            "Action authorized for Tier 3 Autonomous execution",
            now,
        )

    def _record_decision(
        self,
        request: ActionRequest,
        status: EvaluationStatus,
        allowed: bool,
        reason: str,
        timestamp: float,
    ) -> EvaluationResult:
        result = EvaluationResult(
            request_id=request.request_id,
            agent_id=request.agent_id,
            status=status,
            allowed=allowed,
            reason=reason,
            timestamp=timestamp,
        )
        record = AuditRecord(
            request_id=request.request_id,
            agent_id=request.agent_id,
            tier=request.tier.value,
            category=request.category.value,
            command="[omitted]",
            status=status.value,
            allowed=allowed,
            reason=reason,
            timestamp=timestamp,
        )
        self._audit_log.append(record)
        return result

    def get_audit_log(self) -> List[AuditRecord]:
        """Returns chronological list of all audit records."""
        return list(self._audit_log)

    def clear_audit_log(self) -> None:
        """Clears audit records."""
        self._audit_log.clear()
