import { parseDocument } from 'yaml';
export function parseSkill(source, filePath = 'SKILL.md') {
  const text = String(source ?? '').replace(/^\uFEFF/, '');
  const match = text.match(/^---\s*\r?\n([\s\S]*?)\r?\n---\s*(?:\r?\n|$)/);
  if (!match) throw new Error(`${filePath}: missing YAML frontmatter`);
  const doc = parseDocument(match[1], { uniqueKeys: true });
  if (doc.errors.length) throw new Error(`${filePath}: ${doc.errors.map(e => e.message).join('; ')}`);
  const metadata = doc.toJS();
  if (!metadata || typeof metadata !== 'object' || Array.isArray(metadata)) throw new Error(`${filePath}: frontmatter must be a mapping`);
  const name = metadata.name;
  const description = metadata.description;
  if (typeof name !== 'string' || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(name) || name.length > 64) throw new Error(`${filePath}: invalid Agent Skill name`);
  if (typeof description !== 'string' || !description.trim()) throw new Error(`${filePath}: description is required`);
  return { name, description: description.trim(), metadata, instructions: text.slice(match[0].length).trim(), filePath };
}
