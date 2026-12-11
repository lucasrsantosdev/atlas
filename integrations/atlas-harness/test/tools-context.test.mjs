import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createCodingTools, resolveWorkspacePath } from '../src/coding-tools.mjs';
import { createDomain } from '../src/domains.mjs';
import { compactMessages, fitToolResult } from '../src/context.mjs';
import { ToolRegistry, validateInputSchema } from '../src/tool-registry.mjs';

test('terminal-media domain exposes only terminal and image viewing', async () => {
  const root = await mkdtemp(join(tmpdir(), 'atlas-terminal-media-'));
  try {
    const { registry, browser } = createDomain({ domain: 'terminal-media', workspace: root });
    assert.equal(browser, null);
    assert.deepEqual(registry.values().map(tool => tool.name), ['run_command', 'view_image']);
    assert.deepEqual(registry.schemas({ includePhases: true }).map(tool => tool.name), ['run_command', 'view_image']);
  } finally { await rm(root, { recursive: true, force: true }); }
});

test('rejects paths that escape the workspace', async () => {
  const root = await mkdtemp(join(tmpdir(), 'ollama-agent-root-'));
  try {
    assert.throws(() => resolveWorkspacePath(root, '..\\outside.txt'), /outside the workspace/);
  } finally { await rm(root, { recursive: true, force: true }); }
});

test('edit_file changes exactly one occurrence and refuses ambiguous edits', async () => {
  const root = await mkdtemp(join(tmpdir(), 'ollama-agent-edit-'));
  try {
    const file = join(root, 'main.py');
    await writeFile(file, 'value = 1\nvalue = 1\n', 'utf8');
    const registry = createCodingTools({ workspace: root });
    await assert.rejects(registry.execute('edit_file', { path: 'main.py', old_text: 'value = 1', new_text: 'value = 2' }, {}), /exactly once/);
    await writeFile(file, 'value = 1\n', 'utf8');
    await registry.execute('edit_file', { path: 'main.py', old_text: 'value = 1', new_text: 'value = 2' }, {});
    assert.equal(await readFile(file, 'utf8'), 'value = 2\n');
  } finally { await rm(root, { recursive: true, force: true }); }
});

test('tool results are bounded and explain how to request less', () => {
  const result = fitToolResult('x'.repeat(300), 100);
  assert.equal(result.truncated, true);
  assert.match(result.content, /Peça uma parte menor/);
});

test('compaction removes only complete old tool-call/result pairs and retains the goal', () => {
  const messages = [
    { role: 'user', content: 'original objective' },
    { role: 'assistant', content: [{ type: 'tool_use', id: 'old', name: 'read_file', input: { path: 'old.txt' } }] },
    { role: 'user', content: [{ type: 'tool_result', tool_use_id: 'old', content: 'A'.repeat(500) }] },
    { role: 'assistant', content: [{ type: 'tool_use', id: 'new', name: 'read_file', input: { path: 'new.txt' } }] },
    { role: 'user', content: [{ type: 'tool_result', tool_use_id: 'new', content: 'latest result' }] },
  ];
  const result = compactMessages(messages, { maxChars: 550, keepRecentPairs: 1 });
  assert.equal(result.compacted, true);
  assert.equal(result.messages[0].content, 'original objective');
  assert.equal(result.messages.some(message => message.role === 'assistant' && message.content.some?.(block => block.id === 'old')), false);
  const ids = result.messages.flatMap(message => Array.isArray(message.content) ? message.content.map(block => block.tool_use_id || block.id).filter(Boolean) : []);
  assert.ok(ids.includes('new'));
  assert.ok(result.messages.some(message => typeof message.content === 'string' && message.content.includes('A'.repeat(100))));
});

test('registry validates schema before execution and rejects unknown tools', async () => {
  let ran = false;
  const registry = new ToolRegistry().register({
    name: 'say', description: 'Say a word', input_schema: { type: 'object', properties: { word: { type: 'string' } }, required: ['word'], additionalProperties: false },
    execute: async () => { ran = true; return { content: 'ok' }; },
  });
  await assert.rejects(registry.execute('say', {}, {}), /word is required/);
  await assert.rejects(registry.execute('missing', {}, {}), /Unknown tool/);
  assert.equal(ran, false);
  validateInputSchema({ word: 'hello' }, { type: 'object', properties: { word: { type: 'string' } }, required: ['word'] });
});
