import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { SkillRuntime } from '../src/skills/skill-runtime.mjs';
import { ToolRegistry } from '../src/tool-registry.mjs';

test('skill_run_command executes relative to activated Skill root and blocks traversal', async () => {
  const workspace = await mkdtemp(join(tmpdir(), 'atlas-skill-command-'));
  try {
    const skillDir = join(workspace, 'skills', 'skill-command');
    await mkdir(join(skillDir, 'scripts'), { recursive: true });
    await writeFile(join(skillDir, 'SKILL.md'), '---\nname: skill-command\ndescription: Skill command test.\n---\nInstructions.');
    await writeFile(join(skillDir, 'scripts', 'marker.txt'), 'inside-skill');
    await writeFile(join(skillDir, 'scripts', 'probe.mjs'), "import { readFileSync } from 'node:fs';\nconsole.log(process.cwd());\nconsole.log(readFileSync('scripts/marker.txt', 'utf8'));\n");
    const runtime = new SkillRuntime({ workspace });
    await runtime.discover();
    const registry = new ToolRegistry();
    runtime.registerTools(registry);
    assert.ok(registry.get('skill_run_command'));
    await assert.rejects(registry.execute('skill_run_command', { name: 'skill-command', command: 'node scripts/probe.mjs' }, {}), /not activated/);
    const activation = await registry.execute('skill_activate', { name: 'skill-command' }, {});
    assert.match(activation.content, /Skill root:/);
    assert.match(activation.content, /skill_run_command/);
    const result = await registry.execute('skill_run_command', { name: 'skill-command', command: 'node scripts/probe.mjs' }, {});
    assert.equal(result.isError, false);
    assert.match(result.content, /inside-skill/);
    assert.match(result.content, /skill-command/);
    await assert.rejects(runtime.runCommand({ name: 'skill-command', command: 'node -p process.cwd()', cwd: '../../outside' }, {}), /escapes/);
  } finally {
    await rm(workspace, { recursive: true, force: true });
  }
});
