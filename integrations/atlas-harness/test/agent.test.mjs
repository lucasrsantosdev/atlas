import test from 'node:test';
import assert from 'node:assert/strict';
import { runAgent } from '../src/agent.mjs';
import { ToolRegistry } from '../src/tool-registry.mjs';

const emptyRegistry = () => new ToolRegistry();
const call = (id, name, input = {}) => ({ type: 'tool_use', id, name, input });
const reply = (stop_reason, content, usage = { input_tokens: 10, output_tokens: 5 }) => ({ stop_reason, content, usage });

test('defaults to unlimited Ollama generation while sending the context window setting', async () => {
  const client = new FakeClient([reply('end_turn', [{ type: 'text', text: 'Done.' }])]);
  const events = [];
  const result = await runAgent({
    client, model: 'gemma4:e4b', registry: emptyRegistry(), history: [], goal: 'Answer.', numCtx: 10_000,
    onEvent: (event, data) => events.push({ event, data }),
  });
  assert.equal(result.status, 'completed');
  assert.equal(client.requests[0].maxTokens, -1);
  assert.equal(client.requests[0].numCtx, 10_000);
  assert.equal(events.find(item => item.event === 'inference_started').data.maxTokens, -1);
  assert.ok(events.find(item => item.event === 'inference_started').data.estimatedOutputCapacityTokens > 0);
});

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

test('forwards streamed visible text and waits for the complete response before executing tools', async () => {
  let streamFinished = false;
  const progress = [];
  const registry = emptyRegistry().register({
    name: 'lookup', description: 'Look up a value', input_schema: { type: 'object', properties: {}, required: [], additionalProperties: false },
    execute: async () => { assert.equal(streamFinished, true); return { content: 'looked up' }; },
  });
  let calls = 0;
  const client = {
    async createMessage(request) {
      calls += 1;
      assert.equal(request.stream, true);
      request.onStream({ type: 'thinking_delta' });
      request.onStream({ type: 'text_delta', text: calls === 1 ? 'Working ' : 'Done.' });
      if (calls === 1) {
        streamFinished = true;
        return reply('tool_use', [call('stream-call', 'lookup')]);
      }
      return reply('end_turn', [{ type: 'text', text: 'Done.' }]);
    },
  };

  const result = await runAgent({
    client, model: 'gemma4:e4b', registry, history: [], goal: 'Look up then answer.', streamResponses: true,
    onEvent: (name, data) => progress.push({ name, data }),
  });

  assert.equal(result.status, 'completed');
  assert.deepEqual(progress.filter(item => item.name === 'inference_text_delta').map(item => item.data.text), ['Working ', 'Done.']);
  assert.equal(progress.some(item => JSON.stringify(item).includes('private')), false);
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
  const client = new FakeClient([
    reply('max_tokens', [call('partial', 'mutate')], { input_tokens: 25, output_tokens: 64 }),
    reply('end_turn', [{ type: 'text', text: 'The change is complete and verified.' }]),
  ]);
  const result = await runAgent({ client, model: 'qwen2.5:3b', registry, history: [], goal: 'Change the project.', maxTokens: 64, onEvent: (event, data) => events.push({ event, data }) });
  assert.equal(result.status, 'completed');
  assert.equal(executions, 0);
  assert.equal(events.find(item => item.event === 'response_truncated').data.toolCallsDiscarded, 1);
  assert.equal(events.find(item => item.event === 'response_truncated').data.continuationScheduled, true);
  assert.match(client.requests[1].messages.at(-1).content, /nenhuma chamada de ferramenta/i);
  assert.equal(result.history.some(message => message.role === 'assistant' && message.content?.[0]?.text?.includes('Change the project.')), false);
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

test('terminal-media style domain cannot recover and execute a pending run_phase call', async () => {
  const client = new FakeClient([
    reply('tool_use', [call('disabled-phase', 'run_phase', { brief: 'Do work.' })]),
    reply('end_turn', [{ type: 'text', text: 'I saw that phases are unavailable.' }]),
  ]);
  const events = [];
  const result = await runAgent({
    client, model: 'gemma4:e4b', registry: emptyRegistry(), history: [], goal: 'Continue.', enablePhases: false,
    onEvent: (event, data) => events.push({ event, data }),
  });
  assert.equal(result.status, 'completed');
  assert.equal(events.some(item => item.event === 'phase_started'), false);
  assert.match(client.requests[1].messages.at(-1).content[0].content, /run_phase is disabled/);
});

test('halts before a model call beyond the task step budget', async () => {
  const registry = emptyRegistry().register({ name: 'one', description: 'One', input_schema: { type: 'object', properties: {}, required: [] }, execute: async () => ({ content: 'ok' }) });
  const client = new FakeClient([reply('tool_use', [call('one-id', 'one')])]);
  const result = await runAgent({ client, model: 'qwen2.5:3b', registry, history: [], goal: 'Use one.', limits: { maxSteps: 1 } });
  assert.equal(result.status, 'paused');
  assert.equal(client.requests.length, 1);
  assert.equal(result.budget.steps, 1);
});

test('preserves partial streamed response in the checkpoint when inference fails', async () => {
  const history = [];
  const checkpoints = [];
  const client = {
    async createMessage(request) {
      request.onStream({ type: 'text_delta', text: 'Partial answer that should survive the connection failure.' });
      throw new Error('connection reset');
    },
  };
  const result = await runAgent({
    client, model: 'qwen2.5:3b', registry: emptyRegistry(), history,
    goal: 'Complete the current task.', streamResponses: true,
    limits: { maxInferenceRetries: 0 },
    onCheckpoint: async checkpoint => checkpoints.push(checkpoint),
  });
  assert.equal(result.status, 'paused');
  assert.ok(history.some(message => message.role === 'assistant' && message.content?.[0]?.text?.includes('Partial answer')));
  assert.ok(history.some(message => message.role === 'user' && message.atlasContinuation && /CONTINUACAO INTERNA/.test(message.content)));
  assert.equal(checkpoints.at(-1).status, 'paused');
});
