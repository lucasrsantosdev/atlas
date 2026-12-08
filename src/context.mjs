export const MAX_TOOL_RESULT_CHARS = 12_000;

export function fitToolResult(value, limit = MAX_TOOL_RESULT_CHARS) {
  const text = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
  if (text.length <= limit) return { content: text, truncated: false };
  return {
    content: `${text.slice(0, limit)}\n\n[Resultado cortado pelo harness. Peça uma parte menor ou leia um trecho específico.]`,
    truncated: true,
  };
}

export function estimateMessageChars(messages) {
  return JSON.stringify(messages, (key, value) => {
    if (value?.type === 'atlas_image_ref') return { type: value.type, path: value.path, media_type: value.media_type, estimated_tokens: value.estimated_tokens };
    if (value?.type === 'image' && value.source?.data) return { type: 'image', media_type: value.source.media_type };
    return value;
  }).length;
}

export function estimateInputTokens(messages, charsPerToken = 4) {
  let imageTokens = 0;
  const visit = value => {
    if (!value || typeof value !== 'object') return;
    if (value.type === 'atlas_image_ref' || (value.type === 'image' && value.source?.data)) {
      imageTokens += Number.isSafeInteger(value.estimated_tokens) && value.estimated_tokens > 0 ? value.estimated_tokens : 1024;
      return;
    }
    for (const child of Array.isArray(value) ? value : Object.values(value)) visit(child);
  };
  visit(messages);
  return Math.ceil(estimateMessageChars(messages) / charsPerToken) + imageTokens;
}

function resultSummary(message, assistantMessage) {
  const blocks = Array.isArray(message.content) ? message.content : [];
  const calls = new Map((Array.isArray(assistantMessage?.content) ? assistantMessage.content : [])
    .filter(block => block?.type === 'tool_use').map(block => [block.id, block]));
  return blocks.filter(block => block?.type === 'tool_result').map(block => {
    const body = typeof block.content === 'string' ? block.content : JSON.stringify(block.content);
    const call = calls.get(block.tool_use_id);
    const input = call?.input || {};
    const reference = input.path || input.url || input.command || input.query || '';
    return `${call?.name || block.tool_use_id || 'tool'}${reference ? `(${String(reference).slice(0, 100)})` : ''}${block.is_error ? ' [error]' : ''}: ${body.slice(0, 350).replace(/\s+/g, ' ')}`;
  });
}

/** Remove complete old tool-use/result pairs; never leaves an orphan tool result. */
export function compactMessages(messages, { maxChars, keepRecentPairs = 3 } = {}) {
  if (estimateMessageChars(messages) <= maxChars) return { messages, compacted: false };
  const firstUserIndex = messages.findIndex(message => message.role === 'user');
  if (firstUserIndex < 0) return { messages, compacted: false };
  const originalGoal = messages[firstUserIndex];
  const remainder = messages.slice(firstUserIndex + 1);
  const pairs = [];
  for (let i = 0; i < remainder.length; i += 1) {
    const current = remainder[i];
    const usesTools = current.role === 'assistant' && Array.isArray(current.content) && current.content.some(block => block?.type === 'tool_use');
    const next = remainder[i + 1];
    const hasResults = next?.role === 'user' && Array.isArray(next.content) && next.content.some(block => block?.type === 'tool_result');
    if (usesTools && hasResults) {
      pairs.push([current, next]);
      i += 1;
    }
  }
  const pairSet = new Set(pairs.flat());
  const other = remainder.filter(message => !pairSet.has(message));
  const userTurns = other.filter(message => message.role === 'user' && typeof message.content === 'string');
  const recentOther = other.filter(message => !(message.role === 'user' && typeof message.content === 'string')).slice(-4);
  const keptOther = [...userTurns, ...recentOther];
  const keptOtherSet = new Set(keptOther);
  const removedPairs = pairs.slice(0, Math.max(0, pairs.length - keepRecentPairs));
  let retainedPairs = pairs.slice(-keepRecentPairs);
  const summaries = removedPairs.flatMap(pair => resultSummary(pair[1], pair[0]));
  const makeSummary = () => summaries.length
    ? { role: 'user', content: `[Resumo factual de ações antigas; resultados completos omitidos para caber no contexto]\n${summaries.slice(-12).join('\n')}` }
    : null;
  const compose = () => [originalGoal, ...(makeSummary() ? [makeSummary()] : []), ...remainder.filter(message => {
    if (removedPairs.flat().includes(message)) return false;
    return pairSet.has(message) || keptOtherSet.has(message);
  })];
  let nextMessages = compose();
  while (estimateMessageChars(nextMessages) > maxChars && retainedPairs.length > 1) {
    const oldest = retainedPairs.shift();
    removedPairs.push(oldest);
    summaries.push(...resultSummary(oldest[1], oldest[0]));
    nextMessages = compose();
  }
  if (estimateMessageChars(nextMessages) > maxChars) {
    let excess = estimateMessageChars(nextMessages) - maxChars;
    for (const message of nextMessages) {
      if (message.role !== 'user' || !Array.isArray(message.content)) continue;
      for (const block of message.content) {
        if (block?.type !== 'tool_result' || typeof block.content !== 'string' || block.content.length < 300) continue;
        const cut = Math.min(block.content.length - 240, excess + 120);
        block.content = `${block.content.slice(0, Math.max(120, block.content.length - cut))}\n[resultado resumido pelo harness]`;
        excess = estimateMessageChars(nextMessages) - maxChars;
        if (excess <= 0) break;
      }
      if (excess <= 0) break;
    }
  }
  const compacted = estimateMessageChars(nextMessages) < estimateMessageChars(messages);
  return { messages: nextMessages, compacted };
}
