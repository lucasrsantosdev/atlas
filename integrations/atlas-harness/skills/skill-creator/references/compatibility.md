# Agent Skills and MCP compatibility

## Agent Skills

The portable core is a directory containing `SKILL.md` with YAML frontmatter. Atlas reads `name` and `description` for discovery and preserves the remaining frontmatter metadata. The Markdown body is loaded only after activation.

Atlas searches project and user locations for Claude Code, Codex and Atlas:

- `.claude/skills/` and `~/.claude/skills/`
- `.agents/skills/` and `~/.agents/skills/`
- `.atlas/skills/` and `~/.atlas/skills/`
- project `skills/`

Plugin manifests can contribute a declared skills directory. Host-specific hooks, slash commands, subagents, permissions and UI metadata need adapters and are not assumed to work.

## MCP

MCP is a separate protocol for tools, resources and prompts. Atlas connects only to servers explicitly declared in `.atlas/mcp.json` or `~/.atlas/mcp.json`. A Skill mentioning a server does not start it.

Supported transports in this runtime are stdio and Streamable HTTP. Remote servers require HTTPS; plain HTTP is restricted to loopback. MCP tools are registered in the Atlas Tool Registry with namespaced names and require approval unless explicitly listed under that server's `autoApproveTools`.

Example:

```json
{
  "mcpServers": {
    "rea": {
      "command": "node",
      "args": ["./scripts/plugin-mcp-launcher.mjs"],
      "cwd": ".",
      "env": {},
      "autoApproveTools": []
    },
    "remote-docs": {
      "url": "https://example.org/mcp",
      "headers": { "Authorization": "Bearer ${MCP_TOKEN}" },
      "autoApproveTools": []
    }
  }
}
```

Only use MCP server configurations from trusted locations. Stdio commands execute as the current OS user and can access whatever that user can access.
