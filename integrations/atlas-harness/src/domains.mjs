import { join } from 'node:path';
import { ToolRegistry } from './tool-registry.mjs';
import { createCodingTools } from './coding-tools.mjs';
import { createMediaTools } from './media-tools.mjs';
import { BrowserController, createBrowserTools } from './browser-tools.mjs';
import { createWebResearchTools } from './web-tools.mjs';

function mergeRegistries(registries) {
  const merged = new ToolRegistry();
  for (const registry of registries) for (const tool of registry.values()) merged.register(tool);
  return merged;
}

export function createDomain({ domain = 'all', workspace, shell, headless = false, internetEnabled = true } = {}) {
  if (domain === 'terminal-media') {
    const coding = createCodingTools({ workspace, shell, allowShell: internetEnabled });
    const media = createMediaTools({ workspace });
    const registry = new ToolRegistry();
    const terminal = coding.get('run_command');
    if (terminal) {
      const shellName = process.platform === 'win32' ? 'PowerShell' : 'Bash';
      registry.register({
        ...terminal,
        description: `Run one short, non-interactive ${shellName} command in the authorized workspace for creating/editing files, running tests/builds, and checking results. It waits up to 120 seconds and returns exit code and output; the minimal two-tool domain has no long-running process manager, so do not launch servers/watchers here. The harness asks for approval.`,
        input_schema: {
          ...terminal.input_schema,
          properties: {
            ...terminal.input_schema.properties,
            command: { type: 'string', description: `A complete ${shellName} command using that shell's syntax, not a different shell. Keep it focused, use workspace-relative paths, and avoid starting long-running/background processes.` },
            cwd: { type: 'string', description: 'Optional workspace-relative directory; defaults to the project root.' },
          },
        },
      });
    }
    registry.register(media.get('view_image'));
    return { registry, browser: null };
  }

  const includeCoding = domain === 'coding' || domain === 'all';
  const includeWeb = domain === 'web' || domain === 'all';
  if (!includeCoding && !includeWeb) throw new Error(`Unknown domain "${domain}". Choose coding, web, all, or terminal-media.`);

  const registries = [];
  if (includeCoding) registries.push(createCodingTools({ workspace, shell, allowShell: internetEnabled }));
  let browser = null;
  if (includeWeb) {
    browser = new BrowserController({ profileDir: join(workspace, '.agent-harness', 'browser-profile'), headless, internetEnabled });
    if (internetEnabled) registries.push(createWebResearchTools());
    registries.push(createBrowserTools({ controller: browser, workspace, internetEnabled }));
  }
  return { registry: mergeRegistries(registries), browser };
}
