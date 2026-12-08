import test from 'node:test';
import assert from 'node:assert/strict';
import { OllamaMessagesClient } from '../src/model-client.mjs';

function event(type, data) {
  return `event: ${type}\ndata: ${JSON.stringify({ type, ...data })}\n\n`;
}

function eventResponse(frames, { chunkSize = Infinity, contentType = 'text/event-stream; charset=utf-8' } = {}) {
  const bytes = new TextEncoder().encode(frames.join(''));
  return new Response(new ReadableStream({
    start(controller) {
      for (let offset = 0; offset < bytes.length; offset += chunkSize) {
        controller.enqueue(bytes.slice(offset, offset + chunkSize));
      }
      controller.close();
    },
  }), { headers: { 'content-type': contentType } });
}

test('parses streamed text and complete tool input across arbitrary byte boundaries', async () => {
  let requestBody;
  const visibleDeltas = [];
  const client = new OllamaMessagesClient({
    baseUrl: 'http://ollama.test',
    fetchImpl: async (_url, options) => {
      requestBody = JSON.parse(options.body);
      return eventResponse([
        event('message_start', { message: { id: 'msg-1', model: 'gemma4:e4b', role: 'assistant', content: [], usage: { input_tokens: 8 } } }),
        event('content_block_start', { index: 0, content_block: { type: 'thinking', thinking: '' } }),
        event('content_block_delta', { index: 0, delta: { type: 'thinking_delta', thinking: 'private thought' } }),
        event('content_block_stop', { index: 0 }),
        event('content_block_start', { index: 1, content_block: { type: 'text', text: '' } }),
        event('content_block_delta', { index: 1, delta: { type: 'text_delta', text: 'Olá 👋' } }),
        event('content_block_stop', { index: 1 }),
        event('content_block_start', { index: 2, content_block: { type: 'tool_use', id: 'call-1', name: 'web_search', input: {} } }),
        event('content_block_delta', { index: 2, delta: { type: 'input_json_delta', partial_json: '{"query":' } }),
        event('content_block_delta', { index: 2, delta: { type: 'input_json_delta', partial_json: '"harness"}' } }),
        event('content_block_stop', { index: 2 }),
        event('message_delta', { delta: { stop_reason: 'tool_use', stop_sequence: null }, usage: { output_tokens: 11 } }),
        event('message_stop', {}),
      ], { chunkSize: 1 });
    },
  });

  const result = await client.createMessage({
    model: 'gemma4:e4b', maxTokens: 128, system: 'system', messages: [], tools: [], stream: true,
    onStream: delta => visibleDeltas.push(delta),
  });

  assert.equal(requestBody.stream, true);
  assert.deepEqual(result.content[1], { type: 'text', text: 'Olá 👋' });
  assert.deepEqual(result.content[2], { type: 'tool_use', id: 'call-1', name: 'web_search', input: { query: 'harness' } });
  assert.equal(result.stop_reason, 'tool_use');
  assert.equal(result.usage.input_tokens, 8);
  assert.equal(result.usage.output_tokens, 11);
  assert.deepEqual(visibleDeltas.filter(delta => delta.type === 'text_delta').map(delta => delta.text), ['Olá 👋']);
  assert.equal(visibleDeltas.some(delta => delta.type === 'thinking_delta' && delta.thinking), false);
  assert.equal(result.streamTimings.firstTextMs >= 0, true);
});

test('returns incomplete streamed tool calls as discarded metadata after max_tokens', async () => {
  const client = new OllamaMessagesClient({
    fetchImpl: async () => eventResponse([
      event('message_start', { message: { content: [] } }),
      event('content_block_start', { index: 0, content_block: { type: 'tool_use', id: 'call-1', name: 'write_file', input: {} } }),
      event('content_block_delta', { index: 0, delta: { type: 'input_json_delta', partial_json: '{"path":' } }),
      event('content_block_stop', { index: 0 }),
      event('message_delta', { delta: { stop_reason: 'max_tokens', stop_sequence: null }, usage: { output_tokens: 32 } }),
      event('message_stop', {}),
    ]),
  });

  const result = await client.createMessage({ model: 'test', maxTokens: 32, messages: [], stream: true });
  assert.deepEqual(result.content, []);
  assert.deepEqual(result.truncatedToolCalls, [{ id: 'call-1', name: 'write_file' }]);
  assert.equal(result.stop_reason, 'max_tokens');
});

test('rejects a stream that ends before message_stop', async () => {
  const client = new OllamaMessagesClient({
    fetchImpl: async () => eventResponse([
      event('message_start', { message: { content: [] } }),
      event('content_block_start', { index: 0, content_block: { type: 'text', text: '' } }),
      event('content_block_delta', { index: 0, delta: { type: 'text_delta', text: 'partial' } }),
    ]),
  });

  await assert.rejects(client.createMessage({ model: 'test', maxTokens: 32, messages: [], stream: true }), /ended before message_stop/);
});

test('accepts JSON from an Ollama server that does not return an event stream', async () => {
  const client = new OllamaMessagesClient({
    fetchImpl: async () => new Response(JSON.stringify({ role: 'assistant', content: [{ type: 'text', text: 'complete' }], stop_reason: 'end_turn' }), {
      headers: { 'content-type': 'application/json' },
    }),
  });
  const result = await client.createMessage({ model: 'test', maxTokens: 32, messages: [], stream: true });
  assert.equal(result.content[0].text, 'complete');
  assert.equal(result.streamTimings.firstTextMs, null);
});
