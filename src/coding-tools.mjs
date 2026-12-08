import { mkdir, readFile, readdir, realpath, stat, writeFile } from 'node:fs/promises';
import { dirname, isAbsolute, relative, resolve, sep } from 'node:path';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { ToolRegistry } from './tool-registry.mjs';

const execFileAsync = promisify(execFile);
const hiddenDirectories = new Set(['.git', 'node_modules', '.agent-harness']);

export function resolveWorkspacePath(workspace, requestedPath) {
  if (typeof requestedPath !== 'string' || !requestedPath.trim()) throw new Error('path is required');
  const root = resolve(workspace);
  const target = isAbsolute(requestedPath) ? resolve(requestedPath) : resolve(root, requestedPath);
  const rel = relative(root, target);
  if (rel === '..' || rel.startsWith(`..${sep}`) || isAbsolute(rel)) throw new Error(`Path is outside the workspace: ${requestedPath}`);
  return target;
}

export async function resolveSafeWorkspacePath(workspace, requestedPath, { allowScreenshotPath = false } = {}) {
  const lexicalTarget = resolveWorkspacePath(workspace, requestedPath);
  const relativeTarget = relative(resolve(workspace), lexicalTarget);
  const segments = relativeTarget.split(/[\\/]+/).filter(Boolean);
  const screenshotPath = allowScreenshotPath
    && segments[0]?.toLowerCase() === '.agent-harness'
    && segments[1]?.toLowerCase() === 'screenshots';
  const blocked = segments.find(segment => (['.git', 'node_modules', '.agent-harness'].includes(segment.toLowerCase())
    && !(segment.toLowerCase() === '.agent-harness' && screenshotPath)) || /^\.env(?:\.|$)/i.test(segment));
  if (blocked) throw new Error(`Access to protected workspace path is blocked: ${blocked}`);
  const realRoot = await realpath(workspace);
  let probe = lexicalTarget;
  const missing = [];
  while (true) {
    try {
      const realProbe = await realpath(probe);
      const rel = relative(realRoot, realProbe);
      if (rel === '..' || rel.startsWith(`..${sep}`) || isAbsolute(rel)) {
        throw new Error(`Path resolves outside the workspace: ${requestedPath}`);
      }
      return resolve(realProbe, ...missing.reverse());
    } catch (error) {
      if (error?.code !== 'ENOENT' && error?.code !== 'ENOTDIR') throw error;
      const parent = dirname(probe);
      if (parent === probe) throw error;
      missing.push(probe.slice(parent.length + (parent.endsWith(sep) ? 0 : 1)));
      probe = parent;
    }
  }
}

async function listTree(root, dir, output, maxItems) {
  const entries = await readdir(dir, { withFileTypes: true });
  entries.sort((a, b) => a.name.localeCompare(b.name));
  for (const entry of entries) {
    if (output.length >= maxItems || entry.name === '.env' || entry.name.startsWith('.env.')) continue;
    if (entry.isDirectory() && hiddenDirectories.has(entry.name)) continue;
    const full = resolve(dir, entry.name);
    output.push(`${entry.isDirectory() ? 'dir' : 'file'}\t${relative(root, full)}`);
    if (entry.isDirectory()) await listTree(root, full, output, maxItems);
  }
}

export function createCodingTools({ workspace, shell = process.platform === 'win32' ? 'powershell' : 'bash', commandTimeoutMs = 120_000, allowShell = true } = {}) {
  if (!workspace) throw new Error('workspace is required');
  const root = resolve(workspace);
  const registry = new ToolRegistry();

  registry.register({
    name: 'list_files',
    description: 'List files and folders recursively inside the authorized project workspace. Hidden dependency and session folders are omitted.',
    input_schema: { type: 'object', properties: { path: { type: 'string', description: 'Workspace-relative path, or absolute path inside the workspace.' } }, required: ['path'], additionalProperties: false },
    execute: async ({ path }) => {
      const dir = await resolveSafeWorkspacePath(root, path);
      if (!(await stat(dir)).isDirectory()) throw new Error(`Not a directory: ${path}`);
      const entries = [];
      await listTree(root, dir, entries, 500);
      return { content: entries.join('\n') || '(empty directory)' };
    },
  });

  registry.register({
    name: 'read_file',
    description: 'Read a UTF-8 text file inside the authorized workspace. Do not use for secrets, binary files, or paths outside the workspace.',
    input_schema: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'], additionalProperties: false },
    execute: async ({ path }) => ({ content: await readFile(await resolveSafeWorkspacePath(root, path), 'utf8') }),
  });

  registry.register({
    name: 'write_file',
    description: 'Create or replace a UTF-8 text file inside the authorized workspace. The harness asks for approval before execution.',
    askFirst: true,
    input_schema: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'], additionalProperties: false },
    execute: async ({ path, content }) => {
      const target = await resolveSafeWorkspacePath(root, path);
      await mkdir(dirname(target), { recursive: true });
      await writeFile(target, content, 'utf8');
      return { content: JSON.stringify({ ok: true, path: relative(root, target), bytes: Buffer.byteLength(content, 'utf8') }) };
    },
  });

  registry.register({
    name: 'edit_file',
    description: 'Replace one exact text occurrence in a UTF-8 file inside the workspace. The edit is refused if old_text occurs zero or multiple times. The harness asks for approval.',
    askFirst: true,
    input_schema: { type: 'object', properties: { path: { type: 'string' }, old_text: { type: 'string' }, new_text: { type: 'string' } }, required: ['path', 'old_text', 'new_text'], additionalProperties: false },
    execute: async ({ path, old_text, new_text }) => {
      const target = await resolveSafeWorkspacePath(root, path);
      const source = await readFile(target, 'utf8');
      const first = source.indexOf(old_text);
      if (!old_text || first < 0 || source.indexOf(old_text, first + old_text.length) >= 0) {
        throw new Error('Edit refused: old_text must occur exactly once in the file.');
      }
      await writeFile(target, source.slice(0, first) + new_text + source.slice(first + old_text.length), 'utf8');
      return { content: JSON.stringify({ ok: true, path: relative(root, target), replacements: 1 }) };
    },
  });

  if (allowShell) registry.register({
    name: 'run_command',
    description: 'Run a shell command in a working directory inside the authorized workspace. The harness asks for approval before execution. Use this for tests and builds.',
    askFirst: true,
    input_schema: { type: 'object', properties: { command: { type: 'string' }, cwd: { type: 'string' } }, required: ['command'], additionalProperties: false },
    execute: async ({ command, cwd = '.' }, { signal } = {}) => {
      const directory = await resolveSafeWorkspacePath(root, cwd);
      if (!(await stat(directory)).isDirectory()) throw new Error(`Not a directory: ${cwd}`);
      try {
        const result = shell === 'powershell'
          ? await execFileAsync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command', command], { cwd: directory, timeout: commandTimeoutMs, maxBuffer: 2_000_000, windowsHide: true, signal })
          : await execFileAsync('/bin/bash', ['-lc', command], { cwd: directory, timeout: commandTimeoutMs, maxBuffer: 2_000_000, signal });
        return { content: `exit_code: 0\nstdout:\n${result.stdout || ''}\nstderr:\n${result.stderr || ''}` };
      } catch (error) {
        if (typeof error?.code === 'number') {
          return { content: `exit_code: ${error.code}\nstdout:\n${error.stdout || ''}\nstderr:\n${error.stderr || error.message || ''}`, isError: true };
        }
        throw error;
      }
    },
  });

  return registry;
}
