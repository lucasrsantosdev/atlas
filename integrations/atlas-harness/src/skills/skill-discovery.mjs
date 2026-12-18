import { readdir, readFile, stat } from 'node:fs/promises';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { parseSkill } from './skill-parser.mjs';
const exists = async p => { try { return (await stat(p)).isDirectory(); } catch { return false; } };
async function readJson(p) { try { return JSON.parse(await readFile(p, 'utf8')); } catch { return null; } }
async function skillDirs(root) {
  if (!await exists(root)) return [];
  try { if ((await stat(join(root, 'SKILL.md'))).isFile()) return [root]; } catch {}
  const out=[]; for (const ent of await readdir(root,{withFileTypes:true})) if(ent.isDirectory()) out.push(join(root,ent.name));
  return out;
}
export async function discoverSkills({ workspace = process.cwd() } = {}) {
  const home=homedir(), roots=[];
  const add=(p,origin,priority)=>{if(typeof p==='string'&&p.trim()) roots.push({path:resolve(p),origin,priority});};
  add(join(workspace,'.claude','skills'),'claude-project',10); add(join(workspace,'.agents','skills'),'codex-project',10); add(join(workspace,'.atlas','skills'),'atlas-project',10); add(join(workspace,'skills'),'atlas-project',11);
  add(join(home,'.claude','skills'),'claude-user',30); add(join(home,'.agents','skills'),'codex-user',30); add(join(home,'.atlas','skills'),'atlas-user',30);
  let current=resolve(workspace);
  while(true){const cfg=await readJson(join(current,'.atlas','skills.json')); for(const p of cfg?.skillPaths||[]) add(resolve(current,p),'configured',5); if(dirname(current)===current) break; current=dirname(current);}
  const userCfg=await readJson(join(home,'.atlas','skills.json')); for(const p of userCfg?.skillPaths||[]) add(resolve(home,p),'configured-user',25);
  for(const manifestName of ['.claude-plugin/plugin.json','.codex-plugin/plugin.json']) {const manifest=await readJson(join(workspace,manifestName));const declared=Array.isArray(manifest?.skills)?manifest.skills:typeof manifest?.skills==='string'?[manifest.skills]:[];for(const p of declared) add(resolve(workspace,p),'plugin-manifest',15);}
  roots.sort((a,b)=>a.priority-b.priority);
  const found=new Map();
  for(const root of roots){for(const dir of await skillDirs(root.path)){const file=join(dir,'SKILL.md');try{const skill=parseSkill(await readFile(file,'utf8'),file);if(!found.has(skill.name))found.set(skill.name,{...skill,root:resolve(dir),origin:root.origin});}catch{}}}
  return [...found.values()];
}


