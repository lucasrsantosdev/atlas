import { mkdir, readFile, stat, writeFile } from 'node:fs/promises';
import { extname, join, relative, resolve, sep } from 'node:path';
import { randomUUID } from 'node:crypto';
import { resolveSafeWorkspacePath } from './coding-tools.mjs';
import { ToolRegistry } from './tool-registry.mjs';

const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
export const MAX_ATTACHED_IMAGES = 3;
const IMAGE_TYPES = new Map([
  ['.png', 'image/png'],
  ['.jpg', 'image/jpeg'],
  ['.jpeg', 'image/jpeg'],
  ['.webp', 'image/webp'],
]);
export const ESTIMATED_IMAGE_TOKENS = 1024;

function imageExtension(mediaType) {
  for (const [extension, type] of IMAGE_TYPES) if (type === mediaType) return extension;
  return null;
}

function matchesImageSignature(bytes, mediaType) {
  if (mediaType === 'image/png') return bytes.length >= 8 && bytes.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]));
  if (mediaType === 'image/jpeg') return bytes.length >= 3 && bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff;
  if (mediaType === 'image/webp') return bytes.length >= 12 && bytes.toString('ascii', 0, 4) === 'RIFF' && bytes.toString('ascii', 8, 12) === 'WEBP';
  return false;
}

export function createMediaTools({ workspace } = {}) {
  if (!workspace) throw new Error('workspace is required');
  const root = resolve(workspace);
  const registry = new ToolRegistry();

  registry.register({
    name: 'view_image',
    description: 'Open one PNG, JPEG, or WebP image from the authorized workspace and include its pixels in the next model inference. Use this for visual inspection of screenshots, mockups, and image files. Requires a vision-capable model. Images must be at most 5 MiB. Images attached by the user are stored under .agent-harness/uploads; call this tool again if you need to inspect an earlier image later.',
    input_schema: {
      type: 'object',
      properties: { path: { type: 'string', description: 'Workspace-relative image path. Browser screenshots under .agent-harness/screenshots and images attached by the user under .agent-harness/uploads are also allowed.' } },
      required: ['path'],
      additionalProperties: false,
    },
    execute: async ({ path }) => {
      const target = await resolveSafeWorkspacePath(root, path, { allowScreenshotPath: true, allowUploadPath: true });
      const info = await stat(target);
      if (!info.isFile()) throw new Error(`Not a regular image file: ${path}`);
      if (info.size > MAX_IMAGE_BYTES) throw new Error(`Image is ${info.size} bytes; view_image supports files up to ${MAX_IMAGE_BYTES} bytes (5 MiB). Resize or compress it first.`);
      const mediaType = IMAGE_TYPES.get(extname(target).toLowerCase());
      if (!mediaType) throw new Error('view_image supports PNG, JPEG, and WebP files.');
      const bytes = await readFile(target);
      if (bytes.length > MAX_IMAGE_BYTES) throw new Error(`Image is ${bytes.length} bytes; view_image supports files up to ${MAX_IMAGE_BYTES} bytes (5 MiB). Resize or compress it first.`);
      if (!matchesImageSignature(bytes, mediaType)) throw new Error(`File contents do not match the ${mediaType} extension: ${path}`);
      const id = randomUUID();
      return {
        content: [
          { type: 'text', text: `Image loaded from ${relative(root, target)} and will be sent to the model as visual input in the next inference. The model must support vision.` },
          { type: 'atlas_image_ref', id, path: relative(root, target), media_type: mediaType, estimated_tokens: ESTIMATED_IMAGE_TOKENS, sent: false },
        ],
      };
    },
  });
  return registry;
}

export async function persistUploadedImages(images, { workspace, sessionId }) {
  if (!Array.isArray(images)) throw new Error('images must be an array.');
  if (images.length > MAX_ATTACHED_IMAGES) throw new Error(`Attach at most ${MAX_ATTACHED_IMAGES} images per message.`);
  const prepared = [];
  let totalBytes = 0;
  for (const image of images) {
    const extension = imageExtension(image?.mediaType);
    if (!extension) throw new Error('Attached images must be PNG, JPEG, or WebP.');
    if (typeof image.data !== 'string' || !image.data || !/^[A-Za-z0-9+/]*={0,2}$/.test(image.data) || image.data.length % 4 !== 0) {
      throw new Error(`Image ${String(image.name || 'attachment')} has invalid Base64 data.`);
    }
    const bytes = Buffer.from(image.data, 'base64');
    if (!bytes.length || bytes.length > MAX_IMAGE_BYTES || bytes.toString('base64') !== image.data) {
      throw new Error(`Each attached image must be valid and no larger than ${MAX_IMAGE_BYTES} bytes (5 MiB).`);
    }
    if (!matchesImageSignature(bytes, image.mediaType)) throw new Error(`Image content does not match its declared type (${image.mediaType}).`);
    totalBytes += bytes.length;
    if (totalBytes > MAX_ATTACHED_IMAGES * MAX_IMAGE_BYTES) throw new Error('The combined image attachments exceed the 15 MiB limit.');
    prepared.push({ bytes, extension, mediaType: image.mediaType, name: String(image.name || 'image').replace(/[\x00-\x1f\x7f]/g, '').slice(0, 120) || 'image' });
  }
  if (!prepared.length) return [];
  const uploads = `.agent-harness/uploads/${sessionId}`;
  const directory = await resolveSafeWorkspacePath(workspace, uploads, { allowUploadPath: true });
  await mkdir(directory, { recursive: true });
  const references = [];
  for (const image of prepared) {
    const id = randomUUID();
    const fileName = `${id}${image.extension}`;
    const target = join(directory, fileName);
    await writeFile(target, image.bytes, { flag: 'wx' });
    references.push({
      type: 'atlas_image_ref', id, name: image.name,
      path: relative(resolve(workspace), target).replaceAll('\\', '/'),
      media_type: image.mediaType, estimated_tokens: ESTIMATED_IMAGE_TOKENS, sent: false,
    });
  }
  return references;
}

export async function materializeImageReference(reference, workspace) {
  const target = await resolveSafeWorkspacePath(workspace, reference.path, { allowScreenshotPath: true, allowUploadPath: true });
  const info = await stat(target);
  if (!info.isFile()) throw new Error(`Image is no longer a regular file: ${reference.path}`);
  if (info.size > MAX_IMAGE_BYTES) throw new Error(`Image grew beyond the ${MAX_IMAGE_BYTES}-byte limit: ${reference.path}`);
  const mediaType = IMAGE_TYPES.get(extname(target).toLowerCase());
  if (!mediaType || mediaType !== reference.media_type) throw new Error(`Image type changed or is unsupported: ${reference.path}`);
  const bytes = await readFile(target);
  if (bytes.length > MAX_IMAGE_BYTES) throw new Error(`Image grew beyond the ${MAX_IMAGE_BYTES}-byte limit: ${reference.path}`);
  if (!matchesImageSignature(bytes, mediaType)) throw new Error(`File contents do not match the ${mediaType} extension: ${reference.path}`);
  const data = bytes.toString('base64');
  return { type: 'image', source: { type: 'base64', media_type: mediaType, data } };
}

export async function persistUploadedFiles(files, { workspace, sessionId }) {
  if (!Array.isArray(files)) throw new Error('files must be an array.');
  if (files.length > 10) throw new Error('Attach at most 10 files per message.');
  const maxFileBytes = 10 * 1024 * 1024;
  const maxTotalBytes = 25 * 1024 * 1024;
  let totalBytes = 0;
  const prepared = [];
  for (const item of files) {
    if (typeof item?.data !== 'string' || !item.data || !/^[A-Za-z0-9+/]*={0,2}$/.test(item.data) || item.data.length % 4 !== 0) throw new Error('Invalid Base64 data for attachment: ' + String(item?.name || 'file'));
    const bytes = Buffer.from(item.data, 'base64');
    if (!bytes.length || bytes.length > maxFileBytes || bytes.toString('base64') !== item.data) throw new Error('Each non-image attachment must be valid and no larger than 10 MiB.');
    totalBytes += bytes.length;
    if (totalBytes > maxTotalBytes) throw new Error('Non-image attachments exceed the 25 MiB combined limit.');
    const rawName = String(item.name || 'attachment').split('/').pop().split(String.fromCharCode(92)).pop().replace(/[\x00-\x1f\x7f]/g, '_').slice(0, 180);
    const extension = extname(rawName).toLowerCase();
    const safeExtension = /^\.[a-z0-9]{1,10}$/i.test(extension) ? extension : '';
    const mediaType = typeof item.mediaType === 'string' && item.mediaType.length <= 120 ? item.mediaType : 'application/octet-stream';
    let extractedText = '';
    if (safeExtension === '.pdf' && bytes.length <= 20 * 1024 * 1024) {
      try {
        const { getDocument } = await import('pdfjs-dist/legacy/build/pdf.mjs');
        const document = await getDocument({ data: new Uint8Array(bytes), useSystemFonts: true, isEvalSupported: false }).promise;
        try {
          const pages = [];
          for (let pageNumber = 1; pageNumber <= Math.min(document.numPages, 100); pageNumber += 1) {
            const page = await document.getPage(pageNumber);
            const content = await page.getTextContent();
            pages.push('Page ' + pageNumber + ': ' + content.items.map(part => part.str || '').join(' ').trim());
            if (pages.join('\n').length > 64 * 1024) break;
          }
          extractedText = pages.join('\n\n').slice(0, 64 * 1024);
          if (!extractedText.trim()) extractedText = '[No selectable text found. This PDF may be scanned and require OCR.]';
          if (document.numPages > 100) extractedText += '\n[Only the first 100 pages were extracted.]';
        } finally { await document.cleanup(); }
      } catch (error) { extractedText = '[PDF text extraction failed: ' + String(error?.message || error).slice(0, 300) + ']'; }
    } else if ((mediaType.startsWith('text/') || /\.(txt|md|csv|json|jsonl|yaml|yml|xml|html|htm|js|mjs|ts|tsx|jsx|py|sql|log|ini|toml|css|sh|ps1)$/i.test(rawName)) && !bytes.includes(0)) {
      extractedText = bytes.toString('utf8').slice(0, 64 * 1024);
      if (bytes.length > 64 * 1024) extractedText += '\n[Text extraction truncated to the first 64 KiB; the complete file remains in the workspace.]';
    }
    prepared.push({ bytes, name: rawName || 'attachment', extension: safeExtension, mediaType, extractedText });
  }
  if (!prepared.length) return [];
  const directory = await resolveSafeWorkspacePath(workspace, '.agent-harness/uploads/' + sessionId, { allowUploadPath: true });
  await mkdir(directory, { recursive: true });
  const references = [];
  for (const item of prepared) {
    const id = randomUUID();
    const target = join(directory, id + item.extension);
    await writeFile(target, item.bytes, { flag: 'wx' });
    references.push({ type: 'atlas_file_ref', id, name: item.name, path: relative(resolve(workspace), target).split(sep).join('/'), media_type: item.mediaType, size: item.bytes.length, extracted_text: item.extractedText });
  }
  return references;
}
