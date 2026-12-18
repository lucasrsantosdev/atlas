import test from 'node:test';
import assert from 'node:assert/strict';
import { Client } from '@modelcontextprotocol/client';
import { StdioClientTransport } from '@modelcontextprotocol/client/stdio';
test('official MCP SDK client and stdio transport are available',()=>{assert.equal(typeof Client,'function');assert.equal(typeof StdioClientTransport,'function');});
