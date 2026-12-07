import test from 'node:test';
import assert from 'node:assert/strict';
import { runAgent } from '../src/agent.mjs';
import { ToolRegistry } from '../src/tool-registry.mjs';

const emptyRegistry = () => new ToolRegistry();
const call = (id, name, input = {}) => ({ type: 'tool_use', id, name, input });
const reply = (stop_reason, content, usage = { input_tokens: 10, output_tokens: 5 }) => ({ stop_reason, content, usage });

class FakeClient {
  constructor(responses) { this.responses = [...responses]; this.requests = []; }
  async createMessage(request) { this.requests.push(structuredClone(request)); return this.responses.shift(); }
}

test('executes all tool_use blocks and returns one matching tool_result message before next inference', async () => {
  const executions = [];
  const registry = emptyRegistry();
  for (const name of ['first', 'second']) registry.register({
    name, description: `Return ${name}`, input_schema: { type: 'object', properties: {}, required: [], additionalProperties: false },
    execute: async () => { executions.push(name); return { content: `${name}-result` }; },
  });
  const client = new FakeClient([
    reply('tool_use', [call('a', 'first'), call('b', 'second')]),
    reply('end_turn', [{ type: 'text', text: 'Done after observing results.' }]),
  ]);
  const history = [];
  const result = await runAgent({ client, model: 'qwen2.5:3b', registry, history, goal: 'Use both tools.', io: { confirm: async () => true } });
  assert.equal(result.status, 'completed');
  assert.deepEqual(executions, ['first', 'second']);
  assert.deepEqual(client.requests[1].messages.at(-1).content.map(block => [block.tool_use_id, block.content, block.is_error]), [
    ['a', 'first-result', undefined], ['b', 'second-result', undefined],
  ]);
  assert.equal(client.requests[1].messages.at(-2).role, 'assistant');
});

test('returns tool errors to the model instead of swallowing them', async () => {
  const registry = emptyRegistry();
  registry.register({ name: 'fails', description: 'Always fails', input_schema: { type: 'object', properties: {}, required: [] }, execute: async () => { throw new Error('visible failure'); } });
  const client = new FakeClient([
    reply('tool_use', [call('failure-id', 'fails')]),
    reply('end_turn', [{ type: 'text', text: 'I saw the failure.' }]),
  ]);
  const result = await runAgent({ client, model: 'qwen2.5:3b', registry, history: [], goal: 'Try the tool.' });
  const toolResult = client.requests[1].messages.at(-1).content[0];
  assert.equal(result.status, 'completed');
  assert.equal(toolResult.is_error, true);
  assert.match(toolResult.content, /visible failure/);
});

test('does not execute partial tool calls after a max_tokens response', async () => {
  let executions = 0;
  const registry = emptyRegistry().register({ name: 'mutate', description: 'Mutate', input_schema: { type: 'object', properties: {}, required: [] }, execute: async () => { executions += 1; return { content: 'changed' }; } });
  const events = [];
  const client = new FakeClient([reply('max_tokens', [call('partial', 'mutate')], { input_tokens: 25, output_tokens: 64 })]);
  const result = await runAgent({ client, model: 'qwen2.5:3b', registry, history: [], goal: 'Change the project.', maxTokens: 64, onEvent: (event, data) => events.push({ event, data }) });
  assert.equal(result.status, 'paused');
  assert.equal(executions, 0);
  assert.equal(events.find(item => item.event === 'response_truncated').data.toolCallsDiscarded, 1);
});

test('feeds a failed independent verifier back into the loop before completion', async () => {
  const registry = emptyRegistry().register({ name: 'fix', description: 'Fix issue', input_schema: { type: 'object', properties: {}, required: [] }, execute: async () => ({ content: 'fixed' }) });
  const client = new FakeClient([
    reply('end_turn', [{ type: 'text', text: 'Done.' }]),
    reply('tool_use', [call('fix-id', 'fix')]),
    reply('end_turn', [{ type: 'text', text: 'Verified.' }]),
  ]);
  let verifications = 0;
  const result = await runAgent({
    client, model: 'qwen2.5:3b', registry, history: [], goal: 'Create a valid project.',
    verify: async () => (++verifications < 2 ? { ok: false, reason: 'main.py does not exist' } : { ok: true, reason: 'main.py is present' }),
  });
  assert.equal(result.text, 'Verified.');
  assert.equal(verifications, 2);
  assert.match(client.requests[1].messages.at(-1).content, /main.py does not exist/);
});

test('phase tool starts a fresh conversation and returns a short note', async () => {
  const registry = emptyRegistry();
  const client = new FakeClient([
    reply('tool_use', [call('phase-id', 'run_phase', { brief: 'Inspect main.py and report its entry point.' })]),
    reply('end_turn', [{ type: 'text', text: 'Phase note: entry point is main().' }]),
    reply('end_turn', [{ type: 'text', text: 'The entry point is main().' }]),
  ]);
  const result = await runAgent({ client, model: 'qwen2.5:3b', registry, history: [], goal: 'Inspect the project.' });
  assert.equal(result.text, 'The entry point is main().');
  assert.equal(client.requests[1].messages.length, 1);
  assert.match(client.requests[1].messages[0].content, /Inspect main.py/);
  assert.match(client.requests[2].messages.at(-1).content[0].content, /Phase note/);
});

test('halts before a model call beyond the task step budget', async () => {
  const registry = emptyRegistry().register({ name: 'one', description: 'One', input_schema: { type: 'object', properties: {}, required: [] }, execute: async () => ({ content: 'ok' }) });
  const client = new FakeClient([reply('tool_use', [call('one-id', 'one')])]);
  const result = await runAgent({ client, model: 'qwen2.5:3b', registry, history: [], goal: 'Use one.', limits: { maxSteps: 1 } });
  assert.equal(result.status, 'paused');
  assert.equal(client.requests.length, 1);
  assert.equal(result.budget.steps, 1);
});
