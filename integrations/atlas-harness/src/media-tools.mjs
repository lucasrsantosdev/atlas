import { readFile, stat } from 'node:fs/promises';
import { extname, relative, resolve } from 'node:path';
import { randomUUID } from 'node:crypto';
import { resolveSafeWorkspacePath } from './coding-tools.mjs';
import { ToolRegistry } from './tool-registry.mjs';

const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
const IMAGE_TYPES = new Map([
  ['.png', 'image/png'],
  ['.jpg', 'image/jpeg'],
  ['.jpeg', 'image/jpeg'],
  ['.webp', 'image/webp'],
]);
export const ESTIMATED_IMAGE_TOKENS = 1024;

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
    description: 'Open one PNG, JPEG, or WebP image from the authorized workspace and include its pixels in the next model inference. Use this for visual inspection of screenshots, mockups, and image files. Requires a vision-capable model. Images must be at most 5 MiB. The image is supplied once; call this tool again if you need to inspect it later.',
    input_schema: {
      type: 'object',
      properties: { path: { type: 'string', description: 'Workspace-relative image path. Browser screenshots under .agent-harness/screenshots are also allowed.' } },
      required: ['path'],
      additionalProperties: false,
    },
    execute: async ({ path }) => {
      const target = await resolveSafeWorkspacePath(root, path, { allowScreenshotPath: true });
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

export async function materializeImageReference(reference, workspace) {
  const target = await resolveSafeWorkspacePath(workspace, reference.path, { allowScreenshotPath: true });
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
