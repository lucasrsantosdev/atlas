import { randomUUID } from 'node:crypto';
import { Agent } from 'undici';

function plainText(value) {
  if (typeof value === 'string') return value;
  if (!Array.isArray(value)) return JSON.stringify(value ?? '');
  return value.map(block => block?.type === 'text' ? block.text || '' : '').filter(Boolean).join('\n');
}

function toOllamaMessages(system, messages = []) {
  const result = [];
  const toolNames = new Map();
  if (system) result.push({ role: 'system', content: system });

  for (const message of messages) {
    const blocks = Array.isArray(message.content) ? message.content : [{ type: 'text', text: String(message.content || '') }];
    if (message.role === 'assistant') {
      const text = blocks.filter(block => block?.type === 'text').map(block => block.text || '').join('\n');
      const thinking = blocks.filter(block => block?.type === 'thinking').map(block => block.thinking || '').join('\n');
      const toolCalls = blocks.filter(block => block?.type === 'tool_use').map(block => {
        toolNames.set(block.id, block.name);
        return { function: { name: block.name, arguments: block.input && typeof block.input === 'object' ? block.input : {} } };
      });
      if (text || thinking || toolCalls.length) result.push({ role: 'assistant', content: text, ...(thinking ? { thinking } : {}), ...(toolCalls.length ? { tool_calls: toolCalls } : {}) });
      continue;
    }

    let text = '';
    let images = [];
    const flushUser = () => {
      if (text || images.length) result.push({ role: 'user', content: text, ...(images.length ? { images } : {}) });
      text = '';
      images = [];
    };
    for (const block of blocks) {
      if (block?.type === 'text') text += `${text ? '\n' : ''}${block.text || ''}`;
      else if (block?.type === 'image' && block.source?.type === 'base64' && block.source.data) images.push(block.source.data);
      else if (block?.type === 'tool_result') {
        flushUser();
        const name = toolNames.get(block.tool_use_id);
        const resultBlocks = Array.isArray(block.content) ? block.content : [];
        const resultImages = resultBlocks.filter(item => item?.type === 'image' && item.source?.type === 'base64' && item.source.data).map(item => item.source.data);
        const resultText = plainText(block.content);
        if (name) result.push({ role: 'tool', tool_name: name, content: `${block.is_error ? 'Tool error: ' : ''}${resultText}${resultImages.length ? ' Image content follows in a separate user message.' : ''}` });
        else result.push({ role: 'user', content: `Tool result: ${plainText(block.content)}` });
        if (resultImages.length) result.push({ role: 'user', content: 'Image content returned by the previous tool call.', images: resultImages });
      }
    }
    flushUser();
  }
  return result;
}

function normalizeOllamaResponse(payload, requestStartedAt, firstTextAt = null) {
  const message = payload?.message || {};
  const content = [];
  if (message.thinking) content.push({ type: 'thinking', thinking: message.thinking });
  if (message.content) content.push({ type: 'text', text: message.content });
  const toolCalls = Array.isArray(message.tool_calls) ? message.tool_calls : [];
  for (const call of toolCalls) {
    const fn = call.function || {};
    let input = fn.arguments ?? {};
    if (typeof input === 'string') {
      try { input = input.trim() ? JSON.parse(input) : {}; } catch { input = null; }
    }
    content.push({ type: 'tool_use', id: call.id || `ollama_${randomUUID()}`, name: fn.name || '', input });
  }
  const doneReason = String(payload?.done_reason || '').toLowerCase();
  const stop_reason = doneReason === 'length' || doneReason === 'max_tokens'
    ? 'max_tokens'
    : toolCalls.length ? 'tool_use' : 'end_turn';
  return {
    id: payload?.id || `ollama_${randomUUID()}`,
    type: 'message', role: 'assistant', model: payload?.model,
    content, stop_reason,
    usage: { input_tokens: Number(payload?.prompt_eval_count || 0), output_tokens: Number(payload?.eval_count || 0) },
    streamTimings: { headersMs: null, firstTextMs: firstTextAt === null ? null : firstTextAt - requestStartedAt, durationMs: Date.now() - requestStartedAt },
  };
}

async function readOllamaChatStream(response, { onStream, requestStartedAt, headersAt }) {
  if (!response.body) throw new Error('Ollama returned an empty streaming response.');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let payload = {};
  let done = false;
  let firstTextAt = null;
  let fullContent = '';
  let fullThinking = '';
  const toolCalls = new Map();
  const processLine = line => {
    if (!line.trim()) return;
    const chunk = JSON.parse(line);
    if (chunk.error) throw new Error(String(chunk.error));
    if (chunk.message) {
      payload.model = chunk.model || payload.model;
      payload.message ||= { role: chunk.message.role || 'assistant', content: '', thinking: '' };
      if (chunk.message.content) {
        fullContent += chunk.message.content;
        firstTextAt ??= Date.now();
        onStream?.({ type: 'text_delta', text: chunk.message.content });
      }
      if (chunk.message.thinking) fullThinking += chunk.message.thinking;
      for (const [index, call] of (chunk.message.tool_calls || []).entries()) {
        const key = call.index ?? index;
        const previous = toolCalls.get(key);
        const previousArgs = previous?.function?.arguments;
        const nextArgs = call.function?.arguments;
        const argumentsValue = typeof previousArgs === 'string' && typeof nextArgs === 'string'
          ? (nextArgs.startsWith(previousArgs) ? nextArgs : `${previousArgs}${nextArgs}`)
          : nextArgs ?? previousArgs;
        toolCalls.set(key, {
          ...previous,
          ...call,
          function: { ...(previous?.function || {}), ...(call.function || {}), ...(argumentsValue !== undefined ? { arguments: argumentsValue } : {}) },
        });
      }
    }
    if (chunk.done) {
      done = true;
      payload = { ...payload, ...chunk };
    }
  };
  try {
    while (true) {
      const { value, done: ended } = await reader.read();
      if (ended) break;
      buffer += decoder.decode(value, { stream: true });
      let newline = buffer.indexOf('\n');
      while (newline >= 0) {
        processLine(buffer.slice(0, newline));
        buffer = buffer.slice(newline + 1);
        newline = buffer.indexOf('\n');
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) processLine(buffer);
  } catch (error) {
    await reader.cancel(error).catch(() => {});
    throw error;
  } finally { reader.releaseLock(); }
  if (!done) throw new Error('Ollama chat stream ended before the final done event; partial tool calls were discarded.');
  payload.message = {
    role: payload.message?.role || 'assistant',
    content: fullContent,
    thinking: fullThinking,
    ...(toolCalls.size ? { tool_calls: [...toolCalls.entries()].sort(([a], [b]) => a - b).map(([, call]) => call) } : {}),
  };
  const result = normalizeOllamaResponse(payload, requestStartedAt, firstTextAt);
  result.streamTimings.headersMs = headersAt - requestStartedAt;
  return result;
}

export class OllamaChatClient {
  constructor({ baseUrl = process.env.OLLAMA_BASE_URL || 'http://localhost:11434', fetchImpl = fetch, dispatcher } = {}) {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
    this.fetchImpl = fetchImpl;
    this.dispatcher = dispatcher ?? (fetchImpl === fetch ? new Agent({ headersTimeout: 0, bodyTimeout: 0 }) : undefined);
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

  async createMessage({ model, maxTokens = -1, numCtx = 4096, system, messages, tools, temperature = 0.2, signal, stream = false, onStream }) {
    const requestStartedAt = Date.now();
    const ollamaTools = (tools || []).map(tool => ({
      type: 'function',
      function: { name: tool.name, description: tool.description || '', parameters: tool.input_schema || { type: 'object', properties: {} } },
    }));
    const requestOptions = {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        model,
        messages: toOllamaMessages(system, messages),
        tools: ollamaTools,
        options: { num_predict: maxTokens, num_ctx: numCtx, temperature },
        stream,
      }),
      signal,
    };
    if (this.dispatcher) requestOptions.dispatcher = this.dispatcher;
    const response = await this.fetchImpl(`${this.baseUrl}/api/chat`, requestOptions);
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
    if (!stream || !contentType.toLowerCase().includes('ndjson')) return normalizeOllamaResponse(await response.json(), requestStartedAt);
    onStream?.({ type: 'stream_open', headersMs: headersAt - requestStartedAt });
    return readOllamaChatStream(response, { onStream, requestStartedAt, headersAt });
  }
}

// Kept as an import alias for consumers from earlier Atlas builds.
export const OllamaMessagesClient = OllamaChatClient;

export function extractVisibleText(content = []) {
  return content.filter(block => block?.type === 'text').map(block => block.text || '').join('\n').trim();
}
