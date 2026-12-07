const API_VERSION = '2023-06-01';

export class OllamaMessagesClient {
  constructor({ baseUrl = process.env.OLLAMA_BASE_URL || 'http://localhost:11434', fetchImpl = fetch } = {}) {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
    this.fetchImpl = fetchImpl;
  }

  async createMessage({ model, maxTokens, system, messages, tools, temperature = 0.2, signal }) {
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
        stream: false,
      }),
      signal,
    });
    if (!response.ok) {
      const body = (await response.text()).slice(0, 4000);
      const error = new Error(`Ollama HTTP ${response.status}: ${body}`);
      error.status = response.status;
      const retryAfter = Number(response.headers.get('retry-after'));
      if (Number.isFinite(retryAfter) && retryAfter > 0) error.retryAfterMs = Math.min(5_000, retryAfter * 1000);
      throw error;
    }
    return response.json();
  }
}

export function extractVisibleText(content = []) {
  return content.filter(block => block?.type === 'text').map(block => block.text || '').join('\n').trim();
}
