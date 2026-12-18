import { mkdir, readFile, readdir, realpath, stat, writeFile } from 'node:fs/promises';
import { dirname, extname, isAbsolute, relative, resolve, sep } from 'node:path';
import { execFile, spawn } from 'node:child_process';
import { promisify } from 'node:util';
import { arch, platform, release } from 'node:os';
import { randomUUID } from 'node:crypto';
import { ToolRegistry } from './tool-registry.mjs';

const execFileAsync = promisify(execFile);
const hiddenDirectories = new Set(['.git', 'node_modules', '.agent-harness']);
const processManagers = new Map();
const MAX_MANAGED_PROCESSES = 40;
const MAX_PROCESS_OUTPUT_CHARS = 80_000;
const MAX_PROCESS_OUTPUT_EVENTS = 100;
const MAX_PROCESS_EVENT_CHARS = 2_400;
const MAX_PROCESS_POLL_CHARS = 7_200;

function shellDescription(shell) {
  return shell === 'powershell'
    ? {
      name: 'Windows PowerShell', executable: 'powershell.exe',
      guidance: 'Use PowerShell syntax, not Bash or cmd.exe. Paths use Windows syntax. Prefer Get-ChildItem, Get-Content, Set-Location, python/py, and npm. Do not use Bash operators such as &&, ||, or shell heredocs. Avoid installing standard-library modules such as argparse.',
    }
    : {
      name: 'Bash', executable: '/bin/bash',
      guidance: 'Use Bash syntax and quote paths containing spaces. Prefer project-local commands and standard-library modules; do not assume dependencies are installed.',
    };
}

export function executionEnvironmentContext(workspace, shell = process.platform === 'win32' ? 'powershell' : 'bash', { processManagement = true } = {}) {
  const runtime = shellDescription(shell);
  const osName = platform() === 'win32' ? 'Windows' : platform() === 'darwin' ? 'macOS' : platform();
  const processGuidance = processManagement
    ? 'run_command waits for a short command and returns its exit code and captured output. Use start_process for a development server, watcher, REPL, or any command expected to keep running; then use list_processes/get_process_output and stop_process. Do not launch background jobs with shell-specific & syntax.'
    : 'This minimal domain only allows short run_command calls; it has no long-running process manager. Do not start a server, watcher, REPL, or background process here.';
  return `\n\nEXECUTION ENVIRONMENT (authoritative):\n- Operating system: ${osName} (${platform()} ${release()}; ${arch()}).\n- Node.js runtime: ${process.version}.\n- Shell used by run_command: ${runtime.name} via ${runtime.executable}.\n- Workspace root and default working directory: ${resolve(workspace)}.\n- File and command tools are restricted to this workspace; use workspace-relative paths whenever practical.\n- ${runtime.guidance}\n- ${processGuidance}\n- Check command results before claiming success. If a command fails, use its exact error and exit code to choose a correction.`;
}

function getProcessManager(root, shell) {
  const key = `${root}\0${shell}`;
  if (processManagers.has(key)) return processManagers.get(key);
  const records = new Map();
  const shellRuntime = shellDescription(shell);

  function appendOutput(entry, stream, value) {
    const text = String(value || '');
    for (let offset = 0; offset < text.length; offset += MAX_PROCESS_EVENT_CHARS) {
      const event = { sequence: ++entry.sequence, stream, text: text.slice(offset, offset + MAX_PROCESS_EVENT_CHARS) };
      entry.events.push(event);
      entry.outputChars += event.text.length;
      while (entry.events.length > MAX_PROCESS_OUTPUT_EVENTS || entry.outputChars > MAX_PROCESS_OUTPUT_CHARS) {
        const removed = entry.events.shift();
        entry.outputChars -= removed.text.length;
      }
      for (const notify of [...entry.waiters]) notify();
    }
  }

  function snapshot(entry, after = 0) {
    const oldest = entry.events[0]?.sequence ?? entry.sequence + 1;
    const available = entry.events.filter(event => event.sequence > after);
    const output = [];
    let outputChars = 0;
    for (const event of available) {
      if (outputChars + event.text.length > MAX_PROCESS_POLL_CHARS) break;
      output.push(event);
      outputChars += event.text.length;
    }
    return {
      process_id: entry.id,
      pid: entry.pid,
      state: entry.state,
      running: entry.state === 'running' || entry.state === 'starting',
      command: entry.command,
      cwd: relative(root, entry.cwd) || '.',
      shell: shellRuntime.name,
      started_at: entry.startedAt,
      elapsed_ms: Date.now() - entry.startedMs,
      exit_code: entry.exitCode,
      signal: entry.exitSignal,
      output_truncated: after < oldest - 1,
      next_cursor: output.at(-1)?.sequence ?? after,
      more_output: output.length < available.length,
      output: output.map(({ sequence, stream, text }) => ({ sequence, stream, text })),
      error: entry.error || null,
    };
  }

  function waitForExit(entry, waitMs) {
    if (entry.state !== 'running' && entry.state !== 'starting') return Promise.resolve();
    return new Promise(resolveWait => {
      let settled = false;
      const finish = () => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        entry.exitWaiters.delete(finish);
        resolveWait();
      };
      const timer = setTimeout(finish, waitMs);
      entry.exitWaiters.add(finish);
    });
  }

  async function start({ command, cwd }) {
    const active = [...records.values()].filter(entry => entry.state === 'starting' || entry.state === 'running').length;
    if (active >= 10) throw new Error('Atlas already manages 10 running processes in this workspace. Stop one before starting another.');
    while (records.size >= MAX_MANAGED_PROCESSES) {
      const completed = [...records.values()].find(entry => entry.state !== 'starting' && entry.state !== 'running');
      if (!completed) throw new Error('Atlas process history is full; stop or finish a managed process first.');
      records.delete(completed.id);
    }
    const directory = await resolveSafeWorkspacePath(root, cwd || '.');
    if (!(await stat(directory)).isDirectory()) throw new Error(`Not a directory: ${cwd}`);
    const id = randomUUID();
    const executable = shell === 'powershell' ? 'powershell.exe' : '/bin/bash';
    const args = shell === 'powershell' ? ['-NoProfile', '-NonInteractive', '-Command', command] : ['-lc', command];
    const child = spawn(executable, args, {
      cwd: directory,
      windowsHide: true,
      detached: process.platform !== 'win32',
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    const entry = {
      id, pid: child.pid || null, command, cwd: directory, child,
      state: 'starting', startedAt: new Date().toISOString(), startedMs: Date.now(),
      exitCode: null, exitSignal: null, error: null, stopRequested: false,
      sequence: 0, outputChars: 0, events: [], waiters: new Set(), exitWaiters: new Set(),
    };
    records.set(id, entry);
    child.stdout.on('data', chunk => appendOutput(entry, 'stdout', chunk.toString('utf8')));
    child.stderr.on('data', chunk => appendOutput(entry, 'stderr', chunk.toString('utf8')));
    child.once('error', error => {
      entry.state = 'failed';
      entry.error = error.message;
      appendOutput(entry, 'stderr', `${error.message}\n`);
    });
    child.once('close', (code, signal) => {
      entry.exitCode = code;
      entry.exitSignal = signal;
      entry.state = entry.stopRequested ? 'stopped' : code === 0 ? 'completed' : 'failed';
      for (const notify of [...entry.waiters]) notify();
      for (const finish of [...entry.exitWaiters]) finish();
    });
    await new Promise((resolveSpawn, rejectSpawn) => {
      child.once('spawn', () => { entry.state = 'running'; resolveSpawn(); });
      child.once('error', rejectSpawn);
    });
    return snapshot(entry);
  }

  async function readOutput({ process_id, after = 0, wait_ms = 0 }) {
    const entry = records.get(process_id);
    if (!entry) throw new Error(`Unknown process_id: ${process_id}. Use list_processes to see processes managed in this workspace.`);
    const cursor = Number.isSafeInteger(after) && after >= 0 ? after : 0;
    const waitMs = Math.max(0, Math.min(10_000, Number(wait_ms) || 0));
    if (waitMs && entry.state === 'running' && entry.sequence <= cursor) {
      await new Promise(resolveWait => {
        let settled = false;
        const finish = () => {
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          entry.waiters.delete(finish);
          resolveWait();
        };
        const timer = setTimeout(finish, waitMs);
        entry.waiters.add(finish);
      });
    }
    return snapshot(entry, cursor);
  }

  async function stop(processId) {
    const entry = records.get(processId);
    if (!entry) throw new Error(`Unknown process_id: ${processId}. Use list_processes to see processes managed in this workspace.`);
    if (entry.state !== 'running' && entry.state !== 'starting') return snapshot(entry);
    entry.stopRequested = true;
    if (process.platform === 'win32' && Number.isInteger(entry.pid)) {
      await execFileAsync('taskkill.exe', ['/PID', String(entry.pid), '/T', '/F'], { windowsHide: true, timeout: 10_000 }).catch(() => {});
      await waitForExit(entry, 1_000);
    } else if (Number.isInteger(entry.pid)) {
      try { process.kill(-entry.pid, 'SIGTERM'); } catch { try { entry.child.kill('SIGTERM'); } catch {} }
      await waitForExit(entry, 1_500);
      if (entry.state === 'running' || entry.state === 'starting') {
        try { process.kill(-entry.pid, 'SIGKILL'); } catch {}
        await waitForExit(entry, 1_000);
      }
    }
    return snapshot(entry);
  }

  const manager = {
    start,
    get: readOutput,
    list: () => [...records.values()].sort((a, b) => b.startedMs - a.startedMs).slice(0, 20).map(entry => {
      const { output, ...item } = snapshot(entry, entry.sequence);
      return item;
    }),
    stop,
    stopAll: async () => Promise.all([...records.values()].filter(entry => entry.state === 'running' || entry.state === 'starting').map(entry => stop(entry.id))),
  };
  processManagers.set(key, manager);
  return manager;
}

export async function shutdownManagedProcesses() {
  await Promise.all([...processManagers.values()].map(manager => manager.stopAll()));
}

export function resolveWorkspacePath(workspace, requestedPath) {
  if (typeof requestedPath !== 'string' || !requestedPath.trim()) throw new Error('path is required');
  const root = resolve(workspace);
  const target = isAbsolute(requestedPath) ? resolve(requestedPath) : resolve(root, requestedPath);
  const rel = relative(root, target);
  if (rel === '..' || rel.startsWith(`..${sep}`) || isAbsolute(rel)) throw new Error(`Path is outside the workspace: ${requestedPath}`);
  return target;
}

export async function resolveSafeWorkspacePath(workspace, requestedPath, { allowScreenshotPath = false, allowUploadPath = false } = {}) {
  const lexicalTarget = resolveWorkspacePath(workspace, requestedPath);
  const relativeTarget = relative(resolve(workspace), lexicalTarget);
  const segments = relativeTarget.split(/[\\/]+/).filter(Boolean);
  const screenshotPath = allowScreenshotPath
    && segments[0]?.toLowerCase() === '.agent-harness'
    && segments[1]?.toLowerCase() === 'screenshots';
  const uploadPath = allowUploadPath
    && segments[0]?.toLowerCase() === '.agent-harness'
    && segments[1]?.toLowerCase() === 'uploads';
  const blocked = segments.find((segment, index) => (['.git', 'node_modules', '.agent-harness'].includes(segment.toLowerCase())
    && !(index === 0 && segment.toLowerCase() === '.agent-harness' && (screenshotPath || uploadPath))) || /^\.env(?:\.|$)/i.test(segment));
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
  const runtime = shellDescription(shell);
  const processManager = allowShell ? getProcessManager(root, shell) : null;

  registry.register({
    name: 'list_files',
    description: 'List files and folders recursively inside the authorized project workspace, sorted by name, with a maximum of 500 entries. .git, node_modules, .agent-harness and .env files are omitted. Use this first to confirm actual filenames before reading or editing.',
    input_schema: { type: 'object', properties: { path: { type: 'string', description: 'Directory to inspect. Workspace-relative path, or absolute path inside the authorized workspace.' } }, required: ['path'], additionalProperties: false },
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
    description: 'Read a UTF-8 text file or extract text from a PDF inside the authorized workspace. Do not use for secrets, binary files, or paths outside the workspace. PDF extraction returns page-separated text; scanned PDFs may require OCR. Very large results are shortened by the harness to fit the model context.',
    input_schema: { type: 'object', properties: { path: { type: 'string', description: 'Existing UTF-8 text file path, relative to the workspace whenever possible.' } }, required: ['path'], additionalProperties: false },
    execute: async ({ path }) => {
      const target = await resolveSafeWorkspacePath(root, path);
      const bytes = await readFile(target);
      if (extname(target).toLowerCase() === '.pdf') {
        if (bytes.length > 20 * 1024 * 1024) throw new Error('PDF exceeds the 20 MiB extraction limit.');
        const { getDocument } = await import('pdfjs-dist/legacy/build/pdf.mjs');
        const document = await getDocument({ data: new Uint8Array(bytes), useSystemFonts: true, isEvalSupported: false }).promise;
        try {
          const pages = [];
          const pageLimit = Math.min(document.numPages, 100);
          for (let pageNumber = 1; pageNumber <= pageLimit; pageNumber += 1) {
            const page = await document.getPage(pageNumber);
            const content = await page.getTextContent();
            const text = content.items.map(item => item.str || '').join(' ').trim();
            pages.push('## Page ' + pageNumber + '\n' + (text || '[No selectable text on this page]'));
          }
          if (document.numPages > pageLimit) pages.push('[Extraction limited to the first ' + pageLimit + ' pages.]');
          return { content: pages.join('\n\n') || 'No text could be extracted. The PDF may be scanned and require OCR.' };
        } finally { await document.cleanup(); }
      }
      if (bytes.includes(0)) throw new Error('This is a binary file. Use a format-specific tool or inspect its metadata; PDF and image files have dedicated handling.');
      return { content: bytes.toString('utf8') };
    },
  });

  registry.register({
    name: 'write_file',
    description: 'Create a UTF-8 text file, or replace its entire contents, inside the authorized workspace. Existing content is overwritten; use edit_file for a small targeted change. The harness asks for approval before execution.',
    askFirst: true,
    input_schema: { type: 'object', properties: { path: { type: 'string', description: 'New or existing workspace-relative file path.' }, content: { type: 'string', description: 'Complete UTF-8 file contents. This replaces the whole file if it already exists.' } }, required: ['path', 'content'], additionalProperties: false },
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
    input_schema: { type: 'object', properties: { path: { type: 'string', description: 'Existing workspace-relative UTF-8 file path.' }, old_text: { type: 'string', description: 'Exact existing text, including indentation and newlines; it must occur exactly once.' }, new_text: { type: 'string', description: 'Replacement text for that one occurrence.' } }, required: ['path', 'old_text', 'new_text'], additionalProperties: false },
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
    description: `Run one short, non-interactive command in ${runtime.name} inside the authorized workspace. It waits up to ${Math.round(commandTimeoutMs / 1000)} seconds and returns the OS pid, exit code when available, stdout, stderr, shell, and working directory. The harness asks for approval. Use for inspections, tests, builds, and commands expected to finish promptly. For servers, watchers, REPLs, or commands that keep running, use start_process and then get_process_output; do not use shell background syntax.`,
    askFirst: true,
    input_schema: {
      type: 'object',
      properties: {
        command: { type: 'string', description: `${runtime.name} command text. ${runtime.guidance}` },
        cwd: { type: 'string', description: 'Optional workspace-relative directory. Defaults to the workspace root; absolute paths are allowed only when they resolve inside that workspace.' },
      },
      required: ['command'], additionalProperties: false,
    },
    execute: async ({ command, cwd = '.' }, { signal } = {}) => {
      if (typeof command !== 'string' || !command.trim()) throw new Error('command must be a non-empty shell command.');
      const directory = await resolveSafeWorkspacePath(root, cwd);
      if (!(await stat(directory)).isDirectory()) throw new Error(`Not a directory: ${cwd}`);
      const executable = shell === 'powershell' ? 'powershell.exe' : '/bin/bash';
      const args = shell === 'powershell' ? ['-NoProfile', '-NonInteractive', '-Command', command] : ['-lc', command];
      const result = await new Promise(resolveResult => {
        let child;
        child = execFile(executable, args, { cwd: directory, timeout: commandTimeoutMs, maxBuffer: 2_000_000, windowsHide: true, signal }, (error, stdout, stderr) => {
          const status = !error ? 'completed' : signal?.aborted ? 'cancelled' : error.killed ? 'timed_out' : 'failed';
          resolveResult({ error, stdout, stderr, pid: child?.pid ?? null, status, exitCode: !error ? 0 : Number.isInteger(error.code) ? error.code : null });
        });
      });
      const stderr = result.stderr || result.error?.message || '';
      return {
        content: `shell: ${runtime.name}\ncwd: ${relative(root, directory) || '.'}\npid: ${result.pid ?? 'indisponÃ­vel'}\nstatus: ${result.status}\nexit_code: ${result.exitCode ?? 'indisponÃ­vel'}\nstdout:\n${result.stdout || '(vazio)'}\nstderr:\n${stderr || '(vazio)'}${result.status === 'timed_out' ? `\nThe command exceeded ${Math.round(commandTimeoutMs / 1000)} seconds. Use start_process for long-running commands.` : ''}`,
        ...(result.error ? { isError: true } : {}),
      };
    },
  });

  if (processManager) {
    registry.register({
      name: 'start_process',
      description: `Start a managed ${runtime.name} process in the authorized workspace and return its Atlas process_id, operating-system pid, state, and initial output. Use for local servers, build watchers, REPLs, and any command that should remain running after the current tool call. Atlas retains the process across tasks for this workspace so it can be queried or stopped later. Approval is required.`,
      askFirst: true,
      input_schema: {
        type: 'object', properties: {
          command: { type: 'string', description: `${runtime.name} command to start. ${runtime.guidance}` },
          cwd: { type: 'string', description: 'Optional workspace-relative folder; defaults to the workspace root.' },
        }, required: ['command'], additionalProperties: false,
      },
      execute: async ({ command, cwd = '.' }) => {
        if (typeof command !== 'string' || !command.trim()) throw new Error('command must be a non-empty shell command.');
        return { content: JSON.stringify(await processManager.start({ command, cwd })) };
      },
    });

    registry.register({
      name: 'list_processes',
      description: 'List recent processes started and managed by Atlas in this workspace. Each item includes process_id, operating-system pid, whether it is running, final exit code, command, and elapsed time. Use this when you need to recover a process id after a new task.',
      input_schema: { type: 'object', properties: {}, required: [], additionalProperties: false },
      execute: async () => ({ content: JSON.stringify(processManager.list()) }),
    });

    registry.register({
      name: 'get_process_output',
      description: 'Check a managed process state and retrieve new stdout/stderr since the supplied cursor. The response always includes process_id, OS pid, running state, exit code, signal, cwd, and next_cursor. Supply next_cursor as after on the next poll to avoid repeating old output. wait_ms may wait for fresh output, up to 10 seconds. Use list_processes if you do not know the process_id.',
      input_schema: {
        type: 'object', properties: {
          process_id: { type: 'string', description: 'Atlas UUID returned by start_process/list_processes, not the OS pid.' },
          after: { type: 'integer', description: 'Cursor from the previous response; use 0 for the first read.' },
          wait_ms: { type: 'integer', description: 'How long to wait for new output before returning; 0 for an immediate status check, maximum 10000.' },
        }, required: ['process_id'], additionalProperties: false,
      },
      execute: async input => ({ content: JSON.stringify(await processManager.get(input)) }),
    });

    registry.register({
      name: 'stop_process',
      description: 'Stop a running process started by Atlas in this workspace and its child processes, then return its final state, OS pid, exit code, and last output. Only Atlas-managed process_id values are accepted. Approval is required.',
      askFirst: true,
      input_schema: { type: 'object', properties: { process_id: { type: 'string', description: 'Atlas UUID returned by start_process/list_processes; do not pass the OS pid.' } }, required: ['process_id'], additionalProperties: false },
      execute: async ({ process_id }) => ({ content: JSON.stringify(await processManager.stop(process_id)) }),
    });
  }

  return registry;
}
