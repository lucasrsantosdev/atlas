import { mkdir, readFile, readdir, rename, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { randomUUID } from 'node:crypto';

const validId = /^[a-f0-9-]{36}$/i;

export class SessionStore {
  constructor(workspace) {
    this.workspace = resolve(workspace);
    this.directory = join(this.workspace, '.agent-harness', 'sessions');
  }

  async create({ model, domain = 'all' }) {
    const session = {
      id: randomUUID(), model, domain, workspace: this.workspace, messages: [],
      budget: { steps: 0, tokens: 0 }, status: 'idle', updatedAt: new Date().toISOString(),
    };
    await this.save(session);
    return session;
  }

  async load(id) {
    if (!validId.test(id)) throw new Error('Invalid session id');
    const file = join(this.directory, `${id}.json`);
    const session = JSON.parse(await readFile(file, 'utf8'));
    if (resolve(session.workspace) !== this.workspace) throw new Error('Session belongs to a different workspace');
    return session;
  }

  async list() {
    let files;
    try { files = await readdir(this.directory, { withFileTypes: true }); }
    catch (error) { if (error?.code === 'ENOENT') return []; throw error; }
    const sessions = [];
    for (const entry of files) {
      if (!entry.isFile() || !/^[a-f0-9-]{36}\.json$/i.test(entry.name)) continue;
      try {
        const session = JSON.parse(await readFile(join(this.directory, entry.name), 'utf8'));
        if (resolve(session.workspace) !== this.workspace) continue;
        const firstUser = session.messages?.find(message => message.role === 'user' && typeof message.content === 'string')?.content || '';
        sessions.push({
          id: session.id,
          title: session.title || firstUser.slice(0, 64) || 'Nova conversa',
          model: session.model,
          mode: session.mode || 'agent',
          domain: session.domain || 'all',
          status: session.status || 'idle',
          activeTaskId: session.activeTaskId || null,
          updatedAt: session.updatedAt,
        });
      } catch { /* Ignore incomplete or corrupt session files in the sidebar. */ }
    }
    return sessions.sort((a, b) => String(b.updatedAt).localeCompare(String(a.updatedAt)));
  }

  async save(session) {
    if (!validId.test(session.id)) throw new Error('Invalid session id');
    await mkdir(this.directory, { recursive: true });
    const file = join(this.directory, `${session.id}.json`);
    const temporary = `${file}.${process.pid}.tmp`;
    const serializable = { ...session, workspace: this.workspace, updatedAt: new Date().toISOString() };
    await writeFile(temporary, JSON.stringify(serializable, null, 2), 'utf8');
    await rename(temporary, file);
  }
}
