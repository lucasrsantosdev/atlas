from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import hashlib
import math
import secrets
import time

from threading import RLock
from atlas.security.audit import AuditLog, canonical


class Permission(str, Enum):
    READ_FILE = "read_file"
    WRITE_FILE = "write_file"

    NETWORK = "network"

    EXECUTE_PROCESS = "execute_process"

    DATABASE_READ = "database_read"
    DATABASE_WRITE = "database_write"

    GIT_READ = "git_read"
    GIT_WRITE = "git_write"

    HARDWARE_READ = "hardware_read"
    HARDWARE_WRITE = "hardware_write"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    risk: RiskLevel
    requires_confirmation: bool
    reason: str



@dataclass(frozen=True)
class ApprovalToken:
    token: str
    permission: Permission
    scope: str
    expires_at: float
    arguments_digest: str


def arguments_digest(arguments):

    if arguments is None:
        arguments = {}

    if not isinstance(arguments, dict):
        raise ValueError("Approval arguments must be an object")

    def validate(value):

        if value is None or type(value) in (str, bool, int):
            return

        if type(value) is float:
            if not math.isfinite(value):
                raise ValueError("Non-finite number")
            return

        if type(value) is list:
            for item in value:
                validate(item)
            return

        if type(value) is dict:
            for key, item in value.items():
                if not isinstance(key, str):
                    raise ValueError("Invalid argument key")
                validate(item)
            return

        raise ValueError("Unsupported approval argument")

    validate(arguments)

    return hashlib.sha256(
        canonical(arguments).encode("utf-8")
    ).hexdigest()


class PolicyEngine:
    """Deny-by-default policy with optional strict approvals."""

    def __init__(
        self,
        allowed=None,
        audit=None,
        network_hosts=None,
        processes=None,
        *,
        strict_approvals=False,
        clock=None,
    ):
        if type(strict_approvals) is not bool:
            raise TypeError("Invalid strict approvals setting")

        self.allowed = set(allowed or ())

        if any(
            not isinstance(p, Permission)
            for p in self.allowed
        ):
            raise ValueError("Invalid permission")

        self.audit = audit if audit is not None else AuditLog()
        self.network_hosts = set(network_hosts or ())
        self.processes = set(processes or ())
        self.strict_approvals = strict_approvals
        self._clock = clock if clock is not None else time.monotonic
        self._approvals = {}
        self._lock = RLock()

    def evaluate(
        self,
        permission,
        risk=RiskLevel.LOW,
        *,
        scope="*",
    ):
        permitted = (
            isinstance(permission, Permission)
            and isinstance(risk, RiskLevel)
            and permission in self.allowed
        )

        confirm = permitted and risk in {
            RiskLevel.HIGH,
            RiskLevel.CRITICAL,
        }

        reason = (
            "permission granted"
            if permitted
            else "permission denied"
        )

        decision = PolicyDecision(
            allowed=permitted,
            risk=risk,
            requires_confirmation=confirm,
            reason=reason,
        )

        self.audit.record(
            event="policy",
            permission=getattr(permission, "value", "invalid"),
            risk=getattr(risk, "value", "invalid"),
            scope=scope,
            allowed=permitted,
            requires_confirmation=confirm,
        )

        return decision

    @staticmethod
    def _validate_scope(scope):

        if (
            not isinstance(scope, str)
            or not scope.strip()
            or "*" in scope
        ):
            raise ValueError("Exact approval scope required")

    def issue_approval(
        self,
        permission,
        scope,
        ttl_seconds=60,
        *,
        arguments=None,
    ):
        self._validate_scope(scope)

        if (
            not isinstance(permission, Permission)
            or permission not in self.allowed
        ):
            raise PermissionError("Cannot approve denied permission")

        if (
            type(ttl_seconds) not in (int, float)
            or not math.isfinite(ttl_seconds)
            or not 0 < ttl_seconds <= 300
        ):
            raise ValueError("Invalid approval lifetime")

        fingerprint = arguments_digest(arguments)

        with self._lock:

            now = self._clock()

            self._approvals = {
                k: v for k, v in self._approvals.items()
                if v.expires_at > now
            }

            if len(self._approvals) >= 1024:
                raise RuntimeError("Approval capacity exceeded")

            token = ApprovalToken(
                token=secrets.token_urlsafe(32),
                permission=permission,
                scope=scope,
                expires_at=now + ttl_seconds,
                arguments_digest=fingerprint,
            )

            self.audit.record(
                event="approval_issued",
                permission=permission.value,
                scope=scope,
            )

            self._approvals[token.token] = token

            return token.token

    def consume_approval(
        self,
        token,
        permission,
        scope,
        *,
        arguments=None,
    ):
        self._validate_scope(scope)

        fingerprint = arguments_digest(arguments)

        with self._lock:

            approval = (
                self._approvals.get(token)
                if isinstance(token, str)
                else None
            )

            allowed = bool(
                approval is not None
                and isinstance(permission, Permission)
                and permission in self.allowed
                and approval.permission == permission
                and approval.scope == scope
                and approval.expires_at > self._clock()
                and secrets.compare_digest(
                    approval.arguments_digest,
                    fingerprint,
                )
            )

            if allowed:
                self._approvals.pop(token, None)

            self.audit.record(
                event="approval_consumed",
                permission=getattr(permission, "value", "invalid"),
                scope=scope,
                allowed=allowed,
            )

            return allowed

    def host_allowed(self, host):
        return (
            Permission.NETWORK in self.allowed
            and host in self.network_hosts
        )

    def process_allowed(self, process):
        return (
            Permission.EXECUTE_PROCESS in self.allowed
            and process in self.processes
        )
