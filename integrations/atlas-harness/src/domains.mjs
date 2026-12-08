import { join } from 'node:path';
import { ToolRegistry } from './tool-registry.mjs';
import { createCodingTools } from './coding-tools.mjs';
import { BrowserController, createBrowserTools } from './browser-tools.mjs';
import { createWebResearchTools } from './web-tools.mjs';

function mergeRegistries(registries) {
  const merged = new ToolRegistry();
  for (const registry of registries) for (const tool of registry.values()) merged.register(tool);
  return merged;
}

export function createDomain({ domain = 'all', workspace, shell, headless = false, internetEnabled = true } = {}) {
  const includeCoding = domain === 'coding' || domain === 'all';
  const includeWeb = domain === 'web' || domain === 'all';
  if (!includeCoding && !includeWeb) throw new Error(`Unknown domain "${domain}". Choose coding, web, or all.`);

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
