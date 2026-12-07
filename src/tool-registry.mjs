const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);

function validateType(value, type) {
  if (type === 'string') return typeof value === 'string';
  if (type === 'number') return typeof value === 'number' && Number.isFinite(value);
  if (type === 'integer') return Number.isInteger(value);
  if (type === 'boolean') return typeof value === 'boolean';
  if (type === 'object') return isObject(value);
  if (type === 'array') return Array.isArray(value);
  return true;
}

export function validateInputSchema(input, schema, path = 'arguments') {
  if (!isObject(input)) throw new Error(`${path} must be a JSON object`);
  if (schema?.type && !validateType(input, schema.type)) throw new Error(`${path} must have type ${schema.type}`);
  for (const key of schema?.required || []) {
    if (!(key in input)) throw new Error(`${path}.${key} is required`);
  }
  const properties = schema?.properties || {};
  if (schema?.additionalProperties === false) {
    const unexpected = Object.keys(input).filter(key => !(key in properties));
    if (unexpected.length) throw new Error(`${path} contains unexpected field(s): ${unexpected.join(', ')}`);
  }
  for (const [key, definition] of Object.entries(properties)) {
    if (key in input && definition?.type && !validateType(input[key], definition.type)) {
      throw new Error(`${path}.${key} must have type ${definition.type}`);
    }
    if (key in input && definition?.enum && !definition.enum.includes(input[key])) {
      throw new Error(`${path}.${key} must be one of: ${definition.enum.join(', ')}`);
    }
  }
}

export class ToolRegistry {
  #tools = new Map();

  register(tool) {
    if (!tool || !/^[a-zA-Z0-9_-]{1,80}$/.test(tool.name || '')) throw new Error('Tool needs a valid name');
    if (this.#tools.has(tool.name)) throw new Error(`Tool already registered: ${tool.name}`);
    if (typeof tool.description !== 'string' || !tool.description.trim()) throw new Error(`${tool.name} needs a description`);
    if (!tool.input_schema || typeof tool.execute !== 'function') throw new Error(`${tool.name} needs input_schema and execute`);
    this.#tools.set(tool.name, Object.freeze({ ...tool }));
    return this;
  }

  get(name) { return this.#tools.get(name); }
  values() { return [...this.#tools.values()]; }

  schemas({ includePhases = false } = {}) {
    return this.values()
      .filter(tool => includePhases || tool.name !== 'run_phase')
      .map(({ name, description, input_schema }) => ({ name, description, input_schema }));
  }

  async execute(name, input, context) {
    const tool = this.get(name);
    if (!tool) throw new Error(`Unknown tool: ${name}`);
    validateInputSchema(input, tool.input_schema);
    return tool.execute(input, context);
  }
}
