import assert from 'node:assert/strict';
import test from 'node:test';
import { runAgent } from '../src/agent.mjs';
import { ToolRegistry } from '../src/tool-registry.mjs';

class FakeClient {
  constructor(responses) { this.responses = [...responses]; this.requests = []; }
  async createMessage(request) { this.requests.push(structuredClone(request)); return this.responses.shift(); }
}
const reply = (stop_reason, content, usage) => ({ stop_reason, content, usage });
const call = (id, name, input = {}) => ({ type: 'tool_use', id, name, input });

test('automatically rolls task token budget into a fresh checkpoint context without pausing', async () => {
  const registry = new ToolRegistry().register({
    name: 'inspect',
    description: 'Inspect workspace state',
    input_schema: { type: 'object', properties: {}, required: [], additionalProperties: false },
    execute: async () => ({ content: 'Verified file exists and contains the expected output.' }),
  });
  const client = new FakeClient([
    reply('tool_use', [call('inspect-1', 'inspect')], { input_tokens: 10, output_tokens: 5 }),
    reply('end_turn', [{ type: 'text', text: 'Task completed and verified.' }], { input_tokens: 8, output_tokens: 3 }),
  ]);
  const history = [{ role: 'user', content: 'Original objective: deliver a working project.' }];
  const events = [];
  const result = await runAgent({
    client, model: 'qwen2.5:3b', registry, history,
    goal: 'Follow-up instruction: preserve the existing API and verify the output.',
    limits: { maxSteps: 10, maxTotalTokens: 12 },
    onEvent: (event, data) => events.push({ event, data }),
  });
  assert.equal(result.status, 'completed');
  assert.equal(result.budget.rollovers, 1);
  assert.equal(result.budget.tokens, 11);
  assert.equal(result.budget.totalTokens, 26);
  assert.ok(history.some(message => message.atlasCheckpoint && /Original objective/.test(message.content)));
  assert.match(history.find(message => message.atlasCheckpoint).content, /Follow-up instruction: preserve the existing API/);
  assert.equal(client.requests[1].messages.length, 2);
  assert.match(client.requests[1].messages[0].content, /Original objective/);
  assert.match(client.requests[1].messages[1].content, /Verified file exists/);
  assert.equal(events.some(item => item.event === 'task_context_reset'), true);
});
