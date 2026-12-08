import test from 'node:test';
import assert from 'node:assert/strict';
import { OllamaChatClient } from '../src/model-client.mjs';

function ndjsonResponse(chunks, { chunkSize = Infinity, contentType = 'application/x-ndjson' } = {}) {
  const bytes = new TextEncoder().encode(chunks.map(chunk => `${JSON.stringify(chunk)}\n`).join(''));
  return new Response(new ReadableStream({
    start(controller) {
      for (let offset = 0; offset < bytes.length; offset += chunkSize) controller.enqueue(bytes.slice(offset, offset + chunkSize));
      controller.close();
    },
  }), { headers: { 'content-type': contentType } });
}

test('sends native Ollama options and converts tools, tool results, and images', async () => {
  let requestUrl;
  let requestBody;
  const client = new OllamaChatClient({
    baseUrl: 'http://ollama.test',
    fetchImpl: async (url, options) => {
      requestUrl = url;
      requestBody = JSON.parse(options.body);
      return new Response(JSON.stringify({ model: 'gemma4:e4b', message: { role: 'assistant', content: 'ok' }, done: true, done_reason: 'stop', prompt_eval_count: 7, eval_count: 2 }), {
        headers: { 'content-type': 'application/json' },
      });
    },
  });
  const result = await client.createMessage({
    model: 'gemma4:e4b', maxTokens: -1, numCtx: 10_000, system: 'system', stream: false, temperature: 0.2,
    tools: [{ name: 'lookup', description: 'Look up facts', input_schema: { type: 'object', properties: { q: { type: 'string' } }, required: ['q'] } }],
    messages: [
      { role: 'user', content: 'Find a fact' },
      { role: 'assistant', content: [{ type: 'tool_use', id: 'call-1', name: 'lookup', input: { q: 'Atlas' } }] },
      { role: 'user', content: [{ type: 'tool_result', tool_use_id: 'call-1', content: [{ type: 'text', text: 'result' }, { type: 'image', source: { type: 'base64', data: 'aW1n' } }] }] },
    ],
  });

  assert.equal(requestUrl, 'http://ollama.test/api/chat');
  assert.deepEqual(requestBody.options, { num_predict: -1, num_ctx: 10_000, temperature: 0.2 });
  assert.equal(requestBody.messages[0].role, 'system');
  assert.deepEqual(requestBody.tools[0].function.parameters, { type: 'object', properties: { q: { type: 'string' } }, required: ['q'] });
  assert.deepEqual(requestBody.messages[2].tool_calls[0].function, { name: 'lookup', arguments: { q: 'Atlas' } });
  assert.equal(requestBody.messages[3].role, 'tool');
  assert.deepEqual(requestBody.messages[4].images, ['aW1n']);
  assert.equal(result.stop_reason, 'end_turn');
  assert.equal(result.usage.input_tokens, 7);
  assert.equal(result.usage.output_tokens, 2);
});

test('parses streamed native text and complete tool calls across arbitrary byte boundaries', async () => {
  let requestBody;
  const visibleDeltas = [];
  const client = new OllamaChatClient({
    baseUrl: 'http://ollama.test',
    fetchImpl: async (_url, options) => {
      requestBody = JSON.parse(options.body);
      return ndjsonResponse([
        { model: 'gemma4:e4b', message: { role: 'assistant', content: 'Olá ' }, done: false },
        { model: 'gemma4:e4b', message: { role: 'assistant', content: '👋', tool_calls: [{ index: 0, function: { name: 'web_search', arguments: '{"query":' } }] }, done: false },
        { model: 'gemma4:e4b', message: { role: 'assistant', content: '', tool_calls: [{ index: 0, function: { name: 'web_search', arguments: '"harness"}' } }] }, done: true, done_reason: 'stop', prompt_eval_count: 8, eval_count: 11 },
      ], { chunkSize: 1 });
    },
  });

  const result = await client.createMessage({
    model: 'gemma4:e4b', maxTokens: -1, numCtx: 8192, system: 'system', messages: [], tools: [], stream: true,
    onStream: delta => visibleDeltas.push(delta),
  });

  assert.equal(requestBody.stream, true);
  assert.equal(requestBody.options.num_predict, -1);
  assert.equal(requestBody.options.num_ctx, 8192);
  assert.equal(result.content.find(block => block.type === 'text').text, 'Olá 👋');
  const call = result.content.find(block => block.type === 'tool_use');
  assert.equal(call.name, 'web_search');
  assert.deepEqual(call.input, { query: 'harness' });
  assert.equal(result.stop_reason, 'tool_use');
  assert.equal(result.usage.input_tokens, 8);
  assert.equal(result.usage.output_tokens, 11);
  assert.deepEqual(visibleDeltas.filter(delta => delta.type === 'text_delta').map(delta => delta.text), ['Olá ', '👋']);
});

test('normalizes native Ollama length stop so the agent can continue without executing tool calls', async () => {
  const client = new OllamaChatClient({
    fetchImpl: async () => new Response(JSON.stringify({ model: 'test', message: { role: 'assistant', content: 'unfinished', tool_calls: [{ function: { name: 'write_file', arguments: { path: 'partial.py' } } }] }, done: true, done_reason: 'length', eval_count: 32 }), {
      headers: { 'content-type': 'application/json' },
    }),
  });
  const result = await client.createMessage({ model: 'test', maxTokens: -1, numCtx: 4096, messages: [], stream: false });
  assert.equal(result.stop_reason, 'max_tokens');
  assert.equal(result.content[0].text, 'unfinished');
  assert.equal(result.content[1].type, 'tool_use');
});

test('rejects a native stream that ends before its final done event', async () => {
  const client = new OllamaChatClient({ fetchImpl: async () => ndjsonResponse([{ model: 'test', message: { role: 'assistant', content: 'partial' }, done: false }]) });
  await assert.rejects(client.createMessage({ model: 'test', maxTokens: -1, numCtx: 4096, messages: [], stream: true }), /ended before the final done event/);
});
