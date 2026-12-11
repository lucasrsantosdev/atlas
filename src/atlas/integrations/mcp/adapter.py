from __future__ import annotations

from copy import deepcopy
from inspect import Parameter, signature
import math

from atlas.security import Permission, RiskLevel
from atlas.tools import ToolManifest, ToolResult


def validate_contract(handler, schema):
    sig = signature(handler)

    reserved = {"name", "confirmed", "approval_token", "_q"}

    for param in sig.parameters.values():
        if param.name in reserved:
            raise ValueError("Reserved MCP argument")

        if param.kind not in {
            Parameter.POSITIONAL_OR_KEYWORD,
            Parameter.KEYWORD_ONLY,
        }:
            raise ValueError("Unsupported MCP callable signature")

    if not isinstance(schema, dict):
        raise ValueError("Invalid MCP schema")

    if not schema:
        return sig

    # Deliberately limited schema subset for the local V0.
    if set(schema) - {
        "type", "properties", "required",
        "additionalProperties", "description"
    }:
        raise ValueError("Unsupported schema keyword")

    if schema.get("type", "object") != "object":
        raise ValueError("Object schema required")

    if schema.get("additionalProperties", False) is not False:
        raise ValueError("Additional properties are not permitted")

    props = schema.get("properties", {})
    required = schema.get("required", [])

    if not isinstance(props, dict) or not isinstance(required, list):
        raise ValueError("Invalid schema definition")

    if any(not isinstance(k, str) for k in required):
        raise ValueError("Invalid required argument")

    if not set(required) <= set(props):
        raise ValueError("Unknown required property")

    if not set(props) <= set(sig.parameters):
        raise ValueError("Schema differs from callable signature")

    for spec in props.values():
        if not isinstance(spec, dict):
            raise ValueError("Invalid property definition")

        if set(spec) - {"type", "description"}:
            raise ValueError("Unsupported property constraint")

        if spec.get("type") not in {
            "string", "integer", "number", "boolean", "null"
        }:
            raise ValueError("Unsupported property type")

    return sig


def validate_arguments(sig, schema, kwargs):
    sig.bind(**kwargs)

    if not schema:
        return

    props = schema.get("properties", {})

    if set(kwargs) - set(props):
        raise ValueError("Unexpected MCP argument")

    if set(schema.get("required", [])) - set(kwargs):
        raise ValueError("Missing required MCP argument")

    for key, value in kwargs.items():
        kind = props[key]["type"]

        valid = (
            (kind == "string" and isinstance(value, str))
            or (kind == "integer" and type(value) is int)
            or (
                kind == "number"
                and type(value) in (int, float)
                and math.isfinite(value)
            )
            or (kind == "boolean" and type(value) is bool)
            or (kind == "null" and value is None)
        )

        if not valid:
            raise ValueError("Invalid MCP argument type")


class MCPToolAdapter:
    def __init__(self, client):
        self.client = client

    def install(
        self,
        registry,
        permission=Permission.NETWORK,
        *,
        allowed_tools=(),
    ):
        if not isinstance(permission, Permission):
            raise TypeError("Invalid tool permission")

        if not isinstance(
            allowed_tools, (tuple, list, set, frozenset)
        ):
            raise TypeError("Explicit MCP tool collection required")

        if any(
            not isinstance(n, str) or not n.strip()
            for n in allowed_tools
        ):
            raise ValueError("Invalid MCP allowlist")

        allowed = set(allowed_tools)
        discovered = {
            tool.name: tool
            for tool in self.client.discover_tools()
        }

        if allowed - set(discovered):
            raise ValueError("Allowlisted MCP tool unavailable")

        existing = {
            manifest.name for manifest in registry.manifests()
        }

        pending = []

        # Preflight all tools before altering the registry.
        for qualified_name in sorted(allowed):
            name = "mcp." + qualified_name

            if name in existing:
                raise ValueError("MCP tool registration collision")

            binding = self.client.local_binding(qualified_name)
            schema = deepcopy(
                discovered[qualified_name].input_schema
            )
            sig = validate_contract(binding[2], schema)

            manifest = ToolManifest(
                name=name,
                description="MCP " + qualified_name,
                permission=permission,
                risk=RiskLevel.HIGH,
                side_effects=True,
                schema=deepcopy(schema),
            )

            pending.append((
                manifest,
                self._handler(
                    qualified_name, binding, sig, schema
                ),
            ))

        for manifest, handler in pending:
            registry.register(manifest, handler)

        return tuple(manifest.name for manifest, _ in pending)

    def _handler(self, qualified_name, binding, sig, schema):
        # The destination is a closure, not a tool argument.
        def handler(**kwargs):
            try:
                current = self.client.local_binding(
                    qualified_name
                )

                if any(
                    a is not b
                    for a, b in zip(binding, current)
                ):
                    raise PermissionError(
                        "MCP binding changed"
                    )

                validate_arguments(sig, schema, kwargs)

            except Exception:
                return ToolResult(
                    False, "MCP validation or binding rejected"
                )

            try:
                result = binding[2](**kwargs)

                if isinstance(result, ToolResult):
                    return result

                return ToolResult(True, str(result)[:16000])

            except Exception:
                return ToolResult(False, "MCP execution failed")

        return handler
