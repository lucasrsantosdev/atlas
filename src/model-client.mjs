const API_VERSION = '2023-06-01';

function parseSseFrame(frame) {
  let eventName = '';
  const data = [];
  for (const rawLine of frame.split('\n')) {
    const line = rawLine.replace(/\r$/, '');
    if (!line || line.startsWith(':')) continue;
    const separator = line.indexOf(':');
    const field = separator < 0 ? line : line.slice(0, separator);
    const value = separator < 0 ? '' : line.slice(separator + 1).replace(/^ /, '');
    if (field === 'event') eventName = value;
    else if (field === 'data') data.push(value);
  }
  if (!data.length) return null;
  const payload = JSON.parse(data.join('\n'));
  if (!payload.type && eventName) payload.type = eventName;
  return payload;
}

async function readMessageStream(response, { onStream, requestStartedAt, headersAt }) {
  if (!response.body) throw new Error('Ollama returned an empty streaming response.');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let message = {};
  let usage = {};
  let stopped = false;
  let firstTextAt = null;
  const blocks = new Map();
  const partialInputs = new Map();

  const processFrame = frame => {
    const event = parseSseFrame(frame);
    if (!event) return;
    if (event.type === 'error') {
      const detail = event.error?.message || event.message || 'Ollama reported a streaming error.';
      throw new Error(detail);
    }
    if (event.type === 'message_start') {
      message = { ...(event.message || {}) };
      usage = { ...(event.message?.usage || {}) };
      return;
    }
    if (event.type === 'content_block_start') {
      const block = { ...(event.content_block || {}) };
      if (block.type === 'text') block.text ||= '';
      if (block.type === 'thinking') block.thinking ||= '';
      if (block.type === 'tool_use') {
        block.input ??= {};
        partialInputs.set(event.index, '');
      }
      blocks.set(event.index, block);
      return;
    }
    if (event.type === 'content_block_delta') {
      const block = blocks.get(event.index);
      if (!block) throw new Error(`Ollama streamed a delta for unknown content block ${event.index}.`);
      if (event.delta?.type === 'text_delta') {
        block.text = `${block.text || ''}${event.delta.text || ''}`;
        const text = event.delta.text || '';
        if (text) {
          firstTextAt ??= Date.now();
          onStream?.({ type: 'text_delta', text, index: event.index });
        }
      } else if (event.delta?.type === 'thinking_delta') {
        block.thinking = `${block.thinking || ''}${event.delta.thinking || ''}`;
        onStream?.({ type: 'thinking_delta', index: event.index });
      } else if (event.delta?.type === 'input_json_delta' && block.type === 'tool_use') {
        partialInputs.set(event.index, `${partialInputs.get(event.index) || ''}${event.delta.partial_json || ''}`);
      } else if (event.delta?.type === 'signature_delta' && block.type === 'thinking') {
        block.signature = `${block.signature || ''}${event.delta.signature || ''}`;
      }
      return;
    }
    if (event.type === 'message_delta') {
      message.stop_reason = event.delta?.stop_reason ?? message.stop_reason ?? null;
      message.stop_sequence = event.delta?.stop_sequence ?? message.stop_sequence ?? null;
      usage = { ...usage, ...(event.usage || {}) };
      return;
    }
    if (event.type === 'message_stop') stopped = true;
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
      let boundary = buffer.indexOf('\n\n');
      while (boundary >= 0) {
        processFrame(buffer.slice(0, boundary));
        buffer = buffer.slice(boundary + 2);
        boundary = buffer.indexOf('\n\n');
      }
    }
    buffer += decoder.decode().replace(/\r\n/g, '\n');
    if (buffer.trim()) processFrame(buffer);
  } catch (error) {
    await reader.cancel(error).catch(() => {});
    throw error;
  } finally {
    reader.releaseLock();
  }

  if (!stopped) throw new Error('Ollama streaming response ended before message_stop; partial content and tool calls were discarded.');
  const truncatedToolCalls = [];
  for (const [index, partialJson] of partialInputs) {
    if (!partialJson) continue;
    const block = blocks.get(index);
    try { block.input = JSON.parse(partialJson); }
    catch {
      if (message.stop_reason !== 'max_tokens') {
        throw new Error(`Ollama returned incomplete JSON for streamed tool call ${block?.name || index}; no tool was executed.`);
      }
      truncatedToolCalls.push({ id: block?.id || null, name: block?.name || 'unknown' });
      blocks.delete(index);
    }
  }
  const completeContent = [...blocks.entries()].sort(([left], [right]) => left - right).map(([, block]) => block);
  return {
    ...message,
    type: message.type || 'message',
    role: message.role || 'assistant',
    content: completeContent,
    truncatedToolCalls,
    usage,
    streamTimings: {
      headersMs: headersAt - requestStartedAt,
      firstTextMs: firstTextAt === null ? null : firstTextAt - requestStartedAt,
      durationMs: Date.now() - requestStartedAt,
    },
  };
}

export class OllamaMessagesClient {
  constructor({ baseUrl = process.env.OLLAMA_BASE_URL || 'http://localhost:11434', fetchImpl = fetch } = {}) {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
    this.fetchImpl = fetchImpl;
  }

  async getModelContextLimit(model, signal) {
    try {
      const timeout = AbortSignal.timeout(1_500);
      const requestSignal = signal ? AbortSignal.any([signal, timeout]) : timeout;
      const response = await this.fetchImpl(`${this.baseUrl}/api/show`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ model }),
        signal: requestSignal,
      });
      if (!response.ok) return null;
      const info = (await response.json())?.model_info || {};
      const architecture = info['general.architecture'];
      const architectureLimit = architecture ? Number(info[`${architecture}.context_length`]) : 0;
      if (Number.isSafeInteger(architectureLimit) && architectureLimit > 0) return architectureLimit;
      const limits = Object.entries(info)
        .filter(([key, value]) => key.endsWith('.context_length') && Number.isSafeInteger(Number(value)) && Number(value) > 0)
        .map(([, value]) => Number(value));
      return limits.length ? Math.max(...limits) : null;
    } catch { return null; }
  }

  async getRunningContext(model, signal) {
    try {
      const timeout = AbortSignal.timeout(1_000);
      const requestSignal = signal ? AbortSignal.any([signal, timeout]) : timeout;
      const response = await this.fetchImpl(`${this.baseUrl}/api/ps`, { signal: requestSignal });
      if (!response.ok) return null;
      const entries = (await response.json())?.models || [];
      const normalize = value => {
        const name = String(value || '').toLowerCase();
        return name.includes(':') ? name : `${name}:latest`;
      };
      const wanted = normalize(model);
      const loaded = entries.find(entry => normalize(entry.name) === wanted || normalize(entry.model) === wanted);
      const contextLength = Number(loaded?.context_length);
      return Number.isSafeInteger(contextLength) && contextLength > 0 ? contextLength : null;
    } catch { return null; }
  }

  async createMessage({ model, maxTokens, system, messages, tools, temperature = 0.2, signal, stream = false, onStream }) {
    const requestStartedAt = Date.now();
    const response = await this.fetchImpl(`${this.baseUrl}/v1/messages`, {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        'anthropic-version': API_VERSION,
        'x-api-key': 'ollama',
      },
      body: JSON.stringify({
        model,
        max_tokens: maxTokens,
        system,
        messages,
        tools,
        temperature,
        stream,
      }),
      signal,
    });
    const headersAt = Date.now();
    if (!response.ok) {
      const body = (await response.text()).slice(0, 4000);
      const error = new Error(`Ollama HTTP ${response.status}: ${body}`);
      error.status = response.status;
      const retryAfter = Number(response.headers.get('retry-after'));
      if (Number.isFinite(retryAfter) && retryAfter > 0) error.retryAfterMs = Math.min(5_000, retryAfter * 1000);
      throw error;
    }
    const contentType = response.headers.get('content-type') || '';
    if (!stream) {
      const result = await response.json();
      return result;
    }
    if (!contentType.toLowerCase().includes('text/event-stream')) {
      onStream?.({ type: 'stream_unavailable', headersMs: headersAt - requestStartedAt });
      const result = await response.json();
      result.streamTimings = { headersMs: headersAt - requestStartedAt, firstTextMs: null, durationMs: Date.now() - requestStartedAt };
      return result;
    }
    onStream?.({ type: 'stream_open', headersMs: headersAt - requestStartedAt });
    return readMessageStream(response, { onStream, requestStartedAt, headersAt });
  }
}

export function extractVisibleText(content = []) {
  return content.filter(block => block?.type === 'text').map(block => block.text || '').join('\n').trim();
}
