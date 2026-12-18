import { McpServer } from '@modelcontextprotocol/server';
import { StdioServerTransport } from '@modelcontextprotocol/server/stdio';
import { z } from 'zod';

const server = new McpServer({ name: 'atlas-test-fixture', version: '1.0.0' });
server.registerTool('echo', {
  description: 'Return the supplied text with an MCP fixture prefix.',
  inputSchema: { text: z.string() },
}, async ({ text }) => ({
  content: [{ type: 'text', text: `fixture:${text}` }],
}));
await server.connect(new StdioServerTransport());
