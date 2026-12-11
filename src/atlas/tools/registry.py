from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from atlas.security import (
    Permission,
    PolicyEngine,
    RiskLevel,
)


@dataclass(frozen=True)
class ToolManifest:
    name: str
    description: str
    permission: Permission
    risk: RiskLevel = RiskLevel.LOW
    side_effects: bool = False
    schema: dict | None = None


@dataclass(frozen=True)
class ToolResult:
    success: bool
    output: str



class ToolRegistry:
    """Policy-gated tool execution."""

    def __init__(self, policy: PolicyEngine):
        self.policy = policy
        self._tools = {}

    def register(self, manifest, handler):

        if manifest.name in self._tools:
            raise ValueError("Duplicate tool registration")

        if not callable(handler):
            raise TypeError("Tool handler must be callable")

        self._tools[manifest.name] = (manifest, handler)

    def execute(
        self,
        name,
        *,
        confirmed=False,
        approval_token=None,
        **kwargs,
    ):
        if name not in self._tools:
            return ToolResult(False, f"Unknown tool: {name}")

        manifest, handler = self._tools[name]

        decision = self.policy.evaluate(
            manifest.permission,
            manifest.risk,
            scope=name,
        )

        if not decision.allowed:
            return ToolResult(False, decision.reason)

        strict = self.policy.strict_approvals

        needs_approval = (
            decision.requires_confirmation
            or (strict and manifest.side_effects)
        )

        if approval_token is not None:

            try:
                approved = self.policy.consume_approval(
                    approval_token,
                    manifest.permission,
                    name,
                    arguments=kwargs,
                )
            except (ValueError, TypeError):
                approved = False

            if not approved:
                return ToolResult(False, "Invalid approval token")

        elif needs_approval:

            if strict or confirmed is not True:
                return ToolResult(
                    False,
                    "explicit confirmation required",
                )

        # Audit only operation metadata, never argument values.
        self.policy.audit.record(
            event="tool_start",
            tool=name,
            side_effects=manifest.side_effects,
        )

        try:
            result = handler(**kwargs)

            if not isinstance(result, ToolResult):
                result = ToolResult(True, str(result))

        except Exception as exc:

            self.policy.audit.record(
                event="tool_error",
                tool=name,
                error=type(exc).__name__,
            )

            message = (
                "tool execution failed"
                if strict
                else f"tool failed: {exc}"
            )

            return ToolResult(False, message)

        self.policy.audit.record(
            event="tool_end",
            tool=name,
            success=result.success,
        )

        return result

    def manifests(self):
        return tuple(
            value[0] for value in self._tools.values()
        )

    def has(self, name):
        return name in self._tools
